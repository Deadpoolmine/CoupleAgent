"""Single-space archive. One transaction owns each message and its media."""

import datetime as dt
import hashlib
import io
import json
import sqlite3
import subprocess
import tempfile
import uuid
from contextlib import contextmanager, nullcontext
from pathlib import Path

from PIL import Image, ImageOps

from .daily import snapshot


class Conflict(Exception):
    pass


LIMIT = 32 * 1024 * 1024


def preview(data, name):
    if not data:
        return "text", None
    if len(data) > LIMIT:
        raise ValueError("文件超过 32 MB")
    suffix = Path(name).suffix.lower()
    if suffix == ".silk":
        try:
            if data.startswith((b"#!SILK_V3", b"\x02#!SILK_V3")):
                decoder = Path(__file__).resolve().parents[1] / "web" / "decode.cjs"
                pcm = subprocess.check_output(
                    ["node", str(decoder)], input=data, timeout=25
                )
                audio = subprocess.check_output(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-f",
                        "s16le",
                        "-ar",
                        "24000",
                        "-ac",
                        "1",
                        "-i",
                        "pipe:0",
                        "-f",
                        "mp3",
                        "pipe:1",
                    ],
                    input=pcm,
                    timeout=30,
                )
                return "audio", audio
            return preview(data, "voice.amr")
        except (OSError, subprocess.SubprocessError, ValueError):
            # Retain the original even if the playback codec isn't available.
            return "audio", None
    if suffix in {".mp3", ".m4a", ".wav", ".ogg", ".aac", ".flac", ".opus", ".amr"}:
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder) / ("voice" + suffix)
            src.write_bytes(data)
            try:
                cmd = [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-protocol_whitelist",
                    "file",
                    "-i",
                    str(src),
                    "-map",
                    "0:a:0",
                    "-vn",
                    "-ar",
                    "24000",
                    "-ac",
                    "1",
                    "-f",
                    "mp3",
                    "pipe:1",
                ]
                if subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-protocol_whitelist",
                        "file",
                        "-select_streams",
                        "V",
                        "-show_entries",
                        "stream=index",
                        "-of",
                        "csv=p=0",
                        str(src),
                    ],
                    timeout=15,
                ).strip():
                    raise ValueError("暂不支持视频")
                audio = subprocess.check_output(cmd, timeout=60)
                if audio:
                    return "audio", audio
            except (OSError, subprocess.SubprocessError) as exc:
                raise ValueError("请检查音频或 FFmpeg") from exc
        raise ValueError("无有效音频")
    try:
        with Image.open(
            io.BytesIO(data), formats=["JPEG", "PNG", "WEBP", "GIF", "AVIF"]
        ) as im:
            if im.width * im.height > 50000000:
                raise ValueError("图片尺寸过大")
            im.thumbnail((1920, 1920))
            out = io.BytesIO()
            ImageOps.exif_transpose(im).convert("RGB").save(out, "JPEG", quality=91)
            return "image", out.getvalue()
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("仅支持照片、音频和文字") from exc


class Runtime:
    def __init__(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self._sizes = {}
        self.path = folder / "journal.sqlite3"
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS introductions(entry TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS profiles(account TEXT PRIMARY KEY,name TEXT,role TEXT);
            CREATE TABLE IF NOT EXISTS authors(entry TEXT PRIMARY KEY,account TEXT);
            CREATE TABLE IF NOT EXISTS journals(date TEXT PRIMARY KEY, fingerprint TEXT, body TEXT);
            CREATE TABLE IF NOT EXISTS assets(hash PRIMARY KEY,raw BLOB,preview BLOB);
            CREATE TABLE IF NOT EXISTS entries(id TEXT PRIMARY KEY,source TEXT UNIQUE,created TEXT,date TEXT,author TEXT,note TEXT,caption TEXT,kind TEXT,event TEXT,version INTEGER,name TEXT,hash TEXT,transcript TEXT);
            CREATE TABLE IF NOT EXISTS withdrawn(source TEXT PRIMARY KEY);
            """)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def public(row):
        if row is None:
            raise KeyError()
        r = {k: row[k] for k in row.keys() if k not in ("source", "hash")}
        url = "/asset/" + r["id"] if row["hash"] else ""
        return dict(
            r,
            url=url if row["playable"] else "",
            original=url + "/original" if url else "",
        )

    def add(
        self,
        *,
        name="",
        data=b"",
        note="",
        author="",
        date="",
        caption="",
        source=None,
        account=None,
        event="",
        transcript="",
        transaction=None,
    ):
        if name and not data:
            raise ValueError("空文件")
        if not data and not note.strip() and not transcript.strip():
            raise ValueError("请选择文件或填写原话")
        day = dt.date.fromisoformat(date) if date else dt.date.today()
        kind, small = preview(data, name)
        if kind == "image" and not date:
            with Image.open(io.BytesIO(data)) as image:
                try:
                    tags = image.getexif()
                    original = tags.get_ifd(34665).get(36867) or tags.get(36867)
                    if original:
                        day = dt.datetime.strptime(
                            original.strip(), "%Y:%m:%d %H:%M:%S"
                        ).date()
                except (TypeError, ValueError, AttributeError, OSError, KeyError):
                    pass
        key = uuid.uuid4().hex
        digest = hashlib.sha256(data).hexdigest() if data else None
        with (self.db() if transaction is None else nullcontext(transaction)) as db:
            if transaction is None:
                db.execute("BEGIN IMMEDIATE")
            if account:
                person = db.execute(
                    "SELECT name FROM members LEFT JOIN profiles USING(account) WHERE account=?",
                    (account,),
                ).fetchone()
                if not person:
                    raise Conflict()
                author = person["name"] or "待署名"
            if source:
                if db.execute(
                    "SELECT 1 FROM withdrawn WHERE source=?", (source,)
                ).fetchone():
                    raise Conflict()
                old = db.execute(
                    "SELECT entries.*, EXISTS(SELECT 1 FROM assets WHERE assets.hash=entries.hash AND preview IS NOT NULL) AS playable FROM entries WHERE source=?",
                    (source,),
                ).fetchone()
                if old:
                    return self.public(old)
            if digest:
                db.execute(
                    "INSERT OR IGNORE INTO assets VALUES(?,?,?)", (digest, data, small)
                )
            db.execute(
                "INSERT INTO entries VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    key,
                    source,
                    dt.datetime.now().astimezone().isoformat(),
                    day.isoformat(),
                    author or "我们",
                    note,
                    caption,
                    kind,
                    event or key,
                    1,
                    Path(name).name,
                    digest,
                    transcript,
                ),
            )
            if account:
                db.execute("INSERT INTO authors VALUES(?,?)", (key, account))
            return self.public(
                db.execute(
                    "SELECT entries.*, EXISTS(SELECT 1 FROM assets WHERE assets.hash=entries.hash AND preview IS NOT NULL) AS playable FROM entries WHERE id=?",
                    (key,),
                ).fetchone()
            )

    def get(self, key):
        with self.db() as db:
            return self.public(
                db.execute(
                    "SELECT entries.*, EXISTS(SELECT 1 FROM assets WHERE assets.hash=entries.hash AND preview IS NOT NULL) AS playable FROM entries WHERE id=?",
                    (key,),
                ).fetchone()
            )

    def gallery_entry(self, row, db):
        item = self.public(row)
        if item["kind"] == "image":
            key = row["hash"]
            if key not in self._sizes:
                data = db.execute("SELECT preview FROM assets WHERE hash=?", (key,)).fetchone()[0]
                if data:
                    with Image.open(io.BytesIO(data)) as im:
                        self._sizes[key] = im.size
            item["width"], item["height"] = self._sizes.get(key, (1, 1))
        return item

    def entries(self, q=""):
        with self.db() as db:
            return [
                self.gallery_entry(r, db)
                for r in db.execute(
                    "SELECT entries.*, EXISTS(SELECT 1 FROM assets WHERE assets.hash=entries.hash AND preview IS NOT NULL) AS playable FROM entries WHERE id NOT IN (SELECT entry FROM introductions) ORDER BY date DESC,rowid DESC"
                )
                if q.casefold()
                in " ".join(
                    r[k] for k in ("note", "caption", "transcript", "author", "date")
                ).casefold()
            ]

    def media(self, key, original=False):
        field = "raw" if original else "preview"
        with self.db() as db:
            row = db.execute(
                f"SELECT {field},name,kind FROM assets JOIN entries USING(hash) WHERE id=?",
                (key,),
            ).fetchone()
            if not row:
                raise KeyError()
            return tuple(row)

    def change(self, key, version, changes=None):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT entries.*, EXISTS(SELECT 1 FROM assets WHERE assets.hash=entries.hash AND preview IS NOT NULL) AS playable FROM entries WHERE id=?",
                (key,),
            ).fetchone()
            if not row:
                raise KeyError()
            if row["version"] != version:
                raise Conflict()
            db.execute("DELETE FROM journals WHERE date=?", (row["date"],))
            if changes is None:
                if row["source"]:
                    db.execute("INSERT INTO withdrawn VALUES(?)", (row["source"],))
                db.execute("DELETE FROM authors WHERE entry=?", (key,))
                db.execute("DELETE FROM entries WHERE id=?", (key,))
                db.execute(
                    "DELETE FROM assets WHERE hash=? AND NOT EXISTS(SELECT 1 FROM entries WHERE hash=?)",
                    (row["hash"], row["hash"]),
                )
                return True
            db.execute(
                "UPDATE entries SET note=?,caption=?,event=?,transcript=?,version=version+1 WHERE id=?",
                (
                    changes.get("note", row["note"]),
                    changes.get("caption", row["caption"]),
                    changes.get("event", row["event"]) or key,
                    changes.get("transcript", row["transcript"]),
                    key,
                ),
            )
            return self.public(
                db.execute(
                    "SELECT entries.*, EXISTS(SELECT 1 FROM assets WHERE assets.hash=entries.hash AND preview IS NOT NULL) AS playable FROM entries WHERE id=?",
                    (key,),
                ).fetchone()
            )

    def edit(self, key, version, **changes):
        return self.change(key, version, changes)

    def remove(self, key, version):
        return self.change(key, version)

    def cache_day(self, date, fingerprint, body):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute(
                "SELECT id,version FROM entries WHERE date=? AND id NOT IN (SELECT entry FROM introductions)",
                (date,),
            ).fetchall()
            if rows and snapshot(rows) == fingerprint:
                db.execute(
                    "INSERT OR REPLACE INTO journals VALUES(?,?,?)",
                    (date, fingerprint, json.dumps(body, ensure_ascii=False)),
                )

    def timeline(self):
        records = self.entries()
        days = {}
        for r in records:
            days.setdefault(r["date"], []).append(r)
        with self.db() as db:
            for date, fingerprint, body in db.execute("SELECT * FROM journals"):
                batch = days.get(date, [])
                if not batch:
                    continue
                if snapshot(batch) == fingerprint:
                    batch[0]["journal"] = json.loads(body)
                else:
                    batch[0]["earlier"] = json.loads(body)
        return records

    def partners(self, date):
        with self.db() as db:
            return dict(
                db.execute(
                    """
              SELECT a.entry, p.name FROM authors a
              JOIN entries e ON a.entry=e.id
              JOIN members m ON m.account=a.account
              JOIN members other ON other.account<>m.account
              JOIN profiles p ON p.account=other.account
              WHERE e.date=?
            """,
                    (date,),
                )
            )

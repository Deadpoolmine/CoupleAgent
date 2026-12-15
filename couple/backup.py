"""Portable journal backups. Restore with the destination app stopped."""
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import uuid
import zipfile
from contextlib import closing
from pathlib import Path

TABLES = {"entries", "assets", "authors", "profiles", "introductions", "journals",
          "withdrawn", "memu_snapshot", "story_cache", "album_canvas"}
DB = "journal.sqlite3"


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def tables(db):
    return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def validate(db):
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("数据库损坏")
    names = tables(db)
    if not {"entries","assets"} <= names <= TABLES:
        raise ValueError("备份格式不兼容")
    if db.execute("SELECT 1 FROM sqlite_master WHERE type IN ('trigger','view')").fetchone():
        raise ValueError("备份结构不兼容")
    if db.execute("SELECT 1 FROM entries LEFT JOIN assets USING(hash) WHERE entries.hash IS NOT NULL AND assets.raw IS NULL").fetchone():
        raise ValueError("缺失原件")
    for key, raw in db.execute("SELECT hash,raw FROM assets"):
        if hashlib.sha256(raw).hexdigest()!=key:
            raise ValueError("原件校验失败")
    for name in names & {"memu_snapshot", "album_canvas"}:
        for body, in db.execute(f"SELECT body FROM {name}"):
            json.loads(body)
    return db.execute("SELECT count(*) FROM entries").fetchone()[0]


def export(home, output):
    source = Path(home).resolve()/DB
    output = Path(output)
    if output.exists() or not source.is_file():
        raise ValueError("找不到数据或输出文件已存在")
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        snapshot = Path(folder)/DB
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as src, closing(sqlite3.connect(snapshot)) as dst:
            src.backup(dst, pages=256)
            dst.execute("PRAGMA journal_mode=DELETE")
            for name in tables(dst)-TABLES:
                if name.startswith("sqlite_"):
                    raise ValueError("未知数据库版本")
                dst.execute('DROP TABLE "' + name.replace('"','""') + '"')
            dst.commit()
            dst.execute("VACUUM")
            count = validate(dst)
        bundle = Path(folder)/"backup.zip"
        with zipfile.ZipFile(bundle, "w") as package:
            package.write(snapshot, DB)
            package.writestr("manifest.json", json.dumps(dict(version=1, entries=count, sha256=digest(snapshot))))
        bundle.chmod(0o600)
        os.link(bundle, output)
    return count


def unpack(bundle, target):
    with zipfile.ZipFile(bundle) as package:
        if sorted(package.namelist()) != sorted([DB,"manifest.json"]) or any(
            f.compress_type!=zipfile.ZIP_STORED for f in package.infolist()
        ) or package.getinfo("manifest.json").file_size>4096:
            raise ValueError("备份文件结构异常")
        meta = json.loads(package.read("manifest.json"))
        with package.open(DB) as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    if meta["version"]!=1 or digest(target)!=meta["sha256"]:
        raise ValueError("备份校验失败")
    with closing(sqlite3.connect(target)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        count = validate(db)
        if count!=meta["entries"]:
            raise ValueError("记录数不符")
        return count


def restore(home, bundle):
    from .runtime import Runtime
    home = Path(home).resolve()
    home.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=home) as folder:
        incoming = Path(folder)/DB
        count = unpack(bundle,incoming)
        old = home/("before-"+uuid.uuid4().hex+".zip")
        if (home/DB).exists():
            export(home,old)
        store = Runtime(home)
        with store.db() as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("ATTACH DATABASE ? AS incoming", (str(incoming),))
            db.execute("BEGIN IMMEDIATE")
            local = tables(db)
            extra = {"memu_snapshot":"id INTEGER PRIMARY KEY,body TEXT",
                     "story_cache":"key TEXT PRIMARY KEY,body TEXT",
                     "album_canvas":"slot INTEGER PRIMARY KEY,body TEXT"}
            incoming_names = {r[0] for r in db.execute("SELECT name FROM incoming.sqlite_master WHERE type='table'")}
            for name in TABLES:
                if name not in local:
                    db.execute(f"CREATE TABLE main.{name}({extra[name]})")
                if name=="profiles" and "members" in local:
                    db.execute("DELETE FROM main.profiles WHERE account NOT IN (SELECT account FROM main.members)")
                else:
                    db.execute(f"DELETE FROM main.{name}")
                if name in incoming_names:
                    def columns(schema):
                        return [r[1] for r in db.execute(f"PRAGMA {schema}.table_info({name})")]
                    if columns("main")!=columns("incoming"):
                        raise ValueError("表结构不兼容")
                    db.execute(f"INSERT OR REPLACE INTO main.{name} SELECT * FROM incoming.{name} ORDER BY rowid")
            if "revisit" in local:
                db.execute("UPDATE main.revisit SET enabled=0")
        return count, old if old.exists() else None


def mount(app,store):
    from fastapi.responses import FileResponse
    from starlette.background import BackgroundTask

    @app.get("/setup/backup")
    def download():
        folder = tempfile.TemporaryDirectory(dir=store.path.parent)
        path = Path(folder.name)/"shiguang.zip"
        try:
            export(store.path.parent.resolve(),path)
            return FileResponse(path, filename="shiguang.zip", background=BackgroundTask(folder.cleanup))
        except Exception:
            folder.cleanup()
            raise


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("export","verify","restore"))
    parser.add_argument("file",type=Path)
    parser.add_argument("--home", default=os.getenv("COUPLE_HOME","data"),type=Path)
    parser.add_argument("--replace-offline",action="store_true")
    args = parser.parse_args()
    if args.action=="verify":
        with tempfile.TemporaryDirectory() as tmp:
            print("Verified entries",unpack(args.file,Path(tmp)/DB))
    elif args.action=="export":
        print("Exported entries",export(args.home.resolve(),args.file))
    elif args.replace_offline:
        print("Restored entries and previous backup",restore(args.home,args.file))
    else:
        parser.error("Stop the app first and confirm with --replace-offline")


"""Local pairing controller. Each member owns one SDK channel."""

import asyncio
import io
import uuid

from fastapi import HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .weixin import listen
from .identity import WELCOME
from .revisit import member_id


def channel_for(folder, account):
    from nanobot.bus.queue import MessageBus
    from nanobot.channels.weixin.runtime import WeixinChannel

    from contextvars import ContextVar
    from nanobot.channels.weixin.runtime import ITEM_VOICE

    uploaded = ContextVar("uploaded", default=None)
    voices = ContextVar("voices", default=())

    class LocalChannel(WeixinChannel):
        welcome = False

        async def _notify_lifecycle(self, action):
            await super()._notify_lifecycle(action)
            if action == "start" and self.welcome:
                self.welcome = False
                from nanobot.bus.events import OutboundMessage
                try:
                    msg = OutboundMessage(channel="weixin", chat_id=account, content=WELCOME)
                    await asyncio.wait_for(self.send(msg), timeout=8)
                except Exception as exc:
                    print("微信首次问候未送达", type(exc).__name__)

        # A text fallback from the SDK is not a successful PDF upload.
        async def send(self, msg):
            if not any(f.lower().endswith(".pdf") for f in (msg.media or [])):
                return await super().send(msg)
            progress = set()
            token = uploaded.set(progress)
            try:
                await super().send(msg)
                if not all(f in progress for f in msg.media if f.lower().endswith(".pdf")):
                    raise RuntimeError("PDF 未提交")
            finally:
                uploaded.reset(token)

        async def _send_media_part(self, to_user_id, media_path, *args, **kwargs):
            await super()._send_media_part(to_user_id,media_path,*args,**kwargs)
            if uploaded.get() is not None:
                uploaded.get().add(media_path)

        async def _process_message(self, msg):
            # nanobot 0.5 skips download when WeChat provides a transcript.
            items = [
                item.get("voice_item") or {}
                for item in msg.get("item_list") or []
                if item.get("type") == ITEM_VOICE
            ]
            token = voices.set([v for v in items if v.get("text") and v.get("media")])
            try:
                await super()._process_message(msg)
            finally:
                voices.reset(token)

        async def _handle_message(self, *args, **kwargs):
            if (
                voices.get()
                and account
                and kwargs.get("sender_id") == account == kwargs.get("chat_id")
            ):
                media = list(kwargs.get("media") or [])
                for item in voices.get():
                    path = await self._download_media_item(
                        item, "voice", filename=uuid.uuid4().hex + ".silk"
                    )
                    if path:
                        media.append(path)
                kwargs["media"] = media
            return await super()._handle_message(*args, **kwargs)

        def _persist_connect_credentials(self, **kwargs):
            # SDK already saved the isolated state. Never update global nanobot config.
            pass

        async def _qr_login(self, **kwargs):
            return False

    bus = MessageBus()
    return LocalChannel(
        dict(
            enabled=True, state_dir=str(folder), allow_from=[account] if account else []
        ),
        bus,
    ), bus


def connector(folder):
    from nanobot.channels.weixin.connect import WeixinConnectStore

    class LocalConnect(WeixinConnectStore):
        def _build_channel(self):
            return channel_for(folder, None)[0]

    return LocalConnect()


class Poll(BaseModel):
    id: str
    code: str = Field(default="", max_length=16)


class Pairing:
    def __init__(self, store, factory=connector):
        self.store = store
        self.root = store.path.parent.resolve() / "weixin"
        self.factory = factory
        self.tasks = {}
        self.flow = None
        self.lock = asyncio.Lock()
        with store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS space_settings(id INTEGER PRIMARY KEY, capacity INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO space_settings VALUES(1,2)")
            schema = db.execute("SELECT sql FROM sqlite_master WHERE name='members'").fetchone()
            legacy = schema and "slotin(1,2)" in "".join(schema[0].lower().split())
            if legacy:
                db.execute("ALTER TABLE members RENAME TO old_members")
            db.execute("CREATE TABLE IF NOT EXISTS members(slot INTEGER PRIMARY KEY CHECK(slot>0), account TEXT UNIQUE, folder TEXT UNIQUE)")
            if legacy:
                db.execute("INSERT INTO members SELECT slot,account,folder FROM old_members")
                db.execute("DROP TABLE old_members")

    def capacity(self):
        with self.store.db() as db:
            return db.execute("SELECT capacity FROM space_settings WHERE id=1").fetchone()[0]

    async def resize(self, body: dict):
        limit = body.get("capacity")
        async with self.lock:
            if type(limit) is not int or limit < max(2,len(self.members())) or limit > 2**31-1:
                raise HTTPException(400,"名额至少为 2，且不能少于现有成员人数。")
            with self.store.db() as db:
                db.execute("UPDATE space_settings SET capacity=? WHERE id=1", (limit,))
            return limit

    def members(self):
        with self.store.db() as db:
            return {
                r["slot"]: dict(r)
                for r in db.execute(
                    "SELECT members.*,profiles.name,profiles.role FROM members LEFT JOIN profiles USING(account) ORDER BY slot"
                )
            }

    def status(self):
        return [
            {
                "slot": s,
                **({"member":member_id(row["folder"])} if hasattr(self.store,"local_base") else {}),
                "label": row["name"] or f"成员 {s}",
                "role": row["role"] or "",
                "identified": bool(row["name"]),
                "online": s in self.tasks and not self.tasks[s].done(),
            }
            for s, row in self.members().items()
        ]

    def launch(self, slot):
        row = self.members()[slot]
        fresh = bool(self.flow and self.flow.get("saved") and self.flow["folder"] == row["folder"])

        async def run():
            channel, bus = channel_for(self.root / row["folder"], row["account"])
            if not channel.connect_load_state():
                return
            if not hasattr(self.store,"channels"):
                self.store.channels={}
            account=row["account"]
            channel.welcome = fresh and not row['name']
            self.store.channels[account]=channel
            try:
                await listen(self.store, {account: None}, channel, bus)
            finally:
                if self.store.channels.get(account) is channel:
                    del self.store.channels[account]

        self.tasks[slot] = asyncio.create_task(run())
        self.tasks[slot].add_done_callback(
            lambda t: None if t.cancelled() else t.exception()
        )

    async def stop(self, slot):
        task = self.tasks.pop(slot, None)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def reset(self):
        flow, self.flow = self.flow, None
        if flow:
            await flow["sdk"].close()
            if not flow.get("saved"):
                import shutil

                folder = self.root / flow["folder"]
                if folder.is_dir():
                    shutil.rmtree(folder)

    async def close(self):
        await self.reset()
        for slot in list(self.tasks):
            await self.stop(slot)

    async def start(self):
        async with self.lock:
            await self.reset()
            rows = self.members()
            if len(rows) >= self.capacity():
                raise HTTPException(409, "成员已满，请管理员增加名额。")
            folder = uuid.uuid4().hex
            sdk = self.factory(self.root / folder)
            self.flow = dict(sdk=sdk, folder=folder, id=uuid.uuid4().hex)
            try:
                info = await asyncio.wait_for(sdk.start(force=True), 35)
                self.flow["session"] = info["session_id"]
                return self.pending(info)
            except Exception as exc:
                await self.reset()
                raise HTTPException(
                    502, "暂时无法获取微信二维码，请检查网络后重试。"
                ) from exc

    def pending(self, info):
        import qrcode

        if info.get("qr_url") != self.flow.get("url"):
            buf = io.BytesIO()
            qrcode.make(info["qr_url"]).save(buf, format="PNG")
            self.flow.update(
                url=info["qr_url"], png=buf.getvalue(), rev=uuid.uuid4().hex
            )
        return dict(
            id=self.flow["id"],
            qr="/binding/code/" + self.flow["rev"],
            verify=bool(info.get("challenge")),
            wrong=info.get("verification_failed", False),
        )

    async def poll(self, input: Poll):
        async with self.lock:
            flow = self.flow
            if not flow or flow["id"] != input.id:
                raise HTTPException(410, "二维码已失效。")
            pending = False
            try:
                info = await flow["sdk"].poll(flow["session"], verify_code=input.code)
                if info["status"] == "pending":
                    response = self.pending(info)
                    pending = True
                    return response
                account = info.get("account", "").strip()
                if info["status"] != "succeeded" or not account or account == "*":
                    raise HTTPException(410, "微信未确认绑定，请重新扫码。")
                rows = self.members()
                existing = next(
                    (s for s, r in rows.items() if r["account"] == account), None
                )
                if not existing and len(rows) >= self.capacity():
                    raise HTTPException(409, "成员名额已满。")
                slot = existing or next(s for s in range(1, len(rows)+2) if s not in rows)
                if existing:
                    await self.stop(slot)
                with self.store.db() as db:
                    db.execute(
                        "INSERT INTO members VALUES(?,?,?) ON CONFLICT(slot) DO UPDATE SET folder=excluded.folder WHERE members.account=excluded.account",
                        (slot, account, flow["folder"]),
                    )
                flow["saved"] = True
                if existing:
                    import shutil

                    previous = self.root / rows[existing]["folder"]
                    if (
                        previous.is_dir()
                        and previous.resolve().parent == self.root.resolve()
                    ):
                        shutil.rmtree(previous)
                self.launch(slot)
                return dict(done=True, duplicate=bool(existing), members=self.status())
            finally:
                if not pending:
                    await self.reset()

    async def remove(self, slot: int):
        async with self.lock:
            await self.reset()
            row = self.members().get(slot)
            if not row:
                raise HTTPException(404, "成员不存在。")
            await self.stop(slot)
            with self.store.db() as db:
                if hasattr(self.store,"local_base"):
                    db.execute("UPDATE revisit SET enabled=0 WHERE account=?", (row["account"],))
                db.execute("DELETE FROM members WHERE slot=?", (slot,))
            import shutil

            path = self.root / row["folder"]
            if path.is_dir() and path.resolve().parent == self.root.resolve():
                shutil.rmtree(path)
            return self.status()

    def mount(self, app):
        app.get("/binding")(self.status)
        app.get("/binding/capacity")(self.capacity)
        app.post("/binding/capacity")(self.resize)
        app.post("/binding/start")(self.start)
        app.post("/binding/poll")(self.poll)
        app.delete("/binding/member/{slot}")(self.remove)

        @app.get("/binding/code/{rev}")
        async def code(rev: str):
            if not self.flow or self.flow.get("rev") != rev:
                raise HTTPException(410)
            return Response(self.flow["png"], media_type="image/png")

        @app.delete("/binding/pending/{key}")
        async def cancel(key: str):
            async with self.lock:
                if self.flow and self.flow["id"] == key:
                    await self.reset()
            return True

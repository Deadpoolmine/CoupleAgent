"""Nanobot transport adapter. Only channel identities grant membership."""

import asyncio
import json
import tempfile
import uuid
from pathlib import Path

from .identity import WELCOME, profile
from .recorder import organize
from .runtime import LIMIT, Conflict


def archive(store,members,msg,recorded=None):
    if msg.sender_id not in members or msg.sender_id != msg.chat_id:
        return None
    sender = msg.sender_id
    mid = msg.metadata["message_id"]
    managed = members[sender] is None
    name = profile(store,sender)[0] if managed else members[sender]
    if name is None:
        return "成员已解绑，未保存。"
    voice = msg.content.startswith("[voice] ")
    text = msg.content.removeprefix("[voice] ").strip()
    if "[video]" in text:
        return "暂不支持视频，未保存。"
    if (voice or not msg.media) and text in ("[image]", "[voice]"):
        return "附件接收失败，未保存。"
    transcript = ""
    if voice:
        transcript = text
        text = ""
    for path in msg.media:
        for tag, kind in [("image", "Image"), ("voice", "Audio"), ("file", "File")]:
            text = text.replace(f"[{tag}]\n[{kind}: source: {path}]", "")
    event = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(["weixin", sender, mid])).hex
    failed = []
    for index, path in enumerate(msg.media or [None]):
        try:
            data = b""
            if path:
                with open(path, "rb") as f:
                    data = f.read(LIMIT + 1)
            record = store.add(
                name=Path(path).name if path else "",
                data=data,
                note=text if index == 0 else "",
                author=name or "待署名",
                account=sender if managed else None,
                event=event,
                source=f"{event}:{index}",
                transcript=transcript if index == 0 else "",
            )
            if recorded is not None:
                recorded.append(record["id"])
        except (ValueError, OSError, Conflict):
            failed.append(Path(path).name if path else "消息")
    if failed:
        return "未保存：" + "、".join(failed)
    reply = "记下了。"
    if transcript and not msg.media:
        reply = "只收到语音转写，已记下。"
    elif msg.media and record["kind"] == "audio":
        reply = "原声和转写都记下了。" if transcript else "原声已保存。"
        if not record["url"]:
            reply += "暂时无法播放，可下载原件。"
    return reply + (WELCOME if managed and not name else "")


async def listen(store, members, channel, bus):
    from nanobot.bus.events import OutboundMessage
    from .tools import dispatch
    from .routes import route

    queue = asyncio.Queue()
    worker = asyncio.create_task(organize(store, queue))

    async def handle():
        while True:
            msg = await bus.consume_inbound()
            photos = []
            try:
                recorded = []
                reply = await dispatch(store,members,msg,route("small") or route(),recorded,photos)
                if not worker.done():
                    for key in recorded:
                        queue.put_nowait(key)
            except Exception:
                reply = "原件已保存，回复暂时不可用。" if recorded else "对话暂时不可用，请稍后再试。"
            if reply:
                await deliver(store, channel, msg.chat_id, reply, photos)

    task = asyncio.create_task(handle())
    try:
        await channel.start()
    finally:
        task.cancel()
        worker.cancel()
        await asyncio.gather(task, worker, return_exceptions=True)
        await channel.stop()

async def deliver(store, channel, chat_id, reply, photos):
    from nanobot.bus.events import OutboundMessage

    try:
        await channel.send(OutboundMessage(channel="weixin", chat_id=chat_id, content=reply))
    except Exception as exc:
        print("微信文字发送失败", type(exc).__name__)
    for key in dict.fromkeys(photos):
        try:
            with tempfile.TemporaryDirectory() as tmp:
                photo = Path(tmp) / "photo.jpg"
                data, _, kind = store.media(key)
                if kind != "image":
                    continue
                photo.write_bytes(data)
                await channel.send(OutboundMessage(
                    channel="weixin",chat_id=chat_id,content="",media=[str(photo)]))
        except Exception as exc:
            print("微信照片发送失败",type(exc).__name__)

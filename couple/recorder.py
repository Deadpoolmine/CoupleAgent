"""Asynchronous enrichment of newly archived WeChat records."""

import asyncio
import base64
import os

from .memory import RULES
from .routes import client as connect
from .routes import completion, route
from .runtime import Conflict


def enrich(store, row, client, model, provider="openai-compatible"):
    if row["version"] != 1 or row["caption"]:
        return
    changes = {}
    text = row["note"]
    if row["kind"] == "audio" and not row["transcript"]:
        result = client.post(
            "audio/transcriptions",
            files={"file": ("voice.mp3", store.media(row["id"])[0], "audio/mpeg")},
            data={"model": os.getenv("COUPLE_ASR", "whisper-1")},
        )
        changes["transcript"] = result.raise_for_status().json()["text"].strip()
    text += "\n" + changes.get("transcript", row["transcript"])
    content = [
        {
            "type": "text",
            "text": "记录日期 " + row["date"] + "。投稿材料如下。\n" + text,
        }
    ]
    if row["kind"] == "image":
        encoded = base64.b64encode(store.media(row["id"])[0]).decode()
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": "data:image/jpeg;base64," + encoded},
            }
        )
    prompt = (
        RULES
        + "\n只输出一句不超过60字的正文。照片有人时可描述人数、动作和衣着。不得从脸猜姓名、关系或假定发送人入镜。保留口语细节，不重复日期。若只能复述原话，输出空字符串。"
    )
    caption = completion(
        client,
        model,
        [{"role": "system", "content": prompt}, {"role": "user", "content": content}],
        provider,
    )
    if caption and caption not in (
        row["note"],
        '""',
        changes.get("transcript", row["transcript"]),
    ):
        changes["caption"] = caption
    if changes:
        store.edit(row["id"], row["version"], **changes)


async def organize(store, queue):
    while True:
        key = await queue.get()
        try:
            row = store.get(key)
            if row["kind"] != "audio":
                continue
            cfg = route("default")
            if not cfg:
                continue
            if row["kind"] == "audio" and cfg["provider"] == "openai-responses":
                continue
            with connect(cfg) as conn:
                await asyncio.to_thread(
                    enrich, store, row, conn, cfg["model"], cfg["provider"]
                )
        except (KeyError, Conflict):
            pass
        except Exception:
            print("媒体整理失败，原始记录已保留。")
        finally:
            queue.task_done()

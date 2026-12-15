"""A reading view, derived from one day's versioned sources."""

import asyncio
import datetime as dt
import hashlib
import json

from .extraction import Library


def snapshot(rows):
    return hashlib.sha256(
        json.dumps(sorted((r["id"], r["version"]) for r in rows)).encode()
    ).hexdigest()


def compile_day(rows, passages):
    result = []
    used = set()
    if not isinstance(passages, list):
        raise ValueError("日记格式异常")
    for part in passages:
        text = part["text"].strip()
        refs = part["sources"]
        if not text or len(text) > 250 or not isinstance(refs, list) or not refs:
            raise ValueError("缺少出处")
        ids = []
        for ref in refs:
            if type(ref) != int or not 1 <= ref <= len(rows) or ref in used:
                raise ValueError("出处不匹配")
            r = rows[ref - 1]
            if text in (r["note"], r["transcript"]):
                raise ValueError("直接复述")
            ids.append(r["id"])
            used.add(ref)
        result.append(dict(text=text, ids=ids))
    return result


def quiet_seconds(store, now=None):
    # The MCP process shares the database, but not the web process's event.
    with store.db() as db:
        row = db.execute("SELECT created FROM entries ORDER BY rowid DESC LIMIT 1").fetchone()
    if not row:
        return 0
    elapsed = (now or dt.datetime.now().astimezone()) - dt.datetime.fromisoformat(row[0])
    return max(0, min(60, 60 - elapsed.total_seconds()))


async def organize_days(store):
    while True:
        pending = store.library.pending
        pending.clear()
        delay = quiet_seconds(store)
        if delay:
            try:
                await asyncio.wait_for(pending.wait(), delay)
            except TimeoutError:
                pass
            continue
        result = await store.memory_tools.execute("mcp_memu_organize",{})
        if getattr(result,"is_error",False):
            print("MemU 未能完成整理，将重试")
        elif str(result).strip() == "updated":
            pending = store.library.pending
            store.library = Library(store)
            store.library.pending = pending
        try:
            await asyncio.wait_for(store.library.pending.wait(),15)
        except TimeoutError:
            pass

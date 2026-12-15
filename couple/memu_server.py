"""MemU plugin. The host binds the database, never the language model."""
import asyncio
import os
import json

from mcp.server.fastmcp import FastMCP
from .runtime import Runtime
from .extraction import Library, Chat, SCOPE
from .routes import client, route

mcp = FastMCP("memu")
store = None
lock = asyncio.Lock()


@mcp.tool()
async def recall(question: str) -> str:
    """按完整的自然语言问题回顾两人共同的生活经历和偏好。"""
    async with lock:
        library = Library(store)
        cfg = route("memory_routing") or route()
        if not cfg:
            raise RuntimeError("记忆模型不可用")
        valid = {r["id"]:r for r in store.entries() if library.versions.get(r["id"])==r["version"]}
        # Rebuild retrieval context from current items, including imported events.
        for folder in library.folders():
            entries = folder["items"]
            library.c.categories[folder["id"]].summary = folder["title"]+" "+" ".join(
                i["date"]+" "+i["text"][:25] for i in entries if i["source"] in valid
            )[:640]
        for item in library.i.items.values():
            if item.resource_id in valid:
                item.summary = valid[item.resource_id]["date"]+" "+item.summary
        with client(cfg) as conn:
            library.service.transport = Chat(cfg,conn)
            result = await library.service.retrieve(
                queries=[{"role":"user","content":question}],where=SCOPE)
        lines = []
        for hit in result["items"]:
            item = library.i.items.get(hit["id"])
            if item and all(k in valid for k in library.sources(item)):
                lines.append("归档 "+item.summary)
        return "\n".join(lines)[:2000] or "没有找到相关回忆"


@mcp.tool()
async def year_events(year: int) -> str:
    """按归档年份完整读取 MemU 事件及其照片来源。"""
    if not 1000 <= year <= 9999:
        raise ValueError("年份无效")
    library = Library(store)
    rows = {r["id"]:r for r in store.entries()}
    events = []
    for day in sorted(library.timeline(),key=lambda d:d["date"]):
        if day["date"][:4] != str(year):
            continue
        for item in day["memories"]:
            photos = [k for k in item["sources"] if rows.get(k,{}).get("kind")=="image"]
            events.append(dict(date=day["date"],text=item["text"],photos=photos))
    return json.dumps(events,ensure_ascii=False)


@mcp.tool()
async def organize() -> str:
    """整理共享空间里已授权保存的素材。"""
    async with lock:
        from .daily import quiet_seconds
        if quiet_seconds(store):
            return "idle"
        changed = await store.library.update(route())
        return "updated" if changed else "idle"


if __name__ == "__main__":
    store = Runtime(os.environ["COUPLE_HOME"])
    store.library = Library(store)
    mcp.run(transport="stdio")

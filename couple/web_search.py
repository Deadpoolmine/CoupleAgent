"""Fixed destination search for interactive turns only."""
import json
from urllib.parse import urlsplit

import httpx
from defusedxml import ElementTree


async def search(query):
    query = query.strip()
    if not query or len(query)>120 or not query.isprintable():
        return "请使用简短的公开搜索词。"
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False) as client:
            response = await client.get("https://cn.bing.com/search", params={"format":"rss","q":query})
            response.raise_for_status()
        if len(response.content)>512000:
            return "搜索结果过大，请缩小范围。"
        results = []
        for item in ElementTree.fromstring(response.content).findall("./channel/item"):
            url = item.findtext("link","")
            if urlsplit(url).scheme not in ("http","https"):
                continue
            results.append(dict(title=item.findtext("title","")[:140],url=url[:500],
                                snippet=item.findtext("description","")[:300]))
            if len(results)==5:
                break
        return json.dumps(results,ensure_ascii=False) if results else "没有可用的搜索结果。"
    except (httpx.HTTPError,ValueError,ElementTree.ParseError):
        return "网页搜索暂不可用，请稍后重试。"

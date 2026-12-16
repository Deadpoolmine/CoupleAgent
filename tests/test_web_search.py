import asyncio
import httpx
from couple.web_search import search


def test_search(monkeypatch):
    calls=[]
    async def get(self,url,params):
        calls.append((url,params))
        return httpx.Response(200,request=httpx.Request("GET",url),text="<rss><channel><item><title>OK</title><link>https://example.org/</link></item></channel></rss>")
    monkeypatch.setattr(httpx.AsyncClient,"get",get)
    assert "OK" in asyncio.run(search("天气"))
    asyncio.run(search("a"*121))
    assert calls==[("https://cn.bing.com/search",{"q":"天气","format":"rss"})]

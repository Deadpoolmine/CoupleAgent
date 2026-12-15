import asyncio
import io
import json
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
from couple import memu_server
from couple.extraction import Library
from couple.runtime import Runtime
from couple.weixin import deliver


def test_year_events_and_delivery(tmp_path,monkeypatch):
    store=Runtime(tmp_path)
    lib=Library(store)
    monkeypatch.setattr(memu_server,"store",store)
    data=io.BytesIO()
    Image.new("RGB",(10,8),"green").save(data,"JPEG")
    for i in range(1,10):
        row=store.add(note="照片",date=f"2026-0{i}-01",data=data.getvalue(),name="photo.jpg")
        lib.add(row,[("event",f"旅行{i}",["experiences"])])
    old=store.add(note="去年",date="2025-12-31")
    lib.add(old,[("event","去年",["experiences"])])
    events=json.loads(asyncio.run(memu_server.year_events(2026)))
    assert [e["text"] for e in events]==[f"旅行{i}" for i in range(1,10)]
    assert all(len(e["photos"])==1 for e in events)
    calls=[]
    async def send(msg):
        if msg.media:
            calls.append(Path(msg.media[0]).read_bytes())
            if len(calls)==2:
                raise TimeoutError()
        else:
            calls.append(msg.content)
    asyncio.run(deliver(store,SimpleNamespace(send=send),"test","年度回顾",
                       [e["photos"][0] for e in events[:3]]))
    assert calls[0]=="年度回顾" and len(calls)==4
    assert all(c.startswith(b"\xff\xd8") for c in calls[1:])

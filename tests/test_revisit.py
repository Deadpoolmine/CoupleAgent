import asyncio
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient
from couple import revisit
from couple.runtime import Runtime
from couple.binding import Pairing


def test_revisit(tmp_path, monkeypatch):
    store = Runtime(tmp_path)
    import ipaddress
    store.local_base = revisit.local_base("192.168.1.231", ipaddress.ip_network("192.168.1.0/24"))
    assert store.local_base=="http://192.168.1.231:8765/"
    Pairing(store)
    app = FastAPI()
    revisit.mount(app,store)
    client = TestClient(app)
    with store.db() as db:
        db.execute("INSERT INTO members VALUES(1,'a','one'),(2,'b','two')")
    store.channels = {a:SimpleNamespace(send=AsyncMock()) for a in ("a","b")}
    days = [{"date":"2025-12-15","memories":[{"id":"memory1","text":"一起看雪","sources":["1"]}]}]
    store.library = SimpleNamespace(timeline=lambda **kw:days)
    monkeypatch.setattr(revisit,"route",lambda *args:True)
    monkeypatch.setattr(revisit,"choose",AsyncMock(side_effect=lambda cfg,items:items[0]))

    def check(hour, day=15):
        asyncio.run(revisit.tick(store, lambda:datetime(2026,12,day,hour)))

    check(19)
    assert not revisit.choose.called
    url = "/setup/revisit/1"
    assert client.post(url,json={"enabled":True}).status_code==400
    args = {"enabled":True,"member":revisit.member_id("one")}
    assert client.post(url,json=args).json()==[1]
    check(18)
    assert not revisit.choose.called
    check(19)
    check(20)
    days[0]["date"]="2025-12-16"
    check(19,16)
    assert revisit.choose.await_count==1
    assert not store.channels["b"].send.called
    sent=store.channels["a"].send
    assert sent.await_count==1
    assert sent.await_args.args[0].content.endswith(store.local_base+"#memory=memory1")
    assert client.post(url,json=dict(args,enabled=False)).json()==[]
    days[0]["date"]="2025-12-25"
    check(19,25)
    assert sent.await_count==1

import asyncio
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
import io
from couple.binding import Pairing
from couple.runtime import Runtime
from couple.messages import SharedMessage
from nanobot.agent.tools.registry import ToolRegistry

def test_message(tmp_path):
    db=Runtime(tmp_path)
    Pairing(db)
    with db.db() as sql:
        sql.executemany("INSERT INTO members VALUES(?,?,?)",[(1,"a","one"),(2,"b","two")])
    buf=io.BytesIO()
    Image.new("RGB",(30,40),"green").save(buf,"PNG")
    db.add(name="a.png",data=buf.getvalue())
    calls=[]
    async def send(m):
        calls.append((m.chat_id,m.content,[Path(x).read_bytes()[:2] for x in m.media]))
    db.channels={"b":SimpleNamespace(send=send)}
    t=ToolRegistry()
    t.register(SharedMessage(db,"a"))
    assert "recipient" in t.get_definitions()[0]["function"]["parameters"]["properties"]
    def run(ref):
        return asyncio.run(t.execute("message",dict(recipient="partner",content="test",media=[ref])))
    assert getattr(run("1"),"is_error",False)
    t.get("message").listed=True
    assert getattr(run("../x"),"is_error",False)
    assert "微信" in run("1")
    run("1")
    assert calls==[("b","test",[bytes([255,216])])]
    with db.db() as sql:
        sql.execute("DELETE FROM members WHERE slot=2")
    assert getattr(asyncio.run(t.execute("message",dict(recipient="partner",content="again"))),"is_error",False)
    assert len(calls)==1


def test_pdf_text_fallback_is_failure(tmp_path,monkeypatch):
    from couple.binding import channel_for
    from nanobot.channels.weixin.runtime import WeixinChannel
    import pytest
    channel,_=channel_for(tmp_path,"a")
    async def fallback(self,msg):
        return None
    monkeypatch.setattr(WeixinChannel,"send",fallback)
    with pytest.raises(RuntimeError,match="PDF"):
        asyncio.run(channel.send(SimpleNamespace(media=["album.pdf"])))


def test_pdf_sent_once_to_requester(tmp_path,monkeypatch):
    from couple import canvas
    db=Runtime(tmp_path)
    Pairing(db)
    with db.db() as sql:
        sql.execute("INSERT INTO members VALUES(1,'a','one')")
    calls=[]
    async def send(m):
        calls.append((m.chat_id,Path(m.media[0]).read_bytes()))
    db.channels={"a":SimpleNamespace(send=send)}
    monkeypatch.setattr(canvas,"load",lambda store:{"title":"test"})
    monkeypatch.setattr(canvas,"export",lambda store,draft:b"%PDF")
    tool=SharedMessage(db,"a")
    asyncio.run(tool.execute("self","",["album"]))
    asyncio.run(tool.execute("self","again",["album"]))
    assert calls==[("a",b"%PDF")]

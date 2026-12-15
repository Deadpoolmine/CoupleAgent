import asyncio
import io
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
import pytest
from nanobot.agent.tools.registry import ToolRegistry
from couple import canvas
from couple.binding import Pairing
from couple.runtime import Runtime
from couple.messages import SharedMessage
from couple.album_tools import register_album_tools


@pytest.fixture
def album(tmp_path):
    db=Runtime(tmp_path)
    Pairing(db)
    with db.db() as sql:
        sql.execute("INSERT INTO members VALUES(1,'a','one')")
    for i in range(6):
        buf=io.BytesIO()
        Image.new("RGB",(100,80),(i*35,50,80)).save(buf,"PNG")
        db.add(name=f"{i}.png",data=buf.getvalue(),caption=str(i))
    asyncio.run(canvas.compose(db,lambda *_:dict(title="旧",pages=[dict(photo=i,text=str(i)) for i in range(1,5)])))
    tools=ToolRegistry()
    msg=SharedMessage(db,"a")
    msg.listed=True
    register_album_tools(tools,db,msg)
    def call(name,**args):
        return asyncio.run(tools.execute(name,args))
    return db,call,msg


def test_edit(album):
    db,call,msg=album
    old=canvas.load(db)
    assert "旧" in call("read_album")
    def apply(*changes):
        assert "已保存" in call("edit_album",changes=list(changes))
    apply(dict(action="title",text="新版"),dict(action="theme",theme="luna"),
          dict(action="layout",page=1,layout="hero"),dict(action="cover",slot=3),
          dict(action="crop",slot=1,x=5,y=0,width=80,height=90),
          dict(action="pose",slot=1,angle=8,size=.85,x=480,y=380),
          dict(action="caption",slot=1,text="海边"))
    d=canvas.load(db)
    assert d["template"]=="luna" and d["title"]=="新版"
    p=d["pages"][0]
    assert p["id"]==old["pages"][2]["id"] and p["text"]=="海边"
    assert p["layout"]=="hero" and p["crop"]["x"]==5 and p["pose"]["angle"]==8
    free=[k for k,r in msg.refs.items() if r["id"] not in {p["id"] for p in d["pages"]}]
    apply(dict(action="uncrop",slot=1),dict(action="swap",slot=1,other=2),
          dict(action="add",media=free[0]),dict(action="replace",slot=4,media=free[1]),
          dict(action="shuffle",page=1))
    assert "海边" in call("read_album",page=1)
    assert "slot" in call("read_album",page=2)
    apply(dict(action="reset",page=1),dict(action="remove",slot=4))
    assert all("pose" not in p for p in canvas.load(db)["pages"])
    assert len(db.entries())==6


def test_no_partial_edit_or_lost_update(album):
    db,call,_=album
    old=canvas.load(db)
    assert call("edit_album",changes=[dict(action="title",text="失败"),dict(action="remove",slot=77)]).is_error
    assert canvas.load(db)==old
    canvas.save(db,dict(old,title="网页保存"))
    assert call("edit_album",changes=[dict(action="title",text="并发")]).is_error
    assert canvas.load(db)["title"]=="网页保存"


def test_preview(album):
    db,call,_=album
    sent=[]
    async def receive(m):
        with Image.open(m.media[0]) as img:
            sent.append((m.chat_id,img.size))
    db.channels={"a":SimpleNamespace(send=receive)}
    assert "预览" in call("preview_album",page=0)
    assert sent==[("a",(1080,1527))]

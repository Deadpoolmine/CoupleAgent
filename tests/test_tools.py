import asyncio
from types import SimpleNamespace
from couple.runtime import Runtime
from couple.binding import Pairing
from couple.tools import dispatch, registry, JournalTool


def test_tools(tmp_path, monkeypatch):
    db = Runtime(tmp_path)
    pair = Pairing(db)
    with db.db() as sql:
        sql.executemany(
            "INSERT INTO members VALUES(?,?,?)", [(1, "a", "one"), (2, "b", "two")]
        )

    async def run(cfg, tools, messages):
        text = messages[-1]["content"]
        name, args = {
            "你叫我星星吧。": ("set_my_profile",dict(name="星星")),
            "以后请叫我月亮吧": ("set_my_profile",dict(name="月亮")),
            "她叫我星星吧": ("set_my_profile",dict(name="星星")),
            "不要叫我月亮": ("set_my_profile",dict(name="月亮")),
            "你叫我起床吧": ("set_my_profile",dict(name="起床")),
            "说我是老婆": ("set_my_role",dict(role="老婆")),
            "把我上一条的图注改成海边": ("correct_my_entry",dict(field="图注",value="海边")),
        }.get(text,("get_my_profile",{}))
        if text in ("她叫我星星吧","不要叫我月亮","你叫我起床吧"):
            return SimpleNamespace(error=None,final_content="请告诉我")
        return SimpleNamespace(error=None,final_content=str(await tools.execute(name,args)))
    monkeypatch.setattr("couple.tools.run_turn",run)
    def send(text, mid="1", sender="b"):
        return asyncio.run(
            dispatch(
                db,
                {sender: None},
                SimpleNamespace(
                    content=text,
                    metadata={"message_id": mid},
                    sender_id=sender,
                    chat_id=sender,
                    media=[],
                ),
                cfg={'model':'test'},
            )
        )

    db.local_base = "http://192.168.1.231:8765/"
    first = send("[voice] 你叫我星星吧。")
    assert "星星" in first and first.count(db.local_base)==1
    renamed = send("以后请叫我月亮吧", "2")
    assert "月亮" in renamed and db.local_base not in renamed
    send("你叫我星星吧")
    assert pair.status()[1]["label"] == "月亮"
    assert not pair.status()[0]["identified"]
    assert not db.entries()
    assert "请告诉我" in send("她叫我星星吧", "3")
    assert "请告诉我" in send("不要叫我月亮", "4")
    tools = registry(db, "b", "你叫我桃子吧", "5")
    asyncio.run(tools.execute("set_my_profile", {"name": "桃子", "account": "a"}))
    assert not pair.status()[0]["identified"]
    assert pair.status()[1]["label"] == "月亮"
    assert "月亮" in send("我是谁？", "6")
    assert send("我叫小花", "7", "unknown") is None

    assert "请告诉我" in send("你叫我起床吧", "8")
    assert "老婆" in send("说我是老婆", "9")
    first = db.add(note="第一人", account="a")
    second = db.add(note="第二人", account="b")
    assert "更正" in send("把我上一条的图注改成海边", "10")
    assert db.get(first["id"])["caption"] == ""
    assert db.get(second["id"])["caption"] == "海边"


def test_agent_memory_and_questions(tmp_path,monkeypatch):
    from couple.extraction import Library
    store=Runtime(tmp_path)
    Pairing(store)
    store.library=Library(store)
    with store.db() as sql:
        sql.executemany("INSERT INTO members VALUES(?,?,?)",[(1,"a","one"),(2,"b","two")])
        sql.execute("INSERT INTO profiles VALUES('b','星星','妻子')")
    from nanobot.agent.tools.registry import ToolRegistry
    store.memory_tools=ToolRegistry()
    store.memory_tools.register(JournalTool("mcp_memu_recall","回忆",{"question":"问题"},lambda question:store.library.timeline()[0]["memories"][0]["text"]))
    def ask(actor,mid,text,cfg=True):
        msg=SimpleNamespace(sender_id=actor,chat_id=actor,metadata={"message_id":mid},content=text,media=[])
        return asyncio.run(dispatch(store,{actor:None},msg,cfg))
    async def run(cfg,tools,messages):
        assert "星星" in messages[0]["content"]
        if messages[-1]["content"]=="今天去了海边":
            reply=await tools.execute("remember",{})
        elif messages[-1]["content"]=="去了哪里":
            assert len(messages)==2
            reply=await tools.execute("mcp_memu_recall",{"question":"去了哪里"})
        else:
            reply="星星是你的妻子"
        return SimpleNamespace(error=None,final_content=str(reply))
    monkeypatch.setattr("couple.tools.run_turn",run)
    assert "妻子" in ask("a","1","[voice] 星星是谁")
    assert "未保存" in ask("a","2","我是谁",None)
    assert not store.entries()
    ask("a","3","今天去了海边")
    assert store.library.pending.is_set()
    assert ask("a","3","今天去了海边") is None
    store.library.add(store.entries()[0],[("event","一起去了海边",["experiences"])])
    assert "一起去了海边" in ask("b","4","去了哪里")
    assert len(store.entries())==1


def test_freeform_tool_arguments(tmp_path):
    store = Runtime(tmp_path)
    Pairing(store)
    with store.db() as db:
        db.execute("INSERT INTO members VALUES(1,'a','one')")
    tools = registry(store,"a","落款用阿七，以后都这样","1")
    asyncio.run(tools.execute("set_my_profile",{"name":"阿七"}))
    asyncio.run(tools.execute("set_my_role",{"role":"伴侣"}))
    assert "伴侣" in str(asyncio.run(tools.execute("get_my_profile",{})))
    row=store.add(note="春天",account="a")
    asyncio.run(tools.execute("correct_my_entry",{"field":"图注","value":"湖畔"}))
    assert store.get(row["id"])["caption"]=="湖畔"

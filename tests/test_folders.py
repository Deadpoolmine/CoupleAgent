from couple.runtime import Runtime
from couple.extraction import Library, SCOPE


def test_links(tmp_path):
    db = Runtime(tmp_path)
    lib = Library(db)
    a = db.add(note="我们在海边", date="2025-01-01")
    b = db.add(note="你在山上", date="2026-02-02")
    lib.add(a, [("event", "海边", ["activities", "experiences"])])
    lib.add(b, [("event", "山上", ["activities"])])
    folders = {f["name"]: f for f in lib.folders()}
    assert len(folders) == 2
    assert [i["text"] for i in folders["activities"]["items"]] == ["山上", "海边"]
    assert Library(Runtime(tmp_path)).folders() == lib.folders()
    lib.r.unlink_item_category(
        folders["experiences"]["items"][0]["id"], folders["experiences"]["id"]
    )
    assert [f["name"] for f in lib.folders()] == ["activities"]
    db.remove(b["id"], 1)
    assert len(lib.folders()[0]["items"]) == 1
    db.edit(a["id"], 1, caption="新文字")
    assert lib.folders() == []


def test_one_day_many_sources(tmp_path):
    db = Runtime(tmp_path)
    lib = Library(db)
    rows = [db.add(note=x, date="2026-01-02") for x in ("海边", "捡贝壳", "晚饭")]
    lib.replace_day(
        rows,
        [
            ("event", "[1,2] 在海边捡贝壳。", ["experiences", "activities"]),
            ("event", "[3] 吃晚饭。", ["experiences"]),
            ("profile", "[1] 喜欢海边。", ["preferences"]),
        ],
    )
    restored = Library(Runtime(tmp_path))
    assert len(restored.timeline()) == 1
    memories = restored.timeline()[0]["memories"]
    assert len(memories) == 2
    assert memories[0]["sources"] == [r["id"] for r in rows[:2]]
    db.remove(rows[1]["id"], 1)
    assert [m["text"] for m in restored.timeline()[0]["memories"]] == ["吃晚饭。"]


def test_memu_preview_then_shared_event(tmp_path, monkeypatch):
    import asyncio
    import io
    from PIL import Image
    from couple import extraction
    db = Runtime(tmp_path)
    lib = Library(db)
    stream = io.BytesIO()
    Image.new("RGB", (20, 30), "green").save(stream, "PNG")
    image = db.add(name="park.png", data=stream.getvalue())
    voice = db.add(note="在公园散步")
    cfg = dict(endpoint="http://localhost", model="test", provider="test")
    monkeypatch.setattr(extraction, "route", lambda *a, **kw: cfg)
    def recognize(conn, model, messages, provider):
        assert messages[1]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
        return "<detailed_description>公园</detailed_description><caption>公园的树</caption>"
    monkeypatch.setattr(extraction,"completion",recognize)
    async def chat(self, prompt, system_prompt=None):
        if prompt.startswith('按独立话题'):
            return '{"segments":[{"start":0,"end":1}]}'
        if prompt.startswith("只提取事件"):
            assert "公园的树" in prompt and "在公园散步" in prompt
            return "<item><memory><content>[0,1] 在公园树下散步。</content><categories><category>activities</category></categories></memory></item>"
        return "<item></item>"
    monkeypatch.setattr(extraction.Chat,"chat",chat)
    asyncio.run(lib.update(cfg))
    assert set(lib.timeline()[0]["memories"][0]["sources"]) == {image["id"],voice["id"]}
    assert db.media(image["id"],original=True)[0] == stream.getvalue()

    db.add(note="晚上跑步", date=image["date"])
    ordered=list(reversed(db.entries()))
    lib.replace_day(ordered,[("event","[1] 公园",["experiences"]),("event","[2] 散步",["experiences"]),("event","[3] 夜跑",["experiences"])])
    assert sorted(len(m["sources"]) for m in lib.timeline()[0]["memories"]) == [1,1,1]


def test_sources_follow_memu_not_app_event(tmp_path):
    import pytest
    db = Runtime(tmp_path)
    lib = Library(db)
    a = db.add(note="我是星星不是星")
    b = db.add(note="公园")
    a = db.edit(a["id"], a["version"], event=b["event"])
    lib.replace_day([a,b], [("event","[1] 模型返回的正文", ["activities"])])
    before = lib.timeline()
    assert before[0]["memories"][0]["sources"] == [a["id"]]
    assert before[0]["memories"][0]["text"] == "模型返回的正文"
    assert [f["name"] for f in lib.folders()] == ["activities"]
    with pytest.raises(ValueError):
        lib.replace_day([a,b], [("event","[3] 无效", ["activities"])])
    assert lib.timeline() == before


def test_transcript_is_not_a_memory(tmp_path):
    store = Runtime(tmp_path)
    lib = Library(store)
    row = store.add(note="原话")
    lib.replace_day([row], [
        ("event","[1] 2026-12-14T21:56:08.775986+08:00 [user]: 甲 文字 原话",["experiences"]),
        ("event","[1] [user]: 甲 文字 原话",["experiences"]),
        ("event","[1] 晚上 21:56 一起回家。",["experiences"]),
    ])
    assert [m["text"] for m in lib.timeline()[0]["memories"]] == ["晚上 21:56 一起回家。"]
    assert store.get(row["id"])["note"]=="原话"


def test_incremental_restart_edit_delete_and_render(tmp_path,monkeypatch):
    import asyncio
    from couple import extraction
    db=Runtime(tmp_path)
    cfg=dict(endpoint="http://localhost",model="test",provider="test")
    calls=[]
    def respond(conn,model,messages,provider):
        prompt=messages[1]["content"]
        if prompt.startswith("按独立话题"):
            return '{"segments":[{"start":0,"end":0}]}'
        if prompt.startswith("只提取事件"):
            calls.append(prompt)
            return "<item><memory><content>[0] 客观摘要</content><categories><category>experiences</category></categories><display_text>我们的日记</display_text></memory></item>"
        return "<item></item>"
    monkeypatch.setattr(extraction,"completion",respond)
    lib=Library(db)
    first=db.add(note="早晨爬山")
    asyncio.run(lib.update(cfg))
    card=lib.timeline(display=True)[0]["memories"][0]
    assert card["text"]=="我们的日记"
    assert lib.timeline()[0]["memories"][0]["text"]=="客观摘要"
    second=db.add(note="晚上散步")
    asyncio.run(lib.update(cfg))
    assert len(calls)==2 and "早晨爬山" not in calls[1] and "晚上散步" in calls[1]
    lib=Library(db)
    asyncio.run(lib.update(cfg))
    assert len(calls)==2 and card in lib.timeline(display=True)[0]["memories"]
    db.edit(second["id"],1,caption="夜游")
    asyncio.run(lib.update(cfg))
    assert len(calls)==3 and "夜游" in calls[2] and "早晨爬山" not in calls[2]
    db.remove(second["id"],2)
    asyncio.run(lib.update(cfg))
    assert len(calls)==3 and lib.timeline(display=True)[0]["memories"]==[card]
    assert lib.versions=={first["id"]:1}

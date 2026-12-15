import asyncio
import io
import pytest
from PIL import Image
from couple.runtime import Runtime, Conflict
from couple.canvas import compose, canvas_tools, load, export
from couple.tools import registry


def test_canvas(tmp_path):
    db = Runtime(tmp_path)
    buf = io.BytesIO()
    Image.new("RGB", (42, 90), "green").save(buf, "PNG")
    photo = db.add(name="a.png", data=buf.getvalue(), caption="河边", date="2024-03-04")
    note = db.add(note="看到一条船", date="2024-03-04")

    def plan(rows, tools):
        assert {r["date"] for r in rows} == {"2024-03-04"}
        assert len(rows) == 2
        return {
            "title": "小船",
            "pages": [
                {
                    "photo": next(r["ref"] for r in rows if r["kind"] == "image"),
                    "text": "河边的小船。",
                }
            ],
        }

    assert set(registry(db, None, "", "").tool_names) == {
        "set_my_profile",
        "set_my_role",
        "get_my_profile",
        "correct_my_entry",
    }
    assert set(canvas_tools([], {}).tool_names) == {"fill_album_canvas"}
    draft = asyncio.run(compose(db, plan))
    assert draft["pages"][0]["id"] == photo["id"]
    assert load(Runtime(tmp_path)) == draft
    assert draft["template"] == "free"
    from couple.canvas import save
    for name in ("paws","meadow","luna","film","sage","blue","rose"):
        save(db,dict(draft,template=name))
        assert load(db)["template"] == name
    pdf = export(db, dict(draft,template="paws"))
    assert pdf.startswith(b"%PDF")
    assert pdf.count(b"/MediaBox") == 2
    db.remove(note["id"], 1)
    assert load(db) is None
    with pytest.raises(Conflict):
        export(db, draft)
    with pytest.raises(ValueError):
        asyncio.run(
            compose(
                db, lambda *_: {"title": "伪造", "pages": [{"photo": 99, "text": ""}]}
            )
        )


def test_canvas_refs_with_interleaved_records(tmp_path):
    store = Runtime(tmp_path)
    buf = io.BytesIO()
    Image.new("RGB",(30,20),"red").save(buf,"JPEG")
    pictures=[]
    for i in range(3):
        store.add(note="散步")
        pictures.append(store.add(name="a.jpg",data=buf.getvalue()))
    attempts=[]
    def plan(rows, tools):
        assert [r["ref"] for r in rows if r["kind"]=="image"]==[1,2,3]
        assert all(r["ref"] is None for r in rows if r["kind"]!="image")
        attempts.append(True)
        return dict(title="海边",pages=[dict(photo=n,text="") for n in ([1,1] if len(attempts)==1 else [3,1])])
    draft=asyncio.run(compose(store,plan))
    assert [p["id"] for p in draft["pages"]]==[pictures[2]["id"],pictures[0]["id"]]


def test_revision_keeps_existing_until_different(tmp_path):
    from couple.canvas import save
    store = Runtime(tmp_path)
    for color in ("green","red"):
        buf = io.BytesIO()
        Image.new("RGB",(24,32),color).save(buf,"PNG")
        store.add(name=color+".png",data=buf.getvalue())
    def plan(title):
        return dict(title=title,template="paws",pages=[
            dict(photo=i,text="",layout="hero") for i in (1,2)])
    old=asyncio.run(compose(store,lambda *_:plan("旧版")))
    with pytest.raises(ValueError, match="相似"):
        asyncio.run(compose(store,lambda *_:plan("旧版。")))
    assert load(store)==old
    def racing(*_):
        save(store,dict(old,title="手动编辑"))
        return plan("新版")
    with pytest.raises(Conflict):
        asyncio.run(compose(store,racing))
    assert load(store)["title"]=="手动编辑"
    new=asyncio.run(compose(store,lambda *_:plan("新版")))
    assert new["pages"][0]["id"]==old["pages"][0]["id"]
    assert new["pages"][0]["layout"]!="hero"


def test_album_timeline_and_units():
    from couple.canvas import chronological,sheet_groups
    units={"a":"2026-02-17/a","b":"2026-02-17/b","c":"2026-05-24","d":"2026-01-21","e":"2026-02-17/a"}
    result=chronological([dict(id=k,text=k) for k in "acebd"],units)
    assert [[p["text"] for p in group] for group in sheet_groups(result)]==[["d"],["a","e"],["b"],["c"]]
    assert [len(g) for g in sheet_groups([{"unit":"same"}]*5)]==[4,1]

def test_continuous_story_cannot_jump_months():
    from couple.canvas import chronological,sheet_groups
    units={"a":"2026-02-17/a","b":"2026-02-18/b","c":"2026-05-24"}
    groups=sheet_groups(chronological([dict(id=k,scene=1) for k in "cab"],units))
    assert [[p["id"] for p in g] for g in groups]==[["a","b"],["c"]]

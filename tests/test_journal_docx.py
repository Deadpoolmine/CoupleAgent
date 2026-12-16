import zipfile
import pytest
from couple.runtime import Runtime
from couple.imports import commit, extract, by_date


def test_journal(tmp_path):
    store=Runtime(tmp_path)
    path=tmp_path/"journal.docx"
    def write(lines):
        with zipfile.ZipFile(path,"w") as z:
            z.writestr("word/document.xml","<doc>"+"".join(f"<p><t>{t}</t></p>" for t in lines)+"</doc>")
    write(["2025年","9月13日","散步","2026年春节","初四，拜年","5月8号","看花"])
    commit(store,path,by_date(extract(path)))
    commit(store,path,by_date(extract(path)))
    assert sorted(r["date"] for r in store.entries())==["2025-09-13","2026-02-17","2026-02-20","2026-05-08"]
    from couple.extraction import Library
    library = Library(store)
    index = {row["id"]:row for row in store.entries()}
    assert library.index_journals(index)
    assert not library.index_journals(index)
    assert sum(len(day["memories"]) for day in Library(store).timeline()) == 4
    write(["2026年","3月32号","无效"])
    with pytest.raises(ValueError):
        commit(store,path,by_date(extract(path)))
    assert len(store.entries())==4


def test_old_docx_caption_is_not_diary_text(tmp_path):
    from couple.extraction import Library
    store = Runtime(tmp_path)
    a = store.add(note="猪油面",source="docx:a")
    b = store.add(caption="自动图注",note="",source="docx:b",transcript="图片")
    lib = Library(store)
    lib.insert(a,[("event","猪油面\n自动图注",["experiences"])],[a["id"],b["id"]])
    lib.versions = lib.signature(store.entries())
    assert lib.timeline(display=True)[0]["memories"][0]["text"] == "猪油面"


@pytest.mark.parametrize("suffix,content",[
    ("txt","2025年1月3日 散步"),
    ("md","## 2025-01-03\n散步"),
    ("csv","日期,内容\n2025-01-03,散步"),
])
def test_import_tools(tmp_path,suffix,content):
    import asyncio
    from types import SimpleNamespace
    from couple.tools import JournalTool,ToolRegistry
    from couple.imports import register_imports
    store=Runtime(tmp_path)
    store.library=SimpleNamespace(request_update=lambda:None)
    tools=ToolRegistry()
    path=tmp_path/("input1."+suffix)
    path.write_text(content,encoding="utf-8")
    register_imports(tools,store,tmp_path,[path],JournalTool)
    def call(name,**kw):
        return str(asyncio.run(tools.execute(name,{"file":"1",**kw})))
    assert "先生成" in call("save_import")
    assert "散步" in call("read_attachment")
    assert "2025-01-03" in call("plan_import")
    assert not store.entries()
    assert "已导入" in call("save_import")
    assert "重复" in call("save_import")
    assert len(store.entries())==1
    assert store.entries()[0]["note"]=="散步"

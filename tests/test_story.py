import asyncio
from couple.runtime import Runtime
from couple.extraction import Library
from couple.story import Story


def test_life(tmp_path):
    store = Runtime(tmp_path)
    store.library = Library(store)
    calls = []

    def write(level, material):
        calls.append(level)
        return " ".join(r["text"] for r in material)

    story = Story(store)

    def add(date, text):
        row = store.add(date=date, note=text)
        store.library.add(row, [("event", text, ["experiences"])])
        return row

    def refresh():
        asyncio.run(story.refresh(write))

    old = add("2024-01-02", "捡贝壳")
    refresh()
    assert len(story.read()["chapters"]) == 1
    assert not story.read()["overview"]
    add("2026-02-03", "回到海边")
    refresh()
    assert story.read()["overview"] == "捡贝壳 回到海边"
    calls.clear()
    refresh()
    assert calls == []
    assert Story(store).read() == story.read()
    store.remove(old["id"], 1)
    assert "捡贝壳" not in str(story.read())
    refresh()
    assert len(story.read()["chapters"]) == 1
    assert not story.read()["overview"]

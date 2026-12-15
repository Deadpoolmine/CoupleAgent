import pytest

from couple.daily import compile_day, snapshot
from couple.runtime import Runtime


def test_journal(tmp_path):
    db = Runtime(tmp_path)
    a = db.add(note="一起去河边", date="2026-02-01")
    b = db.add(transcript="看到小船", date=a["date"])
    db.add(note="另一日", date="2026-03-01")
    rows = [a, b]
    with pytest.raises(ValueError):
        compile_day(rows, [{"text": "跨天", "sources": [3]}])
    with pytest.raises(ValueError):
        compile_day(rows, [{"text": "看到小船", "sources": [2]}])
    result = compile_day(
        rows, [{"text": "我们去河边，看见一条小船。", "sources": [1, 2]}]
    )
    assert result[0]["ids"] == [a["id"], b["id"]]
    db.cache_day(a["date"], snapshot(rows), result)
    assert Runtime(tmp_path).timeline()[1]["journal"] == result
    db.edit(b["id"], 1, transcript="看到大船")
    assert not db.timeline()[1].get("journal")
    db.remove(a["id"], 1)
    assert db.entries()[-1]["transcript"] == "看到大船"

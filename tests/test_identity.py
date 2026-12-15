from types import SimpleNamespace

from couple.binding import Pairing
from couple.runtime import Runtime
from couple.weixin import archive
from couple.identity import profile


def test_identity(tmp_path):
    db = Runtime(tmp_path)
    pairing = Pairing(db)
    with db.db() as sql:
        sql.executemany(
            "INSERT INTO members VALUES(?,?,?)",
            [(1, "a", "folder1"), (2, "b", "folder2")],
        )

    assert "怎么称呼" in profile(db,"a")[1]
    assert profile(db,"a",nickname="小满",relationship="小林的女朋友")[0]=="小满"
    assert "换" in profile(db,"b",nickname="小满")[1]
    assert profile(db,"b",nickname="小林")[0]=="小林"
    assert pairing.status()[0]["role"]=="小林的女朋友"
    assert Pairing(Runtime(tmp_path)).status()[1]["label"]=="小林"
    assert not db.entries()
    msg=SimpleNamespace(sender_id="a",chat_id="a",metadata={"message_id":"1"},media=[],content="一起看海")
    archive(db,{"a":None},msg)
    assert db.entries()[0]["author"]=="小满"
    profile(db,"a",nickname="小夏")
    assert db.entries()[0]["author"]=="小夏"
    with db.db() as sql:
        sql.execute("DELETE FROM members WHERE slot=1")
    assert profile(db,"a",nickname="月亮")== (None,None)
    assert "解绑" in archive(db,{"a":None},msg)

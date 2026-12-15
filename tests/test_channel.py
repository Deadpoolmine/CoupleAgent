from types import SimpleNamespace

from couple.runtime import Runtime
from couple.weixin import archive


def test_two_people(tmp_path):
    db = Runtime(tmp_path)
    members = {"1": "阿青", "2": "小林"}

    def send(who, text, media=None):
        return archive(
            db,
            members,
            SimpleNamespace(
                sender_id=who,
                chat_id=who,
                metadata={"message_id": "1"},
                content=text,
                media=media or [],
            ),
        )

    assert send("3", "你好") is None
    assert send("1", "晚霞") == "记下了。"
    send("1", "晚霞")
    send("2", "晚饭")
    assert {r["author"] for r in db.entries()} == set(members.values())
    assert db.entries("晚霞")[0]["note"] == "晚霞"
    assert "未保存" in send("2", "[image]", [str(tmp_path / "x.jpg")])
    assert len(db.entries()) == 2


def test_transcription(tmp_path):
    db = Runtime(tmp_path)
    msg = SimpleNamespace(
        sender_id="a",
        chat_id="a",
        metadata={"message_id": "voice"},
        content="[voice] 听见了吗",
        media=[],
    )
    assert "只收到语音转写" in archive(db, {"a": "甲"}, msg)
    assert db.entries()[0]["transcript"] == "听见了吗"
    assert not db.entries()[0]["note"]


def test_audio(tmp_path):
    import io
    import shutil
    import wave

    import pytest

    if not shutil.which("ffmpeg"):
        pytest.skip("requires FFmpeg")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, 8000, 0, "NONE", ""))
        out.writeframes(bytes(16000))
    db = Runtime(tmp_path)
    r = db.add(name="原声.wav", data=buf.getvalue())
    assert r["kind"] == "audio"
    assert db.media(r["id"], True)[0] == buf.getvalue()
    assert db.media(r["id"])[0]


def test_photo_recorder(tmp_path):
    import httpx
    from PIL import Image

    from couple.recorder import enrich

    tags = Image.Exif()
    tags[34665] = {36867: "2024:02:03 18:23:11"}
    path = tmp_path / "day.jpg"
    Image.new("RGB", (50, 60)).save(path, exif=tags)
    msg = SimpleNamespace(
        sender_id="a",
        chat_id="a",
        metadata={"message_id": "p"},
        media=[str(path)],
        content="海边",
    )
    db = Runtime(tmp_path)
    q = []
    assert archive(db, {"a": "甲"}, msg, q) == "记下了。"
    row = db.get(q[0])
    assert row["date"] == "2024-02-03"

    def respond(request):
        assert b"image_url" in request.content
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "海上有船。"}}]}
        )

    with httpx.Client(
        base_url="http://localhost/v1/", transport=httpx.MockTransport(respond)
    ) as c:
        enrich(db, row, c, "test")
        assert db.get(q[0])["caption"] == "海上有船。"
        db.edit(q[0], 2, caption="手改")
        enrich(db, db.get(q[0]), c, "test")
        assert db.get(q[0])["caption"] == "手改"

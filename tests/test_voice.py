import asyncio
import subprocess
from pathlib import Path
from unittest.mock import AsyncMock
from couple.binding import channel_for
from couple.weixin import archive
from couple.runtime import Runtime


def test_wechat_voice(tmp_path):
    raw = subprocess.check_output(
        [
            "node",
            "-e",
            "require('silk-wasm').encode(Buffer.alloc(48000),24000).then(x=>process.stdout.write(x.data))",
        ],
        cwd="web",
    )
    path = tmp_path / "test.silk"
    path.write_bytes(raw)

    async def inbound():
        channel, bus = channel_for(tmp_path, "a")
        channel._start_typing = AsyncMock()
        channel._download_media_item = AsyncMock(return_value=str(path))
        await channel._process_message(
            {
                "message_id": "1",
                "from_user_id": "a",
                "item_list": [
                    {
                        "type": 3,
                        "voice_item": {
                            "text": "听见了吗",
                            "media": {"full_url": "fixture"},
                        },
                    }
                ],
            }
        )
        return await asyncio.wait_for(bus.consume_inbound(), 2)

    msg = asyncio.run(inbound())
    assert msg.media == [str(path)]
    store = Runtime(tmp_path)
    assert archive(store, {"a": "甲"}, msg) == "原声和转写都记下了。"
    entry = Runtime(tmp_path).entries()[0]
    assert entry["transcript"] == "听见了吗" and entry["kind"] == "audio"
    assert store.media(entry["id"], True)[0] == raw
    assert store.media(entry["id"])[0].startswith(b"ID3")


def test_raw_survives_decoder_failure(tmp_path, monkeypatch):
    db = Runtime(tmp_path)
    monkeypatch.setenv("PATH", "")
    raw = b"#!SILK_V3" + bytes(10)
    row = db.add(name="a.silk", data=raw, transcript="原话")
    assert not row["url"] and row["original"]
    assert db.media(row["id"], True)[0] == raw

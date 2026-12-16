from types import SimpleNamespace

from fastapi.testclient import TestClient

from couple.binding import Pairing
from couple.runtime import Runtime
from couple.server import create
from couple.tools import profiles


class MockSDK:
    account = "a"

    def __init__(self, path):
        pass

    async def start(self, force):
        return {"session_id": "s", "qr_url": "example"}

    async def poll(self, key, verify_code):
        if not verify_code:
            return {
                "status": "pending",
                "qr_url": "example",
                "challenge": "verify_code",
            }
        return {"status": "succeeded", "account": self.account}

    async def close(self):
        pass


def test_pairing(tmp_path):
    store = Runtime(tmp_path)
    pair = Pairing(store, MockSDK)
    pair.launch = lambda slot: None
    with TestClient(create(store, pair)) as c:
        assert c.post("/binding/start").status_code == 403
        c.headers.update({"X-Ours": "1"})

        def start():
            r = c.post("/binding/start").json()
            assert c.get(r["qr"]).content.startswith(b"\x89PNG")
            return r["id"]

        def poll(key):
            return c.post("/binding/poll", json={"id": key, "code": "123"})

        key = start()
        c.delete("/binding/pending/" + key)
        assert poll(key).status_code == 410
        key = start()
        assert c.post("/binding/poll", json={"id": key}).json()["verify"]
        assert poll(key).json()["done"]
        assert poll(key).status_code == 410
        assert poll(start()).json()["duplicate"]
        assert len(pair.members()) == 1
        MockSDK.account = "b"
        assert len(poll(start()).json()["members"]) == 2
        assert c.post("/binding/start").status_code == 409
        assert len(Pairing(Runtime(tmp_path)).members()) == 2
        row = store.add(author="成员 1", note="拾贝")
        store.library.add(row, [("event", "拾贝", ["experiences", "activities"])])
        assert len(c.get("/folders").json()) == 2
        query = SimpleNamespace(
            sender_id="b",
            chat_id="b",
            metadata={"message_id": "55"},
            media=[],
            content="看看回忆",
        )

        def ask():
            if any(p["current"] for p in profiles(store, query.sender_id)):
                return store.library.timeline()[0]["memories"][0]["text"]

        assert "拾贝" in ask()
        assert c.delete("/binding/member/2").is_success
        assert ask() is None
        assert len(store.entries()) == 1


def test_family_migration(tmp_path):
    from couple.messages import SharedMessage
    store = Runtime(tmp_path)
    with store.db() as db:
        db.execute("CREATE TABLE members(slot INTEGER PRIMARY KEY CHECK(slot IN (1,2)), account TEXT UNIQUE, folder TEXT UNIQUE)")
        db.executemany("INSERT INTO members VALUES(?,?,?)", [(1,"a","one"),(2,"b","two")])
    pair = Pairing(store, MockSDK)
    pair.launch = lambda slot: None
    with TestClient(create(store,pair),headers={"X-Ours":"1"}) as c:
        assert c.get("/binding/capacity").json()==2
        assert c.post("/binding/capacity",json={"capacity":3}).json()==3
        key=c.post("/binding/start").json()["id"]
        MockSDK.account="c"
        assert c.post("/binding/poll",json={"id":key,"code":"123"}).json()["done"]
        MockSDK.account="a"
        assert c.post("/binding/capacity",json={"capacity":2}).status_code==400
        assert SharedMessage(store,"a").targets=={"self":"a","member_2":"b","member_3":"c"}
        assert Pairing(store).capacity()==3
        assert c.post("/binding/start").status_code==409


def test_welcome_once(tmp_path):
    import asyncio
    from unittest.mock import AsyncMock
    from couple.binding import channel_for
    channel, _ = channel_for(tmp_path, "new")
    channel.welcome = True
    channel.send = AsyncMock(side_effect=RuntimeError("no context"))
    asyncio.run(channel._notify_lifecycle("start"))
    asyncio.run(channel._notify_lifecycle("start"))
    assert channel.send.await_count == 1
    msg = channel.send.await_args.args[0]
    assert msg.chat_id == "new" and "称呼" in msg.content

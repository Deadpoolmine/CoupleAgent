import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from couple import setup
from couple.routes import route


def test_device_config(tmp_path, monkeypatch):
    path = tmp_path / "models.json"
    monkeypatch.setenv("COUPLE_CONFIG", str(path))
    monkeypatch.delenv("COUPLE_MODEL_PORT", raising=False)
    app = FastAPI()
    setup.mount(app, path)
    client = TestClient(app)
    assert client.get("/setup/status").json() == {"configured": False}
    data = dict(model="demo", endpoint="https://example.test/v1", key="fake-secret")
    assert client.post("/setup/model", json=data).status_code == 400
    data["consent"] = True
    for url in ("http://example.test", "https://a:b@example.test", "https://example.test/?key=test"):
        assert client.post("/setup/model", json=dict(data, endpoint=url)).status_code == 400
    assert not path.exists()

    def respond(req):
        assert req.url.path == "/v1/chat/completions"
        assert req.headers["authorization"] == "Bearer fake-secret"
        msg = {"tool_calls": [{"function": {"name": "ping"}}]} if b'"tools"' in req.content else {"content": "红色"}
        return httpx.Response(200, json={"choices": [{"message": msg}]})

    monkeypatch.setattr(setup, "client", lambda cfg: httpx.Client(
        base_url=cfg["endpoint"], headers={"Authorization": "Bearer " + cfg["api_key"]},
        transport=httpx.MockTransport(respond)))
    assert client.post("/setup/model", json=data).is_success
    assert client.get("/setup/status").json() == {"configured": True}
    assert client.get("/setup/model").json() == dict(endpoint=data["endpoint"], model="demo", photos=False)
    assert route("small") == route() == route("memory_routing") == route("default")
    assert route("default", preview=True, allow_remote_preview=True) is None
    assert client.post("/setup/model", json=dict(data, photos=True)).is_success
    assert route("default", preview=True)["model"] == "demo"
    old = path.read_bytes()

    def fail(*args):
        raise httpx.ConnectError("fake-secret")

    monkeypatch.setattr(setup, "client", fail)
    result = client.post("/setup/model", json=data)
    assert result.status_code == 400 and "fake-secret" not in result.text
    assert path.read_bytes() == old

import io

import pytest
from PIL import Image

from couple.runtime import Conflict, Runtime


def photo():
    f = io.BytesIO()
    Image.new("RGB", (42, 90), "green").save(f, "PNG")
    return f.getvalue()


def test_archive(tmp_path):
    a = Runtime(tmp_path)
    args = dict(name="照片.png", data=photo(), note="原话")
    x = a.add(source="wx:a:1", author="甲", **args)
    assert a.add(source="wx:a:1", **args) == x
    y = a.add(source="wx:b:1", author="乙", **args)
    assert x["id"] != y["id"]
    a.edit(x["id"], 1, caption="图注")
    with pytest.raises(Conflict):
        a.edit(x["id"], 1, caption="过期")
    b = Runtime(tmp_path)
    assert b.get(x["id"])["caption"] == "图注"
    assert b.get(x["id"])["note"] == "原话"
    with pytest.raises(KeyError):
        Runtime(tmp_path / "other").get(x["id"])
    b.remove(x["id"], 2)
    assert b.media(y["id"], True)[0] == photo()
    with pytest.raises(KeyError):
        b.media(x["id"], True)


def test_api(tmp_path):
    from fastapi.testclient import TestClient

    from couple.server import create

    db = Runtime(tmp_path)
    c = TestClient(create(db))
    assert c.post("/api").status_code == 403
    c.headers.update({"X-Ours": "1"})
    assert c.post("/api", files={"file": ("x.png", photo())}).status_code in (404, 405)
    assert db.entries() == []
    r = db.add(name="x.png", data=photo(), note="海边" * 500)
    assert c.get(r["original"]).content == photo()
    assert c.patch("/api/" + r["id"], json={"version": 1, "caption": "海", "note":"散步"}).json()["note"]=="散步"
    assert c.delete("/api/" + r["id"] + "?version=1").status_code == 409
    assert c.post("/album", json={"ids": [r["id"]]}).content.startswith(b"%PDF")
    assert c.delete("/api/" + r["id"] + "?version=2").is_success
    assert c.post("/album", json={"ids": [r["id"]]}).status_code == 404


def test_photos_only(tmp_path):
    from couple.album import book

    db = Runtime(tmp_path)
    a = db.add(name="pic.png", data=photo(), note="不应出现" * 1000, caption="图注")
    pdf = book(db, "", [a["id"]], {}, photosOnly=True)
    assert pdf.count(b"/MediaBox") == 2  # Cover and collage
    with pytest.raises(ValueError):
        book(db, "", [db.add(note="文字")["id"]], {}, photosOnly=True)

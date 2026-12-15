"""Check the app, authentication and optional PDF export using synthetic inputs."""
import io
import ssl
import sys
import tempfile
from pathlib import Path

import httpx


def check():
    with httpx.Client(base_url="https://127.0.0.1:8766", trust_env=False,
                      verify=ssl.create_default_context(cafile="/keys/tls.crt")) as client:
        if client.get("/").status_code != 401:
            raise RuntimeError("Expected an authentication challenge")
        client.auth = ("shiguang", Path("/keys/admin").read_text().strip())
        client.get("/").raise_for_status()
        client.get("/binding").raise_for_status()


def pdf_check():
    from PIL import Image
    from couple.canvas import export
    from couple.runtime import Runtime

    with tempfile.TemporaryDirectory() as tmp:
        store = Runtime(tmp)
        image = io.BytesIO()
        Image.new("RGB", (64,64), "orange").save(image, "PNG")
        row = store.add(name="test.png", data=image.getvalue())
        pdf = export(store, dict(title="拾光", template="paws",
            versions={row["id"]:row["version"]},pages=[dict(id=row["id"],text="测试")]))
        if not pdf.startswith(b"%PDF") or pdf.count(b"/MediaBox") != 2:
            raise RuntimeError("Unexpected PDF")


if __name__ == "__main__":
    check()
    if "--pdf" in sys.argv:
        pdf_check()
    print("OK")

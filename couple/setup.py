"""Device-only endpoints mounted behind the Pi administrator gate."""
import base64
import io
import json
import os
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from PIL import Image

from .routes import client, completion


def probe(cfg, photos):
    with client(cfg) as conn:
        conn.timeout = 25
        tool = {"name": "ping", "parameters": {"type": "object", "properties": {}}}
        response = conn.post("chat/completions", json={
            "model": cfg["model"],
            "messages": [{"role": "user", "content": "Call ping once."}],
            "tools": [{"type": "function", "function": tool}],
            "temperature": 0.1,
        }).raise_for_status().json()
        calls = response["choices"][0]["message"].get("tool_calls") or []
        if not calls or calls[0]["function"]["name"] != "ping":
            raise HTTPException(400, "模型未调用测试工具，请选择支持工具调用的模型。")
        if photos:
            buf = io.BytesIO()
            Image.new("RGB", (128, 128), "red").save(buf, format="PNG")
            url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
            answer = completion(conn, cfg["model"], [
                {"role": "system", "content": "只回答颜色。"},
                {"role": "user", "content": [
                    {"type": "text", "text": "这张图是什么颜色？"},
                    {"type": "image_url", "image_url": {"url": url}},
                ]},
            ])
            if "红" not in answer and "red" not in answer.lower():
                raise HTTPException(400, "测试图片识别失败，可关闭照片识别后重试。")


def save(path, config):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(json.dumps(config).encode())
            f.flush()
            os.fsync(f.fileno())
            f.close()
            os.replace(temp, path)
        finally:
            f.close()
            temp.unlink(missing_ok=True)


def mount(app, path):
    def read():
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            return {}

    @app.get("/setup/status")
    def status():
        return {"configured": bool(read().get("models", {}).get("routes", {}).get("default"))}

    @app.get("/setup/model")
    def settings():
        data = read()
        if data and data.get("device_setup") != 1:
            raise HTTPException(400, "设备已使用自定义配置，请在设备上管理。")
        cfg = data.get("models", {}).get("routes", {}).get("default", {})
        return {"endpoint": cfg.get("endpoint", ""), "model": cfg.get("model", ""),
                "photos": data.get("photos", False)}

    @app.post("/setup/model")
    def configure(body: dict):
        settings()
        if body.get("consent") is not True:
            raise HTTPException(400, "请确认共享空间的数据处理范围。")
        endpoint, model, key = [
            v.strip() if isinstance(v, str) else ""
            for v in (body.get("endpoint"), body.get("model"), body.get("key"))
        ]
        try:
            url = urlsplit(endpoint)
            valid = (url.scheme == "https" and url.hostname and url.username is None
                     and not url.query and not url.fragment and url.port != 0
                     and chr(92) not in endpoint and not any(c.isspace() for c in endpoint))
        except ValueError:
            valid = False
        if not valid or not model or not key or not key.isascii() or not key.isprintable():
            raise HTTPException(400, "请检查 HTTPS 服务地址、模型名称和 API Key。")
        cfg = dict(endpoint=endpoint.rstrip("/"), model=model, api_key=key,
                   provider="openai-compatible")
        photos = body.get("photos") is True
        try:
            probe(cfg, photos)
        except (httpx.HTTPError, ValueError, LookupError, TypeError, AttributeError):
            raise HTTPException(400, "连接测试失败，请检查服务地址、密钥和模型能力。") from None
        routes = dict.fromkeys(("default", "small", "memory_routing", "memory_extraction"), cfg)
        save(path, {"device_setup": 1, "photos": photos, "models": {"routes": routes}})
        return {"configured": True}

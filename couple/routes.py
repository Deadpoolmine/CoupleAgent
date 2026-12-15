"""Read model routes without copying credentials into the app."""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import httpx


def route(name="memory_extraction", *, allow_remote_preview=False, preview=False):
    port = os.getenv("COUPLE_MODEL_PORT")
    if port and os.getenv("COUPLE_MODEL"):
        return dict(
            model=os.environ["COUPLE_MODEL"],
            endpoint=f"http://127.0.0.1:{int(port)}/v1",
            provider="openai-compatible",
        )
    path = Path(
        os.getenv("COUPLE_CONFIG", str(Path.home() / ".worldagent/config.json"))
    )
    if not path.exists():
        return None
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    cfg = config["models"]["routes"].get(name)
    if not cfg or not cfg.get("endpoint"):
        return None
    if config.get("device_setup") == 1:
        if preview and not config.get("photos"):
            return None
        return cfg
    if (
        urlsplit(cfg["endpoint"]).hostname not in {"localhost", "127.0.0.1", "::1"}
        and not (name == "default" and allow_remote_preview)
        and os.getenv("COUPLE_ALLOW_REMOTE") != "1"
    ):
        return None
    return cfg


def client(cfg):
    return httpx.Client(
        base_url=cfg["endpoint"].rstrip("/") + "/",
        trust_env=False,
        timeout=90,
        headers={"Authorization": "Bearer " + (cfg.get("api_key") or "local")},
    )


def completion(conn, model, messages, provider="openai-compatible"):
    if provider == "openai-responses":
        content = messages[1]["content"]
        if isinstance(content, list):
            content = [
                {"type": "input_text", "text": x["text"]}
                if x["type"] == "text"
                else {"type": "input_image", "image_url": x["image_url"]["url"]}
                for x in content
            ]
        reply = (
            conn.post(
                "responses",
                json={
                    "model": model,
                    "instructions": messages[0]["content"],
                    "input": [{"role": "user", "content": content}],
                    "store": False,
                },
            )
            .raise_for_status()
            .json()
        )
        return "".join(
            p["text"]
            for out in reply["output"]
            for p in out.get("content", [])
            if p["type"] == "output_text"
        ).strip()
    payload = dict(model=model, messages=messages, temperature=0.15, max_tokens=1600)
    if "qwen" in model.lower():
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    return (
        conn.post("chat/completions", json=payload)
        .raise_for_status()
        .json()["choices"][0]["message"]["content"]
        .strip()
    )

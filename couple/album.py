"""Compatibility adapter for clients that submit a list of photo IDs."""
from .canvas import export


def book(store, title, ids, versions, photosOnly=False, captions=None):
    if not 1 <= len(ids) <= 60:
        raise ValueError("请选择 1 到 60 张照片")
    records = [store.get(i) for i in ids]
    if any(r["kind"] != "image" for r in records):
        raise ValueError("相册仅支持照片")
    pages = []
    for i, r in enumerate(records):
        text = captions[i] if captions else r["caption"] or r["note"] or ""
        pages.append({"id": r["id"], "text": "" if photosOnly else text})
    return export(store, {
        "title": title.strip() or "我们的日子",
        "template": "free",
        "versions": {r["id"]: versions.get(r["id"], r["version"]) for r in records},
        "pages": pages,
    })

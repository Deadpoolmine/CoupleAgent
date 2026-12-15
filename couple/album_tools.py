"""Request-local tools for the same album canvas as the web editor."""
import json
import random

from nanobot.agent.tools.base import ToolResult

from . import canvas
from .tools import JournalTool
from .runtime import Conflict

THEMES = dict(zip(canvas.THEMES, ["猫爪日记","猫咪花园","猫与星月","拾光拼贴","夜映胶片","林间手记","海岸画报","玫瑰信笺"]))
LAYOUTS = {"quad":"四格","hero":"上宽","portrait":"左幅","bottom":"下宽","right":"右幅"}
ACTIONS = {
    "title": {"text"}, "theme": {"theme"}, "layout": {"page","layout"},
    "shuffle": {"page"}, "reset": {"page"}, "caption": {"slot","text"},
    "add": {"media"}, "replace": {"slot","media"}, "remove": {"slot"},
    "swap": {"slot","other"}, "crop": {"slot","x","y","width","height"},
    "uncrop": {"slot"}, "pose": {"slot"}, "cover": {"slot"},
}
INTEGER = {"type":"integer","minimum":1}
FIELDS = {
    "action":{"type":"string","enum":list(ACTIONS)},
    "slot":dict(INTEGER,description="全册照片序号，从1开始"),
    "other":dict(INTEGER,description="交换目标的全册序号"),
    "page":dict(INTEGER,description="内页，从1开始"),
    "media":{"type":"string","description":"list_media 的照片素材编号"},
    "text":{"type":"string"}, "theme":{"type":"string","enum":list(THEMES)},
    "layout":{"type":"string","enum":list(LAYOUTS)},
    **{k:{"type":"number"} for k in ("x","y","width","height","angle","size")},
}


def apply_change(draft, change, message):
    pages = draft["pages"]
    op = change.get("action")
    if op not in ACTIONS:
        raise ValueError("不支持的操作")
    keys = set(change) - {"action"}
    required = ACTIONS[op]
    if op == "pose":
        if not required < keys or keys - required - {"x","y","size","angle"}:
            raise ValueError("请指定位置、大小或角度")
    elif keys != required:
        raise ValueError(f"{op} 需要 {sorted(required)}")
    for k in keys:
        if FIELDS[k]["type"] == "number" and type(change[k]) not in (int,float):
            raise ValueError("坐标或角度无效")

    def position(key, limit):
        n=change[key]
        if type(n) is not int or not 1<=n<=limit:
            raise ValueError("照片或页码超出范围")
        return n-1

    def put(i, content):
        # Position and layout belong to a slot. Caption and crop travel with a photo.
        pages[i]={**{k:v for k,v in pages[i].items() if k in ("layout","pose")},
                  **{k:v for k,v in content.items() if k in ("id","text","crop","unit")}}

    if "slot" in keys:
        i=position("slot",len(pages))
        photo=pages[i]
    if "page" in keys:
        groups=canvas.sheet_groups(pages)
        group=groups[position("page",len(groups))]
    if op=="title":
        draft["title"]=change["text"].strip()
    elif op=="theme":
        if change["theme"] not in THEMES:
            raise ValueError("未知主题")
        draft["template"]=change["theme"]
    elif op in ("layout","reset","shuffle"):
        for p in group:
            p.pop("pose",None)
            if op=="layout":
                if change["layout"] not in LAYOUTS:
                    raise ValueError("未知构图")
                p["layout"]=change["layout"]
            if op=="shuffle":
                p["pose"]=dict(size=random.uniform(.8,.92),angle=random.uniform(-7,7),
                               dx=random.uniform(-.04,.04),dy=random.uniform(-.04,.04))
    elif op=="caption":
        photo["text"]=change["text"].strip()
    elif op in ("swap","cover"):
        j=0 if op=="cover" else position("other",len(pages))
        put(i,pages[j])
        put(j,photo)
    elif op=="remove":
        if len(pages)==1:
            raise ValueError("至少保留一张照片")
        for j in range(i,len(pages)-1):
            put(j,pages[j+1])
        pages.pop()
    elif op in ("add","replace"):
        r=message.refs.get(change["media"])
        if not message.listed or not r or r["kind"]!="image":
            raise ValueError("请先用 list_media 核对照片编号")
        if any(p["id"]==r["id"] for p in pages):
            raise ValueError("相册中已有这张照片，请用 swap 调序")
        draft["versions"][r["id"]]=r["version"]
        new=dict(id=r["id"],text=r["caption"][:80])
        if any("unit" in p for p in pages):
            new["unit"]=r["date"]
        if op=="add":
            pages.append(new)
        else:
            put(i,new)
    elif op=="uncrop":
        photo.pop("crop",None)
    elif op=="crop":
        area={k:change[k] for k in ("x","y","width","height")}
        if not all(0<=area[k]<area[k]+area[w]<=100 for k,w in (("x","width"),("y","height"))):
            raise ValueError("裁切框超出图片")
        photo["crop"]=area
    elif op=="pose":
        pose=photo.setdefault("pose",{})
        for k,low,high in (("x",0,1000),("y",118,1090),("angle",-24,24),("size",.4,1.32)):
            if k in change:
                if not low<=change[k]<=high:
                    raise ValueError(f"{k} 应在 {low} 至 {high} 之间")
                pose[k]=change[k]


def register_album_tools(tools,store,message):
    snapshot=canvas._snapshot(store)
    applied=set()

    def read(page=1):
        nonlocal snapshot
        snapshot=canvas._snapshot(store)
        if not snapshot:
            return ToolResult.error("尚未制作相册")
        book=json.loads(snapshot)
        try:
            canvas.check(store,book)
        except Conflict:
            return ToolResult.error("素材已更新，旧相册已失效")
        pages=book["pages"]
        groups=canvas.sheet_groups(pages)
        if type(page) is not int or not 1<=page<=len(groups):
            return ToolResult.error("页码超出范围")
        start=sum(map(len,groups[:page-1]))
        refs={r["id"]:n for n,r in message.refs.items()}
        return json.dumps(dict(title=book["title"],theme=book.get("template","free"),
            total=len(pages),sheets=len(groups),page=page,layout=pages[start].get("layout","quad"),
            photos=[dict(slot=i+1,media=refs[p["id"]],date=message.refs[refs[p["id"]]]["date"],
                         **{k:v for k,v in p.items() if k!="id"})
                    for i,p in enumerate(groups[page-1],start)]),ensure_ascii=False)

    def edit(changes):
        nonlocal snapshot
        if not snapshot:
            return ToolResult.error("没有相册，请先制作")
        key=json.dumps(changes,sort_keys=True)
        if key in applied:
            return "本轮已应用这组修改"
        try:
            if not 1<=len(changes)<=60:
                raise ValueError("一次可修改1至60项")
            draft=json.loads(snapshot)
            canvas.check(store,draft)
            for change in changes:
                apply_change(draft,change,message)
            canvas.save(store,draft,expected=snapshot)
            snapshot=json.dumps(draft,ensure_ascii=False)
            applied.add(key)
            return f"已保存{len(changes)}项，现有{len(draft['pages'])}张照片。"
        except Conflict:
            return ToolResult.error("草稿或素材已更新，本次未保存，请重新读取")
        except (ValueError,KeyError,TypeError,AttributeError) as exc:
            return ToolResult.error("整组未保存："+str(exc))

    async def preview(page=0):
        return await message.preview(page)

    def register(name,description,action,props,required):
        tool=JournalTool(name,description,{},action)
        tool.parameters.update(properties=props,required=required)
        tools.register(tool)

    register("read_album","读取当前相册标题、主题、指定内页、照片序号及排版。每页1至4张，首组兼作封面。",read,{"page":INTEGER},[])
    register("preview_album","仅用户要求看相册预览时，发送一页给本人。0为封面，内页从1开始。",preview,
             {"page":{"type":"integer","minimum":0}},[])
    register("edit_album","按顺序修改已有相册并保存，不改原始回忆。title(text), theme(theme), layout(page,layout), shuffle(page)随机排版, reset(page)重置摆放, caption(slot,text), add(media), replace(slot,media), swap(slot,other), cover(slot)调到首张, remove(slot), crop(slot,x,y,width,height)百分比, uncrop(slot), pose(slot,x或y或size或angle)中心坐标x0-1000 y118-1090，大小0.4-1.32，角度±24。主题"+str(THEMES)+"，构图"+str(LAYOUTS),edit,
             {"changes":{"type":"array","minItems":1,"maxItems":60,"items":{"type":"object","properties":FIELDS,"required":["action"],"additionalProperties":False}}},["changes"])

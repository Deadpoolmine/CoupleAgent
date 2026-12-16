"""Extract attachment blocks, group dated sources and commit selected events."""
import datetime as dt
import hashlib
import io
import posixpath
import re
import zipfile
from pathlib import Path
from defusedxml import ElementTree as XML
import csv
import asyncio

from .runtime import LIMIT

# First day of the lunar year, MMDD. Reject unknown years instead of guessing.
SPRING = dict(enumerate(("0125","0212","0201","0122","0210","0129","0217","0206","0126","0213","0203"),2020))
DAYS = ["除夕","初一","初二","初三","初四","初五","初六","初七","初八","初九","初十"]


def word_blocks(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(i.file_size for i in z.infolist()) > 3*LIMIT:
            raise ValueError("文件太大")
        root = XML.fromstring(z.read("word/document.xml"))
        links = {}
        if "word/_rels/document.xml.rels" in z.namelist():
            for r in XML.fromstring(z.read("word/_rels/document.xml.rels")):
                if r.get("TargetMode")!="External":
                    links[r.get("Id")] = posixpath.normpath(posixpath.join("/word",r.get("Target")))
        size = 0
        for p in root.findall(".//{*}p"):
            text = "".join(t.text or "" for t in p.findall(".//{*}t")).strip()
            photos = []
            for node in p.findall(".//{*}blip"):
                target = links.get(next((v for k,v in node.attrib.items() if k.endswith("}embed")),None),"")
                if not target.startswith("/word/media/"):
                    raise ValueError("图片无法归档")
                size += z.getinfo(target[1:]).file_size
                if size>3*LIMIT:
                    raise ValueError("图片太多")
                photos.append((posixpath.basename(target),z.read(target[1:])))
            yield text, photos


def text_blocks(raw):
    for line in raw.decode("utf-8-sig").splitlines():
        yield line.strip(), []


def csv_blocks(raw):
    for row in csv.reader(io.StringIO(raw.decode("utf-8-sig"))):
        if row and row[0].strip().lower() not in ("日期","date"):
            yield " ".join(row).strip(), []


READERS = {".docx":word_blocks, ".txt":text_blocks, ".md":text_blocks, ".csv":csv_blocks}


def extract(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT+1)
    if len(raw)>LIMIT:
        raise ValueError("文件太大")
    blocks = []
    for text,photos in READERS[Path(path).suffix.lower()](raw):
        if text or photos:
            blocks.append((text,photos))
        if len(blocks)>10000:
            raise ValueError("段落太多")
    if not blocks:
        raise ValueError("没有可读段落")
    return blocks


def by_date(blocks):
    groups, intro = [], []
    year = spring = current = None
    for text, photos in blocks:
        text = text.lstrip("# ").strip()
        day = None
        if m := re.fullmatch(r"(\d{4})年\s*(春节)?",text):
            year = int(m[1])
            spring = current = None
            if m[2]:
                spring = dt.datetime.strptime(str(year)+SPRING[year],"%Y%m%d").date()
                day = spring
            else:
                text = ""
        elif m := re.match(r"(?:(\d{4})年)?(\d{1,2})月(\d{1,2})(?:日|号)?(.*)",text):
            year = int(m[1] or year or 0)
            day = dt.date(year,int(m[2]),int(m[3]))
            spring = None
            text = m[4].strip()
        elif m := re.match(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(.*)",text):
            year = int(m[1])
            day = dt.date(year,int(m[2]),int(m[3]))
            spring = None
            text = m[4].strip()
        elif spring and text[:2] in DAYS:
            day = spring + dt.timedelta(days=DAYS.index(text[:2])-1)
        elif re.fullmatch(r"春节(流水账|记录|日记)",text):
            current = None
        if day:
            current = (day.isoformat(),intro,[])
            intro = []
            groups.append(current)
        if text:
            (current[1] if current else intro).append(text)
        if photos:
            if current is None:
                raise ValueError("图片缺少日期")
            current[2].extend(photos)
    if intro or not groups or any(not lines and not pics for _,lines,pics in groups):
        raise ValueError("缺少日期")
    return groups


def commit(store, path, groups):
    inserted = images = 0
    with store.db() as db:
        db.execute("BEGIN IMMEDIATE")
        for day, lines, photos in groups:
            note = "\n".join(lines)
            event = hashlib.sha256((day+note).encode()).hexdigest()[:32]
            rows = ([("",b"",note)] if note else []) + [(n,b,"") for n,b in photos]
            for name, data, text in rows:
                key = day+":"+hashlib.sha256(data or text.encode()).hexdigest()
                source = "import:"+key
                legacy = "docx:"+key
                if db.execute("SELECT 1 FROM entries WHERE source IN (?,?) UNION ALL SELECT 1 FROM withdrawn WHERE source IN (?,?)",(source,legacy,source,legacy)).fetchone():
                    continue
                store.add(date=day,author=Path(path).stem[:64],event=event,source=source,
                          note=text,data=data,name=name,transaction=db)
                inserted += 1
                images += bool(data)
    return f"已导入 {inserted} 条原始记录，其中照片 {images} 张。正在按原日期整理回忆。" if inserted else "这份日记已处理过，没有重复添加。"


def register_imports(tools, store, root, media, tool):
    files = {}
    for i, original in enumerate(media or [],1):
        path = Path(original)
        copy = root / f"input{i}{path.suffix}"
        if path.suffix.lower() in READERS and copy.is_file():
            files[str(i)] = (path.name, copy)
    if not files:
        return ""
    opened, plans = {}, {}

    async def read(file, start="1", offset="0"):
        try:
            if file not in opened:
                opened[file] = await asyncio.to_thread(extract,files[file][1])
            blocks = opened[file]
            first = int(start)
            if not 1<=first<=len(blocks):
                return "段落编号超出范围"
            skip = int(offset)
            if skip < 0 or skip > len(blocks[first-1][0]):
                return "段内偏移超出范围"
            preview = [f"共{len(blocks)}段，{sum(len(p) for _,p in blocks)}张图"]
            for n,(text,pics) in enumerate(blocks[first-1:first+14],first):
                left = 1700 - sum(map(len,preview))
                if left < 60:
                    preview.append(f"下一页 start={n}")
                    break
                preview.append(f"{n} [{len(pics)}图] {text[skip:skip+left]}")
                if len(text)>skip+left:
                    preview.append(f"下一页 start={n}, offset={skip+left}")
                    break
                skip = 0
            return "\n".join(preview)
        except Exception:
            return "附件解析失败，请检查编号、编码和文件是否加密。"

    def plan(file, sections=""):
        plans.pop(file,None)
        if file not in opened:
            return "先读取附件。"
        blocks = opened[file]
        try:
            if not sections:
                groups = by_date(blocks)
            else:
                groups = []
                last = 0
                for spec in sections.split(","):
                    date, span = spec.strip().split(":")
                    first,end = map(int,span.split("-"))
                    if not last < first <= end <= len(blocks):
                        raise ValueError()
                    rows = blocks[first-1:end]
                    groups.append((dt.date.fromisoformat(date).isoformat(),
                                   [t for t,_ in rows if t], [p for _,pics in rows for p in pics]))
                    last = end
            days = [d for d,_,_ in groups]
            plans[file] = groups
            return f"待导入{len(groups)}段经历，{sum(len(p) for _,_,p in groups)}张图，{min(days)}至{max(days)}。"
        except (ValueError,KeyError):
            return "日期或分段不明确。按用户提供的日期指定段落范围，无法确定时询问用户。"

    async def save(file):
        if file not in plans:
            return "请先生成导入预览。"
        try:
            result = await asyncio.to_thread(commit,store,files[file][0],plans[file])
        except Exception:
            return "写入失败，本次文件已回滚。"
        store.library.request_update()
        return result

    for name, description, action, optional in [
        ("read_attachment","解析附件，分页返回带编号的原文和图片数量。",read,("start","起始段号，默认1")),
        ("plan_import","按原日期生成图文导入预览，不写入。默认自动识别全部，也可指定段落。",plan,
         ("sections","可选，按段号升序，例如 2025-01-01:1-3,2025-01-02:4-6，仅导入所选范围")),
        ("save_import","只在用户要求导入时保存已预览的附件，去重并保留原图。",save,None),
    ]:
        entry = tool(name,description,{"file":"本轮附件编号"},action)
        if optional:
            entry.parameters["properties"][optional[0]] = {"type":"string","description":optional[1]}
        if name=="read_attachment":
            entry.parameters["properties"]["offset"] = {"type":"string","description":"长段落续读的字符偏移"}
        tools.register(entry)
    return "附件编号 "+", ".join(f"{key}={p.name}" for key,(_,p) in files.items())

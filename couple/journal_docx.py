"""Dated Word journals received as WeChat attachments."""
import datetime as dt
import hashlib
import io
import posixpath
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as XML

from .runtime import LIMIT

# First day of the lunar year, MMDD. Reject unknown years instead of guessing.
SPRING = dict(enumerate(("0125","0212","0201","0122","0210","0129","0217","0206","0126","0213","0203"),2020))
DAYS = ["除夕","初一","初二","初三","初四","初五","初六","初七","初八","初九","初十"]


def journal(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT+1)
    if len(raw)>LIMIT:
        raise ValueError("文件太大")
    groups = []
    year = spring = current = None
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
        intro = []
        for p in root.findall(".//{*}p"):
            text = "".join(t.text or "" for t in p.findall(".//{*}t")).strip()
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
            for node in p.findall(".//{*}blip"):
                target = links.get(next((v for k,v in node.attrib.items() if k.endswith("}embed")),None),"")
                if current is None or not target.startswith("/word/media/"):
                    raise ValueError("图片无法归档")
                size += z.getinfo(target[1:]).file_size
                if size>3*LIMIT:
                    raise ValueError("图片太多")
                current[2].append((posixpath.basename(target),z.read(target[1:])))
    if intro or not groups or not any(t or pics for _,t,pics in groups):
        raise ValueError("缺少日期")
    return groups


def import_journal(store, path):
    groups = journal(path)
    inserted = images = 0
    with store.db() as db:
        db.execute("BEGIN IMMEDIATE")
        for day, lines, photos in groups:
            note = "\n".join(lines)
            event = hashlib.sha256((day+note).encode()).hexdigest()[:32]
            rows = ([("",b"",note)] if note else []) + [(n,b,"") for n,b in photos]
            for name, data, text in rows:
                source = "docx:"+day+":"+hashlib.sha256(data or text.encode()).hexdigest()
                if db.execute("SELECT 1 FROM entries WHERE source=? UNION ALL SELECT 1 FROM withdrawn WHERE source=?",(source,source)).fetchone():
                    continue
                store.add(date=day,author=Path(path).stem[:64],event=event,source=source,
                          note=text,data=data,name=name,transaction=db)
                inserted += 1
                images += bool(data)
    return f"已导入 {inserted} 条原始记录，其中照片 {images} 张。正在按原日期整理回忆。" if inserted else "这份日记已处理过，没有重复添加。"

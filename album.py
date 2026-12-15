"""Portable PDF pages rendered with a local CJK font."""
import io,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
from ports import ROOT,store

def book(title,choices):
    if not 1<=len(choices)<=60:raise ValueError("每本相册请选择 1 到 60 条回忆")
    font=os.environ.get("COUPLE_FONT","C:/Windows/Fonts/msyh.ttc")
    ink='#233d35'; accent='#be5d40'
    pages=[]
    db=store()
    def page():
        im=Image.new('RGB',(1200,1500),'#fbf6e9')
        pages.append(im)
        return im,ImageDraw.Draw(im)
    def label(x,y,text,size,color=ink,lines=1):
        face=ImageFont.truetype(font,size)
        rows=['']
        for ch in text[:800]:
            if ch=='\n' or d.textlength(rows[-1]+ch,font=face)>1190-2*x:
                if len(rows)>=lines:
                    rows[-1]=rows[-1][:-1]+'…'
                    break
                rows.append('')
            if ch!='\n':rows[-1]+=ch
        d.multiline_text((x,y),'\n'.join(rows),font=face,fill=color,spacing=12)
    records=[(db.get(c['id']),int(c.get('frame',0))) for c in choices]
    for i,(r,index) in enumerate([(records[0])]+records):
        p,d=page()
        label(82,66,'O U R S    /    拾 光' if not i else r['date'].replace('-','   /   '),29,accent)
        d.line((82,135,1118,135),fill='#b9b7a6',width=2)
        if r['frames']:
            frame=r['frames'][index]
            with Image.open(ROOT/r['id']/frame['file']) as im:
                box=(1036,820 if not i else 840)
                pic=ImageOps.fit(im,box) if not i else ImageOps.contain(im,box)
                p.paste(pic,(600-pic.width//2,600-pic.height//2))
        else:
            d.ellipse((450,370,750,670),fill='#e89463')
            d.polygon([(82,780),(470,570),(1118,850),(82,850)],fill='#496b5c')
            if i:label(120,260,r['note'],42,ink,8)
        if not i:
            label(82,1070,title or '我们的日子',81,ink,2)
            dates=sorted(a['date'] for a,b in records)
            label(82,1390,dates[0]+'   —   '+dates[-1]+'      /      '+str(len(records))+' 段回忆',30)
        else:
            label(82,1050,r['title'],49)
            if r['frames'] and r['note']!=r['title']:label(82,1140,r['note'],32,ink,4)
            foot=r['author'] or '我们'
            if r['kind']=='video':foot+=f"    /    视频定格  {frame['at']:.1f} s"
            label(82,1390,foot,27,accent)
            label(1040,1390,f'{i:02}',26)
    buf=io.BytesIO()
    pages[0].save(buf,'PDF',save_all=True,append_images=pages[1:],quality=92,resolution=150)
    return buf.getvalue()


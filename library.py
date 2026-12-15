import json, os, subprocess, shutil, uuid, mimetypes
from datetime import date
from pathlib import Path
from PIL import Image, ImageOps
from ports import ROOT, adapter,store
from local import Palette

def run(*args):
    return subprocess.run(args,check=True,capture_output=True,timeout=150,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).stdout

def probe(path):
    return json.loads(run('ffprobe','-v','error','-protocol_whitelist','file','-show_entries','format=duration:stream=codec_type,codec_name','-of','json',str(path)))

def ingest(stream=None,name='',note='',author='',day='',title=''):
    note=note.strip()
    if not note and stream is None: raise ValueError('请选择文件或写下一句话')
    when=date.fromisoformat(day).isoformat() if day else date.today().isoformat()
    key=uuid.uuid4().hex
    folder=ROOT/key
    folder.mkdir(parents=True)
    r=dict(id=key,author=author.strip()[:50],note=note[:3000],date=when,title=title.strip()[:80] or note.split('\n')[0][:32] or Path(name).stem[:60] or '未命名',name=Path(name).name,kind='text',frames=[],duration=0)
    try:
        if stream is not None:
            ext=Path(name).suffix.lower()
            if ext not in '.jpeg .jpg .png .webp .mp4 .mov .m4v .webm'.split():raise ValueError('请使用 JPG、PNG、WebP、MP4、MOV 或 WebM')
            src=folder/('original'+ext)
            with src.open('wb') as out:shutil.copyfileobj(stream,out)
            r['file']=src.name
            times=[0]
            if ext in ['.jpeg','.jpg','.png','.webp']:
                r['kind']='image'
                with Image.open(src) as im:
                    if im.format not in ['JPEG','PNG','WEBP']:raise ValueError('无法读取图片')
                    im=ImageOps.exif_transpose(im)
                    im.thumbnail((2000,2000))
                    im.convert('RGB').save(folder/'0.jpg',quality=91)
            else:
                r['kind']='video'
                info=probe(src)
                if not any(s['codec_type']=='video' for s in info['streams']):raise ValueError('没有视频轨道')
                duration=r['duration']=float(info['format']['duration'])
                if duration<=0:raise ValueError('无效的视频时长')
                times=[round(duration*i/6,3) for i in range(6)] if duration>1 else [0]
                if ext!='.mp4' or any(s['codec_name'] not in ('h264','aac') for s in info['streams']):
                    run('ffmpeg','-nostdin','-v','error','-protocol_whitelist','file','-i',str(src),'-vf','scale=trunc(iw/2)*2:trunc(ih/2)*2','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac',str(folder/'play.mp4'))
                    r['play']='play.mp4'
            for i,t in enumerate(times):
                frame=folder/f'{i}.jpg'
                if r['kind']=='video':
                    run('ffmpeg','-nostdin','-v','error','-protocol_whitelist','file','-ss',str(t),'-i',str(src),'-frames:v','1','-vf','scale=min(1440\\,iw):-2','-q:v','3',str(frame))
                    if not frame.exists():continue
                r['frames'].append(dict(file=frame.name,at=t,caption=Palette().describe(frame)))
            if not r['frames']:raise ValueError('未能读取画面')
        store().save(r)
        return r
    except Exception:
        shutil.rmtree(folder,ignore_errors=True)
        raise

def describe(key):
    db=store()
    r=db.get(key)
    vision=adapter('VISION','local:OllamaVision')
    for f in r['frames']:
        path=ROOT/key/f['file']
        f['caption']=Palette().describe(path)+' '+vision.describe(path)
    db.save(r)
    return r


from fastapi import FastAPI, Request, Form, UploadFile,HTTPException
from fastapi.responses import FileResponse,Response,JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from ports import BASE,ROOT,store
from library import ingest,describe
from album import book
import shutil,re,subprocess
app=FastAPI(docs_url=None,redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1','localhost','testserver'])

@app.middleware('http')
async def local(request:Request,call_next):
    if request.method!='GET' and request.headers.get('x-ours')!='1':
        return Response(status_code=403)
    res=await call_next(request)
    res.headers['Cache-Control']='no-store'
    res.headers['X-Content-Type-Options']='nosniff'
    res.headers['Content-Security-Policy']="default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' blob:; frame-ancestors 'none'"
    return res

@app.exception_handler(KeyError)
async def missing(req,err):return JSONResponse({'detail':'找不到回忆'},404)
@app.exception_handler(ValueError)
async def invalid(req,err):return JSONResponse({'detail':str(err)},400)

@app.get('/')
def home():return FileResponse(BASE/'index.html')
@app.get('/api')
def listing(q:str=''):return store().search(q)
@app.post('/api')
def add(file:UploadFile|None=None,note:str=Form(''),author:str=Form(''),day:str=Form(''),title:str=Form('')):
    try:return ingest(file.file if file else None,file.filename if file else '',note,author,day,title)
    except (OSError,subprocess.SubprocessError,KeyError) as err:
        raise HTTPException(422,'媒体读取失败，请检查格式、视频长度或 FFmpeg') from err

@app.get('/asset/{key}/{name}')
def read(key:str,name:str,download:bool=False):
    r=store().get(key)
    if name not in [r.get('file'),r.get('play'),*[f['file'] for f in r['frames']]]:raise HTTPException(404)
    return FileResponse(ROOT/key/name,filename=r['name'] if download and name==r.get('file') else None)
@app.post('/describe/{key}')
def enrich(key:str):
    try:return describe(key)
    except Exception as err:raise HTTPException(503,'本机视觉模型不可用。原文件和已有索引已保留。') from err

@app.delete('/api/{key}')
def remove(key:str):
    if not re.fullmatch('[0-9a-f]{32}',key):raise HTTPException(404)
    db=store()
    db.get(key)
    db.remove(key)
    if (ROOT/key).exists():shutil.rmtree(ROOT/key)
    return True

@app.post('/album')
def export(payload:dict):
    try:return Response(book(payload.get('title',''),payload['items']),media_type='application/pdf')
    except IndexError:raise HTTPException(400,'画面不存在')

if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8765)


import base64
import hmac
import os
from pathlib import Path
import uvicorn
from fastapi import Response
from couple.server import create,Runtime

app=create(Runtime(os.environ["COUPLE_HOME"]))
auth=b"Basic "+base64.b64encode(b"shiguang:"+Path("/keys/admin").read_bytes().strip())

@app.middleware("http")
async def device(request,call_next):
    if not hmac.compare_digest(request.headers.get("authorization","").encode(),auth):
        return Response(status_code=401,headers={"WWW-Authenticate":'Basic realm="Shiguang"'})
    if request.method!="GET" and request.headers.get("origin")!="https://"+request.headers["host"]:
        return Response(status_code=403)
    request.scope["headers"]=[(k,b"localhost" if k==b"host" else v) for k,v in request.scope["headers"]]
    return await call_next(request)

uvicorn.run(app,host="0.0.0.0",port=8766,ssl_keyfile="/keys/tls.key",ssl_certfile="/keys/tls.crt",access_log=False)

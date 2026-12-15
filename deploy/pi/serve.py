import base64
import hmac
import ipaddress
import os
from pathlib import Path
import uvicorn
from fastapi import Response
from couple.revisit import local_base
from couple.server import create,Runtime

store=Runtime(os.environ["COUPLE_HOME"])
auth=b"Basic "+base64.b64encode(b"shiguang:"+Path("/keys/admin").read_bytes().strip())

network = os.getenv("PI_READ_NETWORK")
lan = ipaddress.ip_network(network) if network else None
hosts = set(os.getenv("PI_READ_HOSTS","").lower().split(","))
if lan and (not lan.is_private or lan.is_loopback or not hosts - {""}):
    raise ValueError("Configure a private LAN and device host names")


store.local_base = local_base(os.getenv("PI_READ_HOSTS",""),lan)
app=create(store, device_config=Path(os.environ["COUPLE_CONFIG"]))


def local_view(request):
    if not lan or not request.client or request.method not in ("GET","HEAD"):
        return False
    if request.url.hostname not in hosts or ipaddress.ip_address(request.client.host) not in lan:
        return False
    if any(k.startswith("x-forwarded-") or k in ("forwarded","cf-connecting-ip","via")
           for k in request.headers):
        return False
    path=request.url.path
    return (path in {"/","/index.html","/api","/timeline","/story","/binding","/setup/status","/canvas","/coast.jpg","/favicon.ico"}
            or path.startswith(("/assets/","/cats/","/asset/")))


@app.middleware("http")
async def device(request,call_next):
    if not local_view(request) and not hmac.compare_digest(request.headers.get("authorization","").encode(),auth):
        return Response(status_code=401,headers={"WWW-Authenticate":'Basic realm="Shiguang"'})
    if request.method!="GET" and request.headers.get("origin")!="https://"+request.headers["host"]:
        return Response(status_code=403)
    request.scope["headers"]=[(k,b"localhost" if k==b"host" else v) for k,v in request.scope["headers"]]
    return await call_next(request)

uvicorn.run(app,proxy_headers=False,host="0.0.0.0",port=8766,ssl_keyfile="/keys/tls.key",ssl_certfile="/keys/tls.crt",access_log=False)

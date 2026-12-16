import asyncio
from contextlib import asynccontextmanager, nullcontext
import ipaddress
import os
from pathlib import Path
import uvicorn
from fastapi import Response
from couple.revisit import local_base
from couple.server import create,Runtime

store=Runtime(os.environ["COUPLE_HOME"])

network = os.getenv("PI_READ_NETWORK")
lan = ipaddress.ip_network(network) if network else None
hosts = set(os.getenv("PI_READ_HOSTS","").lower().split(","))
if lan and (not lan.is_private or lan.is_loopback or not hosts - {""}):
    raise ValueError("Configure a private LAN and device host names")


store.local_base = local_base(os.getenv("PI_READ_HOSTS",""),lan)
app=create(store, device_config=Path(os.environ["COUPLE_CONFIG"]))


def on_lan(request):
    if not request.client or any(
        k.startswith("x-forwarded-") or k in ("forwarded","cf-connecting-ip","via")
        for k in request.headers
    ):
        return False
    address = ipaddress.ip_address(request.client.host)
    host = request.url.hostname
    if address.is_loopback:
        return host in {"localhost", "127.0.0.1", "::1"}
    return lan is not None and host in hosts and address in lan


@app.middleware("http")
async def device(request,call_next):
    if not on_lan(request):
        return Response(status_code=403)
    if request.method not in ("GET","HEAD") and request.headers.get("origin")!=request.url.scheme+"://"+request.headers["host"]:
        return Response(status_code=403)
    request.scope["headers"]=[(k,b"localhost" if k==b"host" else v) for k,v in request.scope["headers"]]
    return await call_next(request)

# Share the main event loop and its single set of WeChat listeners and memory workers.
class Reader(uvicorn.Server):
    def capture_signals(self):
        return nullcontext()


main_lifespan = app.router.lifespan_context


@asynccontextmanager
async def with_reader(application):
    async with main_lifespan(application) as state:
        reader = Reader(uvicorn.Config(application, host="0.0.0.0", port=8765,
                                      proxy_headers=False, lifespan="off", access_log=False))
        task = asyncio.create_task(reader.serve())
        try:
            while not reader.started:
                if task.done():
                    await task
                    raise RuntimeError("LAN reader failed to start")
                await asyncio.sleep(0.05)
            yield state
        finally:
            reader.should_exit = True
            await task


if lan:
    app.router.lifespan_context = with_reader

uvicorn.run(app,proxy_headers=False,host="0.0.0.0",port=8766,ssl_keyfile="/keys/tls.key",ssl_certfile="/keys/tls.crt",access_log=False)

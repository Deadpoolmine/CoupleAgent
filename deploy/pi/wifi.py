"""Offline-only Wi-Fi onboarding for a single NetworkManager radio."""
import dbus
import hmac
import os
import ssl
import subprocess
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

KEYS=Path("/etc/shiguang")
AP="Shiguang-Setup"
ADDR="10.42.0.1"
FORM="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>拾光 · 连接家庭网络</title><style>body{background:#fff8ee;color:#41382d;font:16px system-ui;margin:12vh auto;padding:24px;max-width:380px}input,button{display:block;width:100%;margin:10px 0 22px;padding:14px;border-radius:14px;border:1px solid #ded4c8;box-sizing:border-box;font:inherit}button{background:#41382d;color:white}</style>
<h1>拾光</h1><p>连接家庭 Wi-Fi</p><form method=post action="/join">
<label>网络名称<input name=ssid required maxlength=32></label>
<label>Wi-Fi 密码<input name=psk required type=password minlength=8 maxlength=63></label>
<label>拾光管理密码<input name=pin type=password required></label>
<button>连接网络</button></form>"""

def nm(*args):
    return subprocess.run(["nmcli","-w","35",*args],capture_output=True,text=True,timeout=42,
                          env={**os.environ,"LC_ALL":"C"})

def offline():
    res=nm("-t","-f","DEVICE,STATE","device")
    return res.returncode==0 and "wlan0:disconnected" in res.stdout.splitlines() and not any(
        line.startswith("eth0:connected") for line in res.stdout.splitlines())

def profile(ssid,psk,hotspot):
    bus=dbus.SystemBus()
    prefix="org.freedesktop.NetworkManager"
    manager=dbus.Interface(bus.get_object(prefix,"/org/freedesktop/NetworkManager/Settings"),prefix+".Settings")
    ident=str(uuid.uuid4())
    config={
        "connection":{"id":AP if hotspot else "拾光-"+ssid,"type":"802-11-wireless",
                      "uuid":ident,"interface-name":"wlan0","autoconnect":not hotspot},
        "802-11-wireless":{"ssid":dbus.ByteArray(ssid.encode()),"mode":"ap" if hotspot else "infrastructure",
                           "security":"802-11-wireless-security"},
        "802-11-wireless-security":{"key-mgmt":"wpa-psk","psk":psk},
        "ipv4":{"method":"shared" if hotspot else "auto"},
        "ipv6":{"method":"disabled" if hotspot else "auto"}}
    if hotspot:
        config["ipv4"]["address-data"]=dbus.Array([dbus.Dictionary(
            {"address":ADDR,"prefix":dbus.UInt32(24)},signature="sv")],signature="a{sv}")
    path=manager.AddConnectionUnsaved(dbus.Dictionary(config,signature="sa{sv}"))
    return ident,dbus.Interface(bus.get_object(prefix,path),prefix+".Settings.Connection")

class Form(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,body,status=200):
        self.send_response(status)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body.encode())
    def do_GET(self):
        self.reply(FORM)
    def do_POST(self):
        size=self.headers.get("Content-Length","")
        if (self.path!="/join" or self.headers.get("Origin")!="https://"+ADDR+":8443"
                or not size.isdecimal() or len(size)>4 or int(size)>2048):
            return self.reply("请求无效",400)
        fields=parse_qs(self.rfile.read(int(size)).decode(errors="replace"),max_num_fields=4)
        ssid,psk,pin=[fields.get(k,[""])[0] for k in ("ssid","psk","pin")]
        if not hmac.compare_digest(pin.encode(),(KEYS/"admin").read_bytes().strip()):
            return self.reply("管理密码错误",403)
        if not 1<=len(ssid.encode())<=32 or not 8<=len(psk.encode())<=63 or any(ord(c)<32 for c in ssid+psk):
            return self.reply("请检查网络名称或密码",400)
        self.server.join=(ssid,psk)
        self.reply("正在连接。请将手机切回家庭 Wi-Fi，打开 https://deadpoolandstar.local:8766 。如果连接失败，请稍候重新连接拾光热点。")

class Portal(HTTPServer):
    join=None
    def get_request(self):
        conn,addr=super().get_request()
        conn.settimeout(5)
        return self.context.wrap_socket(conn,server_side=True),addr

def provision():
    ident,ap=profile(AP,(KEYS/"hotspot").read_text().strip(),True)
    try:
        if not offline() or nm("con","up","uuid",ident).returncode:
            return
        with Portal((ADDR,8443),Form) as server:
            server.context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server.context.load_cert_chain(KEYS/"tls.crt",KEYS/"tls.key")
            server.timeout=3
            end=time.monotonic()+600
            while not server.join and time.monotonic()<end:
                server.handle_request()
            time.sleep(1)
    finally:
        ap.Delete()
    if server.join:
        uid,entry=profile(*server.join,False)
        if nm("con","up","uuid",uid).returncode:
            entry.Delete()
        else:
            entry.Save()

if __name__=="__main__":
    while True:
        time.sleep(15)
        if offline() and all((time.sleep(15) or offline()) for _ in range(4)):
            provision()

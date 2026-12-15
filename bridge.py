"""Agent-neutral stdio tools. No direct access to arbitrary local files."""
import os,sys,json
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from ports import ROOT,store,BASE
from library import ingest
from album import book

mcp=FastMCP("ours")
@mcp.tool()
def remember(note:str,author:str="",date:str="",filename:str="")->dict:
    """Record shared text or a single media file from the inbox. Use ISO date. Never guess authors."""
    if not filename:return ingest(note=note,author=author,day=date)
    inbox=Path(os.getenv("COUPLE_INBOX",ROOT/"inbox")).resolve()
    p=(inbox/filename).resolve()
    if p.parent!=inbox or not p.is_file():raise ValueError("Choose a file directly inside the configured inbox")
    with p.open("rb") as f:return ingest(f,p.name,note,author,date)
@mcp.tool()
def recall(query:str="",limit:int=10)->list[dict]:
    """Search shared memories by words, dates, people, visual labels. 'at' means seconds in video."""
    return store().search(query)[:min(max(limit,1),40)]
@mcp.tool()
def make_album(title:str,ids:list[str])->str:
    """Make a PDF from ordered memory IDs. Use the first frame of videos."""
    import uuid
    dest=ROOT/("album-"+uuid.uuid4().hex+".pdf")
    dest.write_bytes(book(title,[dict(id=i) for i in ids]))
    return str(dest)
def config():
    return {"tools":{"mcpServers":{"ours":{"command":sys.executable,"args":[str(BASE/"bridge.py")],"toolTimeout":200,"env":{k:v for k,v in os.environ.items() if k in ('COUPLE_HOME','COUPLE_MEMORY','COUPLE_INBOX','COUPLE_FONT')}}}}}
if __name__=='__main__':
    if '--config' in sys.argv:print(json.dumps(config(),indent=2))
    else:mcp.run(transport='stdio')


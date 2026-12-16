"""One isolated nanobot tool registry per WeChat turn."""
import asyncio
import base64
import json
from pathlib import Path
import sys

NAMES = {"exec", "exec_session", "list_exec_sessions", "read_file", "write_file",
         "list_dir", "apply_patch", "grep", "find_files", "rg", "run_cli_app"}


def registry():
    from nanobot.agent.tools.context import ToolContext
    from nanobot.agent.tools.loader import ToolLoader
    from nanobot.agent.tools.registry import ToolRegistry
    from nanobot.agent.tools.exec_session import ExecSessionManager
    from nanobot.config.schema import ToolsConfig
    from nanobot.agent.tools.subagent import SubagentTool
    ctx = ToolContext(config=ToolsConfig(), workspace="/work",
                      exec_session_manager=ExecSessionManager(), exec_owner_key=lambda:"turn")
    tools = ToolRegistry()
    classes = [cls for cls in ToolLoader().discover() if cls is not SubagentTool]
    ToolLoader(test_classes=classes).load(ctx,tools)
    return tools.excluding(frozenset(set(tools.tool_names)-NAMES))


async def worker():
    tools = registry()
    print(json.dumps(tools.get_definitions()),flush=True)
    for line in sys.stdin.buffer:
        try:
            name, args = json.loads(line)
            if name=="input":
                for filename, content in args.items():
                    if Path(filename).name!=filename:
                        raise ValueError()
                    Path(filename).write_bytes(base64.b64decode(content))
                continue
            if name not in NAMES:
                raise ValueError()
            result = await tools.execute(name,args)
            print(json.dumps(str(result)[:12000]),flush=True)
        except Exception:
            print(json.dumps("Tool unavailable"),flush=True)


class Workspace:
    def __init__(self, socket, files):
        self.socket, self.files = socket, files
        self.reader = self.writer = None
        self.lock = asyncio.Lock()

    async def connect(self):
        self.reader,self.writer = await asyncio.open_unix_connection(self.socket,limit=512000)
        return json.loads(await self.reader.readline())

    async def call(self, name, args):
        async with self.lock:
            try:
                async with asyncio.timeout(50):
                    if self.writer is None:
                        await self.connect()
                    if self.files:
                        inputs = {}
                        if sum(p.stat().st_size for p in self.files)<=32*1024**2:
                            for i,p in enumerate(self.files):
                                data = await asyncio.to_thread(p.read_bytes)
                                inputs[f"input{i+1}{p.suffix}"] = base64.b64encode(data).decode()
                        self.files = []
                        self.writer.write(json.dumps(["input",inputs]).encode()+b"\n")
                    self.writer.write(json.dumps([name,args]).encode()+b"\n")
                    await self.writer.drain()
                    return json.loads(await self.reader.readline())
            except (OSError,ValueError,TimeoutError):
                self.close()
                return "临时工作区不可用，未确认操作结果。"

    def close(self):
        if self.writer:
            self.writer.close()
            self.writer = None

    async def register(self, tools):
        from .tools import JournalTool
        global schemas
        if schemas is None:
            try:
                schemas = await asyncio.wait_for(self.connect(), timeout=18)
            except (OSError,ValueError,TimeoutError):
                self.close()
                return
        for schema in schemas:
            item = schema["function"]
            name = item["name"]
            if name not in NAMES or tools.has(name):
                continue
            def bind(tool_name):
                async def execute(**kwargs):
                    return await self.call(tool_name,kwargs)
                return execute
            tool = JournalTool(name,item["description"][:300],{},bind(name))
            tool._params = item["parameters"]
            tools.register(tool)


schemas = None


if __name__=="__main__":
    asyncio.run(worker())

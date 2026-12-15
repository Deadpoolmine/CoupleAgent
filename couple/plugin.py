"""Load only the bundled MemU Agent Plugin in the app workspace."""
import os
import sys
from pathlib import Path

from nanobot.agent.plugins import agent_plugin_mcp_servers
from nanobot.agent.tools.mcp import connect_mcp_servers
from nanobot.agent.tools.registry import ToolRegistry

ROOT = Path(__file__).resolve().parents[1]


async def connect(store):
    server = agent_plugin_mcp_servers(ROOT).get("memu")
    if not server:
        raise RuntimeError("MemU plugin not enabled")
    env = {k:v for k,v in os.environ.items() if k.startswith("COUPLE_")}
    env.update(COUPLE_HOME=str(store.path.parent.resolve()),PYTHONUTF8="1")
    cfg = server.model_copy(update=dict(command=sys.executable,cwd=str(ROOT),
                                         env={**server.env,**env},tool_timeout=240))
    tools = ToolRegistry()
    connections = await connect_mcp_servers({"memu":cfg},tools)
    if "memu" not in connections:
        raise RuntimeError("MemU MCP connection unavailable")
    store.memory_tools = tools
    return connections["memu"]


if __name__ == "__main__":
    from nanobot.agent.plugins import set_agent_plugin_enabled
    set_agent_plugin_enabled(ROOT, "memu", True)

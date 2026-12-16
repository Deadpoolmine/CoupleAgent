import asyncio
from nanobot.agent.tools.registry import ToolRegistry
from couple.workspace import turn_files


def test_turn_files(tmp_path):
    source = tmp_path / "note.txt"
    source.write_text("original")
    tools = ToolRegistry()
    with turn_files(tools, [source]) as root:
        assert not tools.has("exec") and not tools.has("run_cli_app")
        assert (root / "input1.txt").read_text() == "original"
        asyncio.run(tools.execute("write_file", {"path":"result.txt","content":"done"}))
        assert (root / "result.txt").read_text() == "done"
        asyncio.run(tools.execute("write_file", {"path":str(source),"content":"edited"}))
        assert source.read_text() == "original"
    assert not root.exists()

"""Nanobot file tools scoped to disposable copies of this turn's attachments."""
from contextlib import contextmanager
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from nanobot.agent.tools.file_state import FileStates
from nanobot.agent.tools.filesystem import ListDirTool, ReadFileTool, WriteFileTool
from nanobot.agent.tools.apply_patch import ApplyPatchTool
from nanobot.agent.tools.search import FindFilesTool, GrepTool

from .runtime import LIMIT


@contextmanager
def turn_files(tools, media):
    with TemporaryDirectory(prefix="shiguang-") as folder:
        root = Path(folder).resolve()
        budget = LIMIT
        for i, source in enumerate(media or [], 1):
            path = Path(source)
            if not path.is_file() or path.is_symlink():
                continue
            size = path.stat().st_size
            if size <= budget:
                shutil.copyfile(path, root / f"input{i}{path.suffix}")
                budget -= size
        states = FileStates()
        for cls in (ReadFileTool, WriteFileTool, ListDirTool, ApplyPatchTool, FindFilesTool, GrepTool):
            tools.register(cls(workspace=root, allowed_dir=root, restrict_to_workspace=True,
                               file_states=states))
        yield root

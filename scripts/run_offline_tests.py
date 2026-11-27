r"""Run tests without network, live credentials or access to persistent databases.

Usage: .venv\Scripts\python.exe -B scripts/run_offline_tests.py
Optional pytest arguments follow the script name. Work files stay in the ignored
data/test-runs directory so a failed run can be inspected before cleanup.
"""

from pathlib import Path
import os
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

from src.core.config import get_settings, data_directory

settings = get_settings()
protected_files = {ROOT / ".env", Path(settings.sqlite.local_db_path)}
protected_files.update((ROOT / "data").glob("*.db"))
protected_trees = [ROOT / ".git", ROOT / ".venv", ROOT / "data/stage2a-backups",
                   Path(settings.qdrant.path), data_directory() / "models"]
protected_files = {p.resolve() for p in protected_files}
protected_trees = [p.resolve() for p in protected_trees]

run_root = ROOT / "data/test-runs"
run_root.mkdir(parents=True, exist_ok=True)
run_path = Path(tempfile.mkdtemp(prefix="offline-", dir=run_root)).resolve()
assert run_path.parent == run_root.resolve()
os.environ.update({
    "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
    "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "LLM_API_KEY": "",
    "QDRANT_MODE": "local", "QDRANT_PATH": str(run_path / "default-vectors"),
    "LOCAL_METADATA_PATH": str(run_path / "default-metadata.db"),
    "SQLITE_DB_PATH": str(run_path / "legacy-alias.db"),
    "SQLITE_DATABASE_PATH": str(run_path / "legacy-alias.db"),
})
get_settings.cache_clear()


def protected(path):
    resolved = Path(path).resolve()
    return resolved in protected_files or any(resolved.is_relative_to(tree) for tree in protected_trees)


def guard(event, args):
    if event in {"socket.connect", "socket.bind", "socket.getaddrinfo"}:
        # Windows asyncio uses loopback sockets internally to implement socketpair.
        frame = sys._getframe(1)
        while frame is not None:
            if frame.f_code.co_name == "_fallback_socketpair" and Path(frame.f_code.co_filename).name == "socket.py":
                break
            frame = frame.f_back
        else:
            raise RuntimeError("Offline tests block network requests and service listeners")
    if event == "sqlite3.connect" and protected(args[0]):
        raise RuntimeError("Offline tests cannot open persistent databases")
    if event == "open":
        path, mode, flags = args
        writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
            isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
        if writing and isinstance(path, (str, bytes)) and protected(os.fsdecode(path)):
            raise RuntimeError("Offline tests cannot modify protected project files or model caches")


sys.addaudithook(guard)
import pytest

arguments = sys.argv[1:] or [str(ROOT / "tests")]
print("Isolated test work directory:", run_path.relative_to(ROOT))
code = pytest.main(arguments + ["-p", "no:cacheprovider", "-p", "pytest_asyncio.plugin",
                              "--basetemp", str(run_path / "pytest"), "--tb=short", "--color=no"])
print("PYTEST_EXIT_CODE", code)
raise SystemExit(int(code))

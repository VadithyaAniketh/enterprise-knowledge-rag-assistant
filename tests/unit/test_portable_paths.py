"""Configuration must resolve to the same paths from an unrelated working directory."""

import json
import os
from pathlib import Path
import subprocess
import sys
import shutil

from src.core.config import PROJECT_ROOT, QdrantSettings, SQLiteSettings


def test_relative_paths_are_anchored_to_checkout():
    assert QdrantSettings(path="data/test-vectors").path == str(PROJECT_ROOT / "data/test-vectors")
    assert SQLiteSettings(local_db_path="data/test-metadata.db").local_db_path == str(PROJECT_ROOT / "data/test-metadata.db")


def test_external_paths_open_from_different_working_directories(tmp_path):
    env = dict(os.environ, QDRANT_MODE="local", QDRANT_PATH=str(tmp_path / "vectors"),
               LOCAL_METADATA_PATH=str(tmp_path / "metadata.db"))
    other = tmp_path / "different-working-folder"
    other.mkdir()
    code = """
import json
from src.core.config import get_settings
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore
s=get_settings(); a=QdrantAdapter(); db=SQLiteMetadataStore()
print(json.dumps([s.qdrant.path,str(db.db_path),a.check_health()]))
a.close()
"""
    outputs = []
    for cwd in (PROJECT_ROOT, other):
        result = subprocess.run([sys.executable, "-B", "-c", code], cwd=cwd, env=env, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr
        outputs.append(json.loads(result.stdout.splitlines()[-1]))
    assert outputs[0] == outputs[1] == [str(tmp_path / "vectors"), str(tmp_path / "metadata.db"), True]


def test_default_external_directory_does_not_depend_on_checkout(tmp_path, monkeypatch):
    from src.core.config import data_directory
    monkeypatch.setenv("RAG_DATA_DIR", str(tmp_path / "external"))
    assert data_directory() == tmp_path / "external"


def test_default_vector_directory_does_not_read_windows_system_path(tmp_path, monkeypatch):
    monkeypatch.delenv("QDRANT_PATH", raising=False)
    monkeypatch.setenv("RAG_DATA_DIR", str(tmp_path / "external"))
    monkeypatch.setenv("PATH", "C:/Windows;C:/SomeProgram")
    assert QdrantSettings(_env_file=None).path == str(tmp_path / "external/qdrant")


def test_relocated_checkout_reads_its_own_env_from_another_cwd(tmp_path):
    checkout = tmp_path / "relocated-checkout"
    shutil.copytree(PROJECT_ROOT / "src", checkout / "src", ignore=shutil.ignore_patterns("__pycache__"))
    (checkout / ".env").write_text("QDRANT_PATH=runtime/vectors\nLOCAL_METADATA_PATH=runtime/metadata.db\n")
    env = dict(os.environ)
    for key in ("QDRANT_PATH", "LOCAL_METADATA_PATH", "RAG_DATA_DIR"):
        env.pop(key, None)
    code = """
import sys,json
sys.path.insert(0,sys.argv[1])
from src.core.config import get_settings, PROJECT_ROOT
s=get_settings()
print(json.dumps([str(PROJECT_ROOT),s.qdrant.path,s.sqlite.local_db_path]))
"""
    result = subprocess.run([sys.executable, "-B", "-c", code, str(checkout)], cwd=tmp_path,
                            env=env, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [str(checkout), str(checkout / "runtime/vectors"), str(checkout / "runtime/metadata.db")]

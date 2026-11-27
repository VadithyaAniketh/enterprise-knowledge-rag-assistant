"""Download only the two configured CPU model snapshots and report cache disk use."""

import json
from pathlib import Path

from huggingface_hub import model_info, snapshot_download
from src.core.config import get_settings


def disk_bytes(path):
    seen = set()
    total = 0
    for file in path.rglob("*"):
        if file.is_file():
            stat = file.stat()
            identity = (stat.st_dev, stat.st_ino)
            if identity not in seen:
                seen.add(identity)
                total += stat.st_size
    return total


def main():
    settings = get_settings()
    reports = []
    for model in (settings.embedding, settings.reranker):
        cache = Path(model.cache_folder)
        before = disk_bytes(cache) if cache.exists() else 0
        info = model_info(model.model_name, files_metadata=True, token=False)
        available = {file.rfilename for file in info.siblings}
        weights = "model.safetensors" if "model.safetensors" in available else "pytorch_model.bin"
        files = [name for name in available if (
            ("/" not in name and name.endswith((".json", ".txt")))
            or name in (weights, "1_Pooling/config.json")
        )]
        if weights not in available:
            raise RuntimeError("Required model weights were not found: " + model.model_name)
        snapshot = snapshot_download(
            model.model_name, revision="main", allow_patterns=files,
            cache_dir=cache, token=False, max_workers=2,
        )
        after = disk_bytes(cache)
        reports.append({"model": model.model_name, "revision": Path(snapshot).name,
                        "snapshot": snapshot, "cache": str(cache),
                        "selected_files": sorted(files), "additional_bytes": after - before})
    for cache in {Path(model.cache_folder) for model in (settings.embedding, settings.reranker)}:
        reports.append({"cache": str(cache), "total_bytes": disk_bytes(cache)})
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()

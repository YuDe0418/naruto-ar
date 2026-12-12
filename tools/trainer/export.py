"""Build a private, portable Colab archive without modifying the source dataset."""

import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

import yaml

from core import NAMES, ROOT
from tools.trainer.dataset import audit


def export_colab(root, output=None):
    report = audit(root)
    if report["errors"]:
        raise ValueError(report["errors"][0])
    root = Path(report["root"])
    output = Path(output or ROOT / "exports")
    output.mkdir(parents=True, exist_ok=True)
    config = dict(train="images/train", val="images/val", names=NAMES)
    counts = {s: report["counts"][s] for s in ("train", "val")}
    hashes = {}

    # Only package audited pairs. No user YAML directives, paths, caches or test images.
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        path = Path(tmp) / "dataset.zip"
        with zipfile.ZipFile(path, "x") as z:
            for item in report["samples"]:
                split = item["split"]
                if split not in counts:
                    continue
                photo = Path(item["name"])
                for folder, name in (("images", photo), ("labels", photo.with_suffix(".txt"))):
                    rel = Path(folder) / split / name
                    source = root / rel
                    if not source.resolve(strict=True).is_relative_to(root):
                        raise ValueError("資料檔案不可連結至資料集外部")
                    content = source.read_bytes()
                    hashes[rel.as_posix()] = hashlib.sha256(content).hexdigest()
                    z.writestr(zipfile.ZipInfo(rel.as_posix()), content)
            manifest = dict(format=1, counts=counts, hashes=hashes)
            z.writestr(zipfile.ZipInfo("data.yaml"), yaml.safe_dump(config))
            z.writestr(zipfile.ZipInfo("manifest.json"), json.dumps(manifest, sort_keys=True))
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        target = output / f"narutoar_{digest[:16]}.zip"
        if target.exists():
            with target.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise ValueError("已有同名 ZIP 但內容不同，請先移開損壞的檔案")
        else:
            path.rename(target)
    return dict(
        path=str(target),
        sha256=digest,
        train=sum(counts["train"]),
        val=sum(counts["val"]),
        warnings=report["warnings"],
    )

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import yaml
from PIL import Image

from core import NAMES, ROOT
from tools.collector.main import Dataset
from tools.trainer.export import export_colab
from tools.trainer import main as server


def notebook_cells():
    nb = json.loads((ROOT / "tools/colab/NarutoAR_Trainer.ipynb").read_text(encoding="utf8"))
    return {
        c["id"]: compile("".join(c["source"]), c["id"], "exec")
        for c in nb["cells"]
        if c["cell_type"] == "code"
    }


class ColabTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.src = Dataset(self.work / "結印").root
        self.out = self.work / "exports"
        for i, s in enumerate(("train", "val", "test")):
            Image.new("RGB", (32, 32), (i * 90, 40, 70)).save(
                self.src / "images" / s / "sv_12_a.jpg"
            )
            (self.src / "labels" / s / "sv_12_a.txt").write_text("12 .5 .5 .4 .4")
        Image.new("RGB", (32, 32), "blue").save(self.src / "images/train/sv_13_b.png")
        (self.src / "labels/train/sv_13_b.txt").touch()
        (self.src / "private.pt").write_bytes(b"private")
        self.env = {}
        exec(notebook_cells()["data"], self.env)

    def test_export_round_trip(self):
        result = export_colab(self.src, self.out)
        self.assertEqual(result, export_colab(self.src, self.out))
        archive = Path(result["path"])
        with zipfile.ZipFile(archive) as z:
            self.assertEqual(len(z.namelist()), 8)
            self.assertFalse(any("/test/" in n or n.endswith(".pt") for n in z.namelist()))
            self.assertEqual(z.read("labels/train/sv_13_b.txt"), b"")
            self.assertEqual(yaml.safe_load(z.read("data.yaml"))["names"], NAMES)
        sha, path = self.env["unpack"](archive, self.work / "runtime")
        self.assertEqual(sha, result["sha256"])
        data = Path(yaml.safe_load(path.read_text(encoding="utf8"))["path"])
        self.assertEqual(
            (data / "images/train/sv_12_a.jpg").read_bytes(),
            (self.src / "images/train/sv_12_a.jpg").read_bytes(),
        )

    def test_reject_bad_archive_and_orphans(self):
        path = Path(export_colab(self.src, self.out)["path"])
        with zipfile.ZipFile(path, "a") as z:
            z.writestr("../escape", "test")
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        bad = path.with_name(f"narutoar_{sha[:16]}.zip")
        path.rename(bad)
        with self.assertRaises(ValueError):
            self.env["unpack"](bad, self.work / "runtime")
        self.assertFalse((self.work / "runtime" / "escape").exists())
        (self.src / "labels/train/sv_12_a.txt").write_text("")
        with self.assertRaises(ValueError):
            export_colab(self.src, self.out)

    def test_export_action(self):
        with (
            patch.object(server, "environment", return_value={}),
            patch.object(
                server, "export_colab", side_effect=lambda path: export_colab(path, self.out)
            ),
        ):
            jobs = server.Jobs()
            result = jobs.action("/export", {"root": str(self.src)})
            self.assertEqual((result["train"], result["val"]), (2, 1))
            jobs.process = SimpleNamespace(poll=lambda: None)
            jobs.run = Path("active")
            with self.assertRaises(ValueError):
                jobs.action("/export", {"root": str(self.src)})

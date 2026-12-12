"""Opt-in offline test. Random initial weights, temporary synthetic images only."""

import os
from unittest.mock import patch
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageDraw
import numpy as np

from core import ROOT
from core.detector import Detector
from tools.collector.main import Dataset
from tools.trainer.training import read, curves
from tools.trainer import main as server


def smoke():
    os.environ["YOLO_OFFLINE"] = "true"
    (ROOT / ".local").mkdir(exist_ok=True)
    with (
        tempfile.TemporaryDirectory(dir=ROOT / ".local") as temp,
        patch.object(server, "RUNS", Path(temp) / "runs"),
    ):
        root = Dataset(Path(temp) / "dataset").root
        for split in ("train", "val"):
            for i in range(4):
                img = Image.new("RGB", (96, 96), (i * 50, 8, 7))
                ImageDraw.Draw(img).rectangle((24, 24, 72, 72), fill="green")
                img.save(root / "images" / split / f"sv_00_{i}.jpg")
                (root / "labels" / split / f"sv_00_{i}.txt").write_text("0 .5 .5 .5 .5")
        config = dict(
            device=sys.argv[1] if len(sys.argv) > 1 else "cpu",
            model=sys.argv[2] if len(sys.argv) > 2 else "yolo11n",
            epochs=2,
            batch=2,
            imgsz=96,
            pretrained=False,
            amp=False,
            seed=42,
            patience=20,
            workers=2,
        )
        jobs = server.Jobs()
        jobs.action("/audit", dict(root=str(root)))
        ref = jobs.action("/start", dict(root=str(root), **config))
        jobs.action("/stop", ref)
        run = jobs.run
        for expected in ("已暫停", "完成"):
            if expected == "完成":
                jobs.action("/resume", ref)
            code = jobs.process.wait()
            if code != 0:
                raise RuntimeError(server.detail(run)["log"])
            assert jobs.active() is None
            assert read(run / "status.json")["state"] == expected
            print(expected, server.detail(run)["curves"], flush=True)
        assert server.history()[0]["summary"]
        assert "confusion_matrix.png" in server.detail(run)["plots"]
        assert read(run / "status.json")["state"] == "完成"
        assert len(curves(run)) == 2 and read(run / "summary.json")["ap"]
        detector = Detector(run / "weights" / "best.pt", config["device"])
        print(detector.predict(np.array(img), size=96))
        print("smoke OK")


if __name__ == "__main__":
    smoke()

"""Offline GPU exercise for the exact notebook cells, using temporary synthetic images."""

import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageDraw
from core import ROOT
from core.detector import Detector
from tools.collector.main import Dataset
from tools.trainer.export import export_colab


def smoke():
    os.environ["YOLO_OFFLINE"] = "true"
    notebook = json.loads((ROOT / "tools/colab/NarutoAR_Trainer.ipynb").read_text(encoding="utf8"))
    code = {cell["id"]: "".join(cell["source"]) for cell in notebook["cells"]}
    with tempfile.TemporaryDirectory(dir=ROOT / ".local") as tmp:
        work = Path(tmp)
        src = Dataset(work / "dataset").root
        for split in ("train", "val"):
            for i in range(4):
                img = Image.new("RGB", (96, 96), (i * 50, 8 if split == "train" else 70, 7))
                ImageDraw.Draw(img).rectangle((24, 24, 72, 72), fill="green")
                img.save(src / "images" / split / f"sv_00_{i}.jpg")
                (src / "labels" / split / f"sv_00_{i}.txt").write_text("0 .5 .5 .5 .5")
        base = work / "Drive"
        archive = Path(export_colab(src, base)["path"])
        env = dict(
            BASE=base,
            LOCAL=work / "local",
            DEST=base / "experiments" / "smoke",
            RUN_ID="smoke",
            SIZE=96,
            BATCH=2,
            SAVE_EVERY=5,
            PLAN={"EXP-02": "yolo11n", "EXP-03": "yolo11s"},
            PARAMS=dict(
                epochs=2,
                batch=2,
                imgsz=96,
                device="0",
                workers=0,
                seed=42,
                patience=20,
                amp=False,
                pretrained=False,
                fliplr=0.0,
            ),
        )
        for cell in ("data", "engine", "evaluate", "bundle"):
            exec(compile(code[cell], cell, "exec"), env)
        env["SHA"], env["DATA"] = env["unpack"](archive, work / "input")
        save = env["save_snapshot"]

        def cut(*args):
            save(*args)
            raise InterruptedError("simulate runtime loss")

        env["save_snapshot"] = cut
        try:
            env["experiment"]("EXP-02", "yolo11n")
        except InterruptedError:
            pass
        else:
            raise AssertionError("checkpoint callback not invoked")
        env["save_snapshot"] = save
        # Simulate a new runtime without any local weights or training history.
        env["LOCAL"].rename(work / "previous")
        env["SHA"], env["DATA"] = env["unpack"](archive, work / "input")
        exec(code["train"], env)
        for tag in env["PLAN"]:
            dest = env["DEST"] / tag
            assert len((dest / "results.csv").read_text().splitlines()) == 3
            Detector(dest / "best.pt", "0")
        shutil.copyfile(env["DEST"] / "EXP-02" / "best.pt", base / "EXP-01.pt")
        exec(code["train"], env)
        rows = env["compare"]()
        assert [r["experiment"] for r in rows] == ["EXP-01", "EXP-02", "EXP-03"]
        with zipfile.ZipFile(env["bundle_results"]()) as z:
            assert z.testzip() is None and len(z.namelist()) == 13
        print("Colab offline smoke OK")


if __name__ == "__main__":
    smoke()

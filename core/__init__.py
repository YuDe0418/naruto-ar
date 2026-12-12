"""NarutoAR local inference tools."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
NAMES = "Rat Ox Tiger Rabbit Dragon Snake Horse Ram Monkey Bird Dog Boar Clone".split()
ZH = list("子丑寅卯辰巳午未申酉戌亥") + ["十字／壬"]
LABELS = [f"{zh} {en}" for zh, en in zip(ZH, NAMES)] + ["無結印"]
os.environ["YOLO_CONFIG_DIR"] = str(ROOT / ".local" / "yolo")
Path(os.environ["YOLO_CONFIG_DIR"]).mkdir(parents=True, exist_ok=True)
os.environ["YOLO_AUTOINSTALL"] = "false"
os.environ["MPLCONFIGDIR"] = str(ROOT / ".local" / "mpl")


def check_names(names):
    if names != dict(enumerate(NAMES)) and names != NAMES:
        raise ValueError("類別必須依 Collector ID 0–12 排列，十字與壬共用 Clone")

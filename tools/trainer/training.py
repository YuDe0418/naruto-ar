import csv
import json
import math
import platform
import time
from importlib.metadata import version
from pathlib import Path

from core import NAMES
from tools.trainer.dataset import snapshot

MODELS = ("yolo11n", "yolo11s")
LIMITS = {
    "epochs": (1, 2000),
    "batch": (1, 128),
    "imgsz": (64, 1536),
    "workers": (0, 16),
    "patience": (0, 500),
    "seed": (0, 2147483647),
}
METRICS = [
    "train/box_loss",
    "train/cls_loss",
    "train/dfl_loss",
    "metrics/precision(B)",
    "metrics/recall(B)",
    "metrics/mAP50(B)",
    "metrics/mAP50-95(B)",
]


def environment():
    info = {"Python": platform.python_version(), "GPU": None}
    try:
        import torch

        info.update(
            PyTorch=torch.__version__,
            Ultralytics=version("ultralytics"),
            CUDA=torch.version.cuda or "CPU",
        )
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            info.update(GPU=props.name, VRAM=f"{props.total_memory / 2**20:.0f} MiB")
        else:
            info["提示"] = "CUDA 不可用，請檢查驅動及 PyTorch，或手動選 CPU"
    except Exception as exc:
        info["錯誤"] = str(exc)
    return info


def settings(data, gpu):
    if data.get("model") not in MODELS or data.get("device") not in ("0", "cpu"):
        raise ValueError("模型或運算裝置無效")
    if data["device"] == "0" and not gpu:
        raise ValueError("CUDA 無法使用，請先檢查 GPU 或手動選擇 CPU")
    for key, (low, high) in LIMITS.items():
        if type(data.get(key)) is not int or not low <= data[key] <= high:
            raise ValueError(f"{key} 需為 {low}–{high} 的整數")
    if data["imgsz"] % 32:
        raise ValueError("影像尺寸須為 32 的倍數")
    return {k: data[k] for k in [*LIMITS, "model", "device"]} | {
        "amp": data.get("amp") is True and data["device"] == "0",
        "pretrained": data.get("pretrained") is True,
    }


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf8")
    # Windows may hold a read handle briefly during a browser poll.
    for attempt in range(6):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.05)


def read(path):
    return json.loads(path.read_text(encoding="utf8")) if path.is_file() else {}


def curves(run):
    path = run / "results.csv"
    rows = []
    if path.exists():
        with path.open(encoding="utf8") as file:
            for row in csv.DictReader(file, skipinitialspace=True):
                try:
                    values = [float(row[k]) for k in ["epoch", *METRICS]]
                    if all(map(math.isfinite, values)):
                        rows.append(values)
                except (ValueError, KeyError, TypeError):
                    continue  # the last line may still be in flight
    return rows


class Paused(Exception):
    pass


def train(run, resume=False):
    job = read(run / "job.json")
    cfg = job["settings"].copy()
    params = dict(start=time.time(), state="準備中", epoch=0)

    def progress(**changes):
        params.update(changes)
        write(run / "status.json", params)

    progress()
    try:
        if not resume:
            snapshot(job["root"], run / "dataset")
        from ultralytics import YOLO, settings as yolo_settings
        import torch

        yolo_settings.update(
            {
                "sync": False,
                "hub": False,
                "comet": False,
                "wandb": False,
                "clearml": False,
                "mlflow": False,
            }
        )
        name = cfg.pop("model")
        if resume:
            model = YOLO(str(run / "weights" / "last.pt"))
            cfg = dict(resume=True)
        else:
            model = YOLO(name + (".pt" if cfg["pretrained"] else ".yaml"))
            cfg.update(
                data=str(run / "dataset" / "data.yaml"),
                project=str(run.parent),
                name=run.name,
                exist_ok=True,
                fliplr=0.0,
                plots=True,
                save=True,
            )

        def epoch_start(t):
            progress(state="訓練中", epoch=t.epoch, initial=t.start_epoch)

        def batch_end(t):
            if time.monotonic() - params.get("sample_time", 0) >= 1:
                memory = torch.cuda.memory_reserved() / 2**20 if t.device.type == "cuda" else 0
                progress(vram=round(memory), sample_time=time.monotonic())

        def saved(t):
            memory = torch.cuda.memory_reserved() / 2**20 if t.device.type == "cuda" else 0
            progress(epoch=t.epoch + 1, vram=round(memory))
            if (run / "stop").exists() and not t.stop:
                # Exit before final_eval strips optimizer state from last.pt.
                raise Paused()

        model.add_callback("on_train_epoch_start", epoch_start)
        model.add_callback("on_train_batch_end", batch_end)
        model.add_callback("on_model_save", saved)
        metrics = model.train(**cfg)
        box = metrics.box
        summary = dict(zip(["precision", "recall", "map50", "map"], map(float, box.mean_results())))
        summary["ap"] = {NAMES[int(i)]: float(ap) for i, ap in zip(box.ap_class_index, box.ap)}
        write(run / "summary.json", summary)
        progress(state="完成", end=time.time())
    except Paused:
        progress(state="已暫停", end=time.time())
    except Exception as exc:
        progress(state="失敗", error=str(exc), end=time.time())
        raise


if __name__ == "__main__":
    import sys

    train(Path(sys.argv[1]), "--resume" in sys.argv)

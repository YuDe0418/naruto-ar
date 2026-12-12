"""Isolated Detector bridge. Only the AR process ever opens the camera.

One in-flight image, no backlog. A fixed-size header precedes each BGR image.
The dedicated stdout pipe carries only short JSON replies, never camera images.
"""

import hashlib
import json
import os
from pathlib import Path
from queue import Empty, Queue
import struct
import subprocess
import sys
from threading import Event, Thread
from time import monotonic

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv/Scripts/python.exe"
WEIGHTS = {
    "11n": ("EXP-02", "0e29b461d261aac36727bf460de0006db679e4f1b1a16cf3cf99c6cbb2085a9f"),
    "11s": ("EXP-03", "5b1ce0be968cdacaf74bf364e044a056e92534d254f6e011f56b199824d5a2a5"),
}
HEADER = struct.Struct("<II")
CONF = 0.60
SIZE = 640


def weight(name):
    experiment, digest = WEIGHTS[name]
    path = ROOT / "exports/Colab_results" / experiment / "best.pt"
    if not path.is_file():
        raise FileNotFoundError(f"找不到 {experiment}/best.pt")
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"{experiment} 權重與已驗證版本不符")
    return path


def serve(name):
    pipe = sys.stdout
    sys.stdout = sys.stderr

    def reply(**data):
        print(json.dumps(data), file=pipe, flush=True)

    try:
        from core.detector import Detector
        import torch

        device = "0" if torch.cuda.is_available() else "cpu"
        detector = Detector(weight(name), device)
        detector.predict(np.zeros((384, SIZE, 3), np.uint8), conf=CONF, size=SIZE)
        reply(device="CUDA" if device == "0" else "CPU")
        source = sys.stdin.buffer
        while header := source.read(HEADER.size):
            h, w = HEADER.unpack(header)
            if not (0 < h <= SIZE and 0 < w <= SIZE):
                raise ValueError("影格尺寸錯誤")
            frame = np.frombuffer(source.read(h * w * 3), np.uint8).reshape(h, w, 3)
            detection, _ = detector.predict(frame, conf=CONF, size=SIZE)
            reply(
                label=detection.label if detection else None,
                confidence=detection.confidence if detection else 0.0,
            )
    except Exception as exc:
        reply(error=str(exc) or type(exc).__name__)


class SealWorker:
    """Supervise the other Python environment without blocking the GL thread."""

    def __init__(self, name):
        self.name = name
        self.error = ""
        self.device = ""
        self.job = Queue(1)
        self.done = Queue(1)
        self.closing = Event()
        self.in_flight = False
        self.process = None
        self.started = monotonic()
        self.thread = Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self):
        try:
            weight(self.name)
            if not PYTHON.is_file():
                raise FileNotFoundError("找不到 Detector 的 .venv")
            with subprocess.Popen(
                [str(PYTHON), "-X", "utf8", "-m", "ar.yolo", self.name],
                cwd=ROOT,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            ) as child:
                self.process = child

                def receive():
                    line = child.stdout.readline()
                    if not line:
                        raise RuntimeError("YOLO 程序已中斷")
                    message = json.loads(line)
                    if "error" in message:
                        raise RuntimeError(message["error"])
                    return message

                try:
                    if self.closing.is_set():
                        return
                    self.device = receive()["device"]
                    while not self.closing.is_set():
                        try:
                            generation, stamp, raw = self.job.get(timeout=0.15)
                        except Empty:
                            if child.poll() is not None:
                                raise RuntimeError("YOLO 程序已中斷")
                            continue
                        # Same orientation as the Collector and standalone Detector.
                        h, w = raw.shape[:2]
                        scale = min(1.0, SIZE / max(w, h))
                        frame = cv2.resize(raw, (round(w * scale), round(h * scale)))
                        child.stdin.write(HEADER.pack(*frame.shape[:2]))
                        child.stdin.write(memoryview(frame).cast("B"))
                        child.stdin.flush()
                        result = receive()
                        self.done.put_nowait(
                            (generation, stamp, result["label"], result["confidence"])
                        )
                finally:
                    if child.poll() is None:
                        child.terminate()
        except Exception as exc:
            if not self.closing.is_set():
                self.error = str(exc) or type(exc).__name__
                print("結印辨識無法使用", self.error, file=sys.stderr)

    def submit(self, raw, generation, stamp):
        if not self.device or self.in_flight or self.error or self.closing.is_set():
            return
        self.in_flight = True
        self.submitted = monotonic()
        self.job.put_nowait((generation, stamp, raw))

    def poll(self):
        try:
            result = self.done.get_nowait()
        except Empty:
            if not self.device and not self.error and monotonic() - self.started > 60:
                self.error = "載入模型逾時"
                self.close()
            elif self.in_flight and not self.error and monotonic() - self.submitted > 8:
                self.error = "結印辨識逾時"
                self.close()
            return None
        self.in_flight = False
        return result

    def close(self):
        self.closing.set()
        child = self.process
        if child is not None and child.poll() is None:
            child.terminate()
        self.thread.join(timeout=2)


if __name__ == "__main__":
    serve(sys.argv[1])

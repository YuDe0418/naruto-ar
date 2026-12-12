"""NarutoAR Detector v0.1.3. Only opens the camera after validating local weights."""

import argparse
import ctypes
import os
import sys
import threading
from pathlib import Path
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from core import RUNS
from core.detector import Detector, Stabilizer
from tools.detector.display import render
from tools.detector.guided import Guide

import cv2


def enable_dpi():
    """Request physical pixels before either Tk or HighGUI creates a window."""
    if sys.platform == "win32":
        user = ctypes.windll.user32
        if hasattr(user, "SetProcessDpiAwarenessContext"):
            user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # per-monitor V2
        else:
            user.SetProcessDPIAware()


def maximize(title):
    if sys.platform != "win32":
        return
    from ctypes import wintypes

    user = ctypes.windll.user32
    user.FindWindowW.restype = wintypes.HWND
    hwnd = user.FindWindowW(None, title)
    if hwnd:
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        if pid.value == os.getpid():
            user.ShowWindow(wintypes.HWND(hwnd), 3)  # SW_MAXIMIZE


def configure_capture(cap):
    # Some drivers accept arbitrary requests but silently return VGA.
    for width, height in [(1920, 1080), (1280, 720)]:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        if (
            cap.get(cv2.CAP_PROP_FRAME_WIDTH) >= width
            and cap.get(cv2.CAP_PROP_FRAME_HEIGHT) >= height
        ):
            break


def choose():
    import tkinter as tk
    from tkinter.filedialog import askopenfilename

    root = tk.Tk()
    root.withdraw()
    try:
        return askopenfilename(
            parent=root,
            title="選擇可信任的本機結印模型",
            initialdir=str(RUNS if RUNS.exists() else RUNS.parent),
            filetypes=[("YOLO", "*.pt")],
        )
    finally:
        root.destroy()


class Camera:
    """Keep the latest frame only, so slow inference doesn't build a queue."""

    def __init__(self, index):
        self.cap = cv2.VideoCapture(index)
        if not self.cap.isOpened():
            self.cap.release()
            raise RuntimeError("無法開啟攝影機，請確認權限、編號並關閉 Collector")
        configure_capture(self.cap)
        self.closed = False
        self.ready = threading.Condition()
        self.latest = None
        self.thread = threading.Thread(target=self.capture, daemon=True)
        self.thread.start()

    def capture(self):
        start, count, fps = monotonic(), 0, 0.0
        try:
            while not self.closed:
                ok, frame = self.cap.read()
                if not ok:
                    break
                now = monotonic()
                count += 1
                if now - start >= 1:
                    fps, count, start = count / (now - start), 0, now
                with self.ready:
                    self.latest = (frame, now, fps)
                    self.ready.notify()
        finally:
            self.cap.release()
            with self.ready:
                self.closed = True
                self.ready.notify()

    def read(self):
        with self.ready:
            self.ready.wait_for(lambda: self.latest is not None or self.closed, timeout=5)
            if self.closed or self.latest is None:
                raise RuntimeError("攝影機讀取中斷")
            packet, self.latest = self.latest, None
            return packet

    def close(self):
        self.closed = True
        self.thread.join(timeout=2)


def run(args, model):
    import torch

    cfg = dict(
        model=str(model.path),
        device=model.device,
        conf=args.conf,
        iou=args.iou,
        size=args.size,
        boxes=True,
        debug=True,
        mirror=True,
    )
    title = "NarutoAR - Detector 0.1.3"
    fullscreen = False
    viewport = (1280, 720)
    note, guide, stable = "", None, Stabilizer()
    stats = dict(events=0, fps=0.0, memory=0)
    camera = Camera(args.camera)
    try:
        cv2.namedWindow(title, cv2.WINDOW_NORMAL | cv2.WINDOW_FREERATIO)
        cv2.resizeWindow(title, *viewport)
        maximize(title)
        tick, count = monotonic(), 0
        while True:
            frame, now, stats["camera"] = camera.read()
            det, speeds = model.predict(frame, cfg["conf"], cfg["iou"], cfg["size"])
            label = det.label if det else None
            if stable.update(label, now) is not None:
                stats["events"] += 1
            if guide and guide.start is not None and now >= guide.start:
                guide.update(label, now)
                if guide.start is None:
                    row = guide.rows[-1]
                    note = (
                        ("成功" if row["success"] else "失敗")
                        + " · "
                        + row["target"]
                        + " → "
                        + row["prediction"]
                    )
                    if guide.done:
                        print(guide.export(cfg))
            stats["times"] = [speeds[k] for k in ("preprocess", "inference", "postprocess")]
            stats["infer"] = 1000 / max(0.001, stats["times"][1])
            count += 1
            elapsed = monotonic() - tick
            if elapsed >= 1:
                stats["fps"], tick, count = count / elapsed, monotonic(), 0
                if cfg["device"] == "0":
                    stats["memory"] = round(torch.cuda.memory_reserved() / 2**20)
            rect = cv2.getWindowImageRect(title)
            if len(rect) == 4 and rect[2] >= 320 and rect[3] >= 240:
                viewport = rect[2:]
            cv2.imshow(title, render(frame, det, stable, guide, stats, cfg, note, now, viewport))
            key = cv2.waitKeyEx(1)
            if key == 27 or cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
                break
            if key < 0:
                continue
            char = chr(key).lower() if key < 128 else ""
            if key == 0x7A0000 or char == "f":
                fullscreen = not fullscreen
                mode = cv2.WINDOW_FULLSCREEN if fullscreen else cv2.WINDOW_NORMAL
                cv2.setWindowProperty(title, cv2.WND_PROP_FULLSCREEN, mode)
                if not fullscreen:
                    maximize(title)
            elif key == 0x700000 or char == "d":
                cfg["debug"] = not cfg["debug"]
            elif char == "b":
                cfg["boxes"] = not cfg["boxes"]
            elif char == "m":
                cfg["mirror"] = not cfg["mirror"]
            elif char == "g":
                if guide and guide.rows and not guide.done:
                    print(guide.export(cfg))
                guide = None if guide else Guide(args.repeats, args.timeout)
                note = ""
            elif guide:
                if char == " ":
                    guide.begin(monotonic())
            elif char and char in "+=-[]ilr":
                if char in "+=-":
                    cfg["conf"] = round(
                        min(0.95, max(0.05, cfg["conf"] + (-0.05 if char == "-" else 0.05))), 2
                    )
                elif char in "[]":
                    cfg["iou"] = round(
                        min(0.95, max(0.05, cfg["iou"] + (-0.05 if char == "[" else 0.05))), 2
                    )
                elif char == "i":
                    sizes = (320, 480, 640, 800)
                    cfg["size"] = sizes[(sizes.index(cfg["size"]) + 1) % len(sizes)]
                elif char == "l":
                    path = choose()
                    if path:
                        try:
                            model = Detector(path, cfg["device"])
                            cfg["model"] = str(model.path)
                            note = "模型已載入"
                        except Exception as exc:
                            print(exc)
                            note = "載入失敗，保留原模型"
                stable, stats["events"] = Stabilizer(), 0
    finally:
        camera.close()
        cv2.destroyAllWindows()
        if guide and guide.rows and not guide.done:
            print(guide.export(cfg))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--device", choices=["0", "cpu"], default="0")
    parser.add_argument("--conf", type=float, default=0.6)
    parser.add_argument("--iou", type=float, default=0.5)
    parser.add_argument("--size", type=int, default=640, choices=[320, 480, 640, 800])
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=4.0)
    args = parser.parse_args()
    if not (
        0.05 <= args.conf <= 0.95
        and 0.05 <= args.iou <= 0.95
        and 1 <= args.repeats <= 100
        and 1 <= args.timeout <= 60
    ):
        parser.error("門檻 0.05–0.95，次數 1–100，時限 1–60 秒")
    enable_dpi()
    path = args.model or choose()
    if not path:
        return
    import torch

    if args.device == "0" and not torch.cuda.is_available():
        parser.error("CUDA 無法使用，如需使用 CPU 請指定 --device cpu")
    try:
        run(args, Detector(path, args.device))
    except (ValueError, RuntimeError, OSError, cv2.error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

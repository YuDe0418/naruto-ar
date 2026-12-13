"""Local captures and inexpensive process/adapter telemetry."""

from datetime import datetime
from time import monotonic, process_time
import shutil
import subprocess
import cv2
from ar.models import CACHE
from .scene import SIZE


class Monitor:
    def __init__(self, adapter):
        self.last = monotonic()
        self.cpu = process_time()
        self.status = "CPU  …    GPU  —    VRAM  —"
        self.tool = shutil.which("nvidia-smi") if "NVIDIA" in adapter.upper() else None
        self.adapter = adapter
        self.query = None
        self.gpu = "GPU  —    VRAM  —"

    def update(self):
        now = monotonic()
        if now - self.last < 1.0:
            return
        cpu = process_time()
        usage = (cpu - self.cpu) / (now - self.last)
        self.last, self.cpu = now, cpu
        if self.query and self.query.poll() is not None:
            lines = self.query.communicate()[0].splitlines()
            self.query = None
            for row in lines:
                parts = row.split(", ")
                if len(parts) == 3 and parts[0] in self.adapter:
                    self.gpu = f"GPU  {parts[1]}%    VRAM  {parts[2]} MB"
        if self.tool and self.query is None:
            try:
                self.query = subprocess.Popen(
                    [
                        self.tool,
                        "--query-gpu=name,utilization.gpu,memory.used",
                        "--format=csv,noheader,nounits",
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except OSError:
                self.tool = None
        self.status = f"CPU  {usage:.2f} cores    {self.gpu}"

    def close(self):
        if self.query:
            self.query.kill()
            self.query.communicate()


class Capture:
    def __init__(self):
        self.writer = None
        self.folder = CACHE / "vfx" / "captures"

    def path(self, suffix):
        self.folder.mkdir(parents=True, exist_ok=True)
        return self.folder / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + suffix)

    def snapshot(self, bgr):
        path = self.path(".png")
        if not cv2.imwrite(str(path), bgr):
            raise OSError("PNG write failed")
        return path.name

    def toggle(self):
        if self.writer:
            self.close()
            return self.file.name
        self.file = self.path(".mp4")
        self.writer = cv2.VideoWriter(str(self.file), cv2.VideoWriter_fourcc(*"mp4v"), 30, SIZE)
        if not self.writer.isOpened():
            self.close()
            raise OSError("MP4 writer unavailable")
        self.next = monotonic()
        return "REC  /  720p  30 fps"

    def write(self, bgr):
        if self.writer:
            now = monotonic()
            while self.next <= now:
                self.writer.write(bgr)
                self.next += 1 / 30

    def close(self):
        if self.writer:
            self.writer.release()
            self.writer = None

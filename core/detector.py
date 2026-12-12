from dataclasses import dataclass
from pathlib import Path

from core import check_names


@dataclass(frozen=True)
class Detection:
    label: int
    confidence: float
    box: tuple[int, int, int, int]


class Detector:
    """One user, highest-confidence pair of hands. Input is unmirrored BGR."""

    def __init__(self, path, device):
        from ultralytics import YOLO

        self.path = Path(path).resolve(strict=True)
        if self.path.suffix.lower() != ".pt":
            raise ValueError("請選擇本機 .pt 權重")
        self.model = YOLO(str(self.path))
        if self.model.task != "detect":
            raise ValueError("需要 YOLO 偵測模型")
        check_names(self.model.names)
        self.device = device

    def predict(self, frame, conf=0.6, iou=0.5, size=640):
        result = self.model.predict(
            frame, conf=conf, iou=iou, imgsz=size, device=self.device, verbose=False
        )[0]
        boxes = result.boxes
        if not len(boxes):
            return None, result.speed
        i = int(boxes.conf.argmax())
        return Detection(
            int(boxes.cls[i]), float(boxes.conf[i]), tuple(map(round, boxes.xyxy[i].tolist()))
        ), result.speed


class Stabilizer:
    """Use monotonic seconds. A brief dropout resets dwell but cannot retrigger."""

    def __init__(self, hold=0.4):
        self.hold = hold
        self.label = self.latched = None
        self.since = self.elapsed = 0.0

    def update(self, label, now):
        if label != self.label:
            self.since, self.label = now, label
        self.elapsed = now - self.since
        if self.elapsed + 1e-9 < self.hold:
            return None
        if label != self.latched:
            self.latched = label
            return label
        return None

    @property
    def stable(self):
        return self.label if self.elapsed + 1e-9 >= self.hold else None

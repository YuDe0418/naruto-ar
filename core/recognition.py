"""Shared decision rule for offline reports, standalone camera and the AR loop."""

import json
from hashlib import sha256
import numpy as np

from core import NAMES
from core.landmarks import HOME, CONFIG, UNKNOWN, features, mirror

MODELS = ("rf", "gb", "lr")
GAP = 0.30
MARGIN = 0.15


def probabilities(model, points):
    # Identical horizontal reflections give the same pair of inputs in reverse order.
    x = np.stack([features(p) for p in points] + [features(mirror(p)) for p in points])
    a, b = np.split(model.predict_proba(x), 2)
    return (a + b) / 2


def decide(probs, classes, threshold, margin=MARGIN):
    winners = probs.argmax(axis=1)
    scores = probs.max(axis=1)
    runner_up = np.partition(probs, -2, axis=1)[:, -2]
    accept = (scores >= threshold) & ((scores - runner_up) >= margin)
    return np.where(accept, np.asarray(classes)[winners], UNKNOWN), scores


class Recognizer:
    """Load only the locally trained bundle. No alternate detector on failure."""

    def __init__(self, name="auto", directory=HOME):
        import joblib
        import sklearn

        meta = json.loads((directory / "model.json").read_text(encoding="utf8"))
        if (
            meta["config"] != CONFIG
            or meta["classes"] != NAMES
            or meta["sklearn"] != sklearn.__version__
            or meta["margin"] != MARGIN
        ):
            raise ValueError("模型與特徵設定不符，請重新訓練")
        self.name = meta["selected"] if name == "auto" else name
        if self.name not in MODELS:
            raise ValueError("未知模型")
        model = directory / (self.name + ".joblib")
        info = meta["models"][self.name]
        if sha256(model.read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError("模型檔案校驗失敗")
        self.model = joblib.load(model)
        self.threshold = float(info["threshold"])
        if not 0 < self.threshold <= 1 or self.model.classes_.tolist() != [
            UNKNOWN,
            *range(len(NAMES)),
        ]:
            raise ValueError("模型類別或門檻錯誤")

    def predict(self, points):
        if points.shape != (2, 21, 3) or not np.isfinite(points).all():
            return None, 0.0
        probs = probabilities(self.model, [points])
        labels, scores = decide(probs, self.model.classes_, self.threshold)
        return (None if labels[0] == UNKNOWN else int(labels[0])), float(scores[0])


class SealDwell:
    """Bridge a short Unknown gap only when a fresh matching sample returns."""

    def __init__(self, hold=0.4, grace=0.23):
        self.latched = None
        self.hold, self.grace = hold, grace
        self.reset()

    def reset(self):
        self.last = self.label = self.missing = None
        self.elapsed = self.since = 0.0

    def update(self, label, now):
        if self.last is not None:
            if now <= self.last:
                return None
            if now - self.last > GAP:
                self.reset()
        self.last = now
        if label is None:
            if self.missing is None:
                self.missing = now
            if now - self.missing >= self.grace:
                self.label = None
                self.elapsed = 0.0
            if now - self.missing + 1e-9 >= self.hold:
                self.latched = None
            return None
        if self.label != label or (self.missing is not None and now - self.missing > self.grace):
            self.label = label
            self.since = now
        elif self.missing is not None:
            self.since += now - self.missing
        self.missing = None
        self.elapsed = now - self.since
        if self.elapsed + 1e-9 >= self.hold and label != self.latched:
            self.latched = label
            return label
        return None

    @property
    def stable(self):
        return self.label if self.missing is None and self.elapsed + 1e-9 >= self.hold else None

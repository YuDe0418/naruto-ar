"""Reproducible validation stress tests. Never open a camera or write frames."""

import json
from time import perf_counter, process_time
import cv2
import numpy as np

from tools.landmarks.replay import sequences, negative_events
from ar.tracking import Tracker
from core import ROOT
from core.landmarks import HOME, UNKNOWN, observe
from core.recognition import Recognizer
from tools.landmarks.train import report


def variations(image):
    yield "original", image
    yield "dim", cv2.convertScaleAbs(image, alpha=0.48)
    yield "bright", cv2.convertScaleAbs(image, alpha=1.35, beta=18)
    h, w = image.shape[:2]
    for name, angle, scale in [("far", 0, 0.72), ("near", 0, 1.14), ("tilted", 14, 1)]:
        yield (
            name,
            cv2.warpAffine(
                image,
                cv2.getRotationMatrix2D(
                    (w / 2, h / 2),
                    angle,
                    scale,
                ),
                (w, h),
                borderMode=cv2.BORDER_REPLICATE,
            ),
        )
    # Replace the outer background only. No ground-truth box enters inference.
    bg = image.copy()
    k = w // 5
    bg[:, :k] = 110
    bg[:, -k:] = 110
    yield "edges", bg


def check():
    tracker = Tracker()
    prior = HOME / "selection"
    classifier = Recognizer(
        directory=prior if "release" in json.loads((HOME / "model.json").read_text()) else HOME
    )
    measurements = {}
    with np.load(HOME / "data.npz") as d:
        selected = (d["split"] == "val") & np.char.startswith(
            d["source"], "tools/collector/dataset/"
        )
        sources = d["source"][selected]
        truth = d["label"][selected]
        stored = d["points"][selected]
    try:
        model = tracker.model("hand")
        for path, points in zip(sources, stored):
            image = cv2.imread(str(ROOT / path))
            for name, frame in variations(image):
                wall, cpu = perf_counter(), process_time()
                hand = observe(model, cv2.flip(frame, 1))
                label, _ = classifier.predict(hand.xyz)
                measurements.setdefault(name, []).append(
                    (
                        UNKNOWN if label is None else label,
                        len(hand.xyz) == 2,
                        1000 * (perf_counter() - wall),
                        1000 * (process_time() - cpu),
                    )
                )
                if name == "original":
                    assert label == classifier.predict(points)[0], path
    finally:
        tracker.close()
    output = {}
    for name, rows in measurements.items():
        pred, valid, ms, cpu = np.array(rows).T
        stats = report(truth, pred.astype(int), valid.astype(bool))
        stats.update(
            ms_p50=float(np.median(ms)),
            ms_p95=float(np.percentile(ms, 95)),
            cpu_ms_mean=float(cpu.mean()),
            sequences=sequences(truth, pred),
            negative_events=negative_events(truth, pred),
        )
        output[name] = stats
        print(
            name,
            round(stats["end_to_end"]["accuracy"], 3),
            stats["false_accepts"],
            round(stats["ms_p50"], 2),
            round(stats["ms_p95"], 2),
            [r["success"] for r in stats["sequences"].values()],
        )
    (HOME / "stress.json").write_text(json.dumps(output, indent=2))


if __name__ == "__main__":
    check()

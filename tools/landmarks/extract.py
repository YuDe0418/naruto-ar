"""Extract local Collector data. Never rewrite or repartition the originals."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter

import cv2
import numpy as np

from ar.tracking import Tracker
from core import ROOT, NAMES
from core.landmarks import CONFIG, HOME, UNKNOWN, features, observe

DATA = ROOT / "tools/collector/dataset"
SPLITS = ("train", "val", "test")
CLASSES = [*NAMES, "Unknown"]


def read_label(path):
    parts = path.read_text(encoding="utf-8-sig").split()
    if not parts:
        return UNKNOWN
    if len(parts) != 5 or int(parts[0]) not in range(len(NAMES)):
        raise ValueError(f"Invalid single-seal annotation {path}")
    x, y, w, h = map(float, parts[1:])
    if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
        raise ValueError(f"Invalid box {path}")
    return int(parts[0])


def sources(split, videos):
    images = DATA / "images" / split
    labels = DATA / "labels" / split
    for path in sorted(images.iterdir()):
        if path.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        y = read_label(labels / (path.stem + ".txt"))
        match = re.fullmatch(r"sv_([0-9]+)_([0-9-]+)_([a-f0-9]+)_[0-9]+", path.stem)
        if match and int(match[1]) != (13 if y == UNKNOWN else y):
            raise ValueError(f"Filename/label mismatch {path}")
        group = match[3] if match else path.stem
        yield path.relative_to(ROOT).as_posix(), group, y, cv2.imread(str(path))
    if videos:
        for path in sorted((videos / split).glob("*/*")):
            if path.suffix.lower() not in (".mp4", ".mov", ".avi", ".mkv", ".m4v"):
                continue
            name = path.parent.name
            y = UNKNOWN if name == "Unknown" else NAMES.index(name)
            with path.open("rb") as stream:
                import hashlib

                group = hashlib.file_digest(stream, "sha256").hexdigest()
            cap = cv2.VideoCapture(str(path))
            step = max(1, round(cap.get(cv2.CAP_PROP_FPS) / 3))
            i = 0
            try:
                while cap.grab():
                    if i % step == 0:
                        ok, frame = cap.retrieve()
                        yield (
                            f"{path.relative_to(videos).as_posix()}#{i}",
                            group,
                            y,
                            frame if ok else None,
                        )
                    i += 1
                if not i:
                    raise ValueError(f"Unreadable video {path}")
            finally:
                cap.release()


def export(videos=None):
    HOME.mkdir(parents=True, exist_ok=True)
    rows, points, signatures = [], [], []
    seen = {}
    augmented = []
    parents = []
    tracker = Tracker()
    try:
        model = tracker.model("hand")
        for split in SPLITS:
            count = 0
            for source, group, y, raw in sources(split, videos):
                reason = "decode_error"
                coords = np.full((2, 21, 3), np.nan, np.float32)
                retry = False
                n = 0
                start = perf_counter()
                if raw is not None:
                    thumb = cv2.resize(
                        cv2.cvtColor(raw, cv2.COLOR_BGR2GRAY),
                        (64, 36),
                        interpolation=cv2.INTER_AREA,
                    )
                    digest = sha256(thumb).hexdigest()
                    for key in (group, digest):
                        if seen.setdefault(key, split) != split:
                            raise ValueError(f"Cross-split group or duplicate: {source}")
                    signatures.append((split, source, thumb))
                    hands = observe(model, cv2.flip(raw, 1))
                    n = len(hands.xyz)
                    retry = hands.retry
                    reason = ("no_hand", "one_hand", "ok")[n]
                    coords[:n] = hands.xyz
                ms = round(1000 * (perf_counter() - start), 2)
                rows.append(
                    dict(
                        source=source,
                        split=split,
                        group=group,
                        label=y,
                        name=CLASSES[y],
                        hands=n,
                        reason=reason,
                        recovered=retry,
                        ms=ms,
                    )
                )
                if split == "train" and raw is not None:
                    # One training-only exposure/roll variation per frame. Re-run the
                    # real landmark pipeline to learn its noise, not only ideal rotations.
                    h, w = raw.shape[:2]
                    angle = 12 if count % 2 else -12
                    transformed = cv2.warpAffine(
                        raw,
                        cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1),
                        (w, h),
                        borderMode=cv2.BORDER_REPLICATE,
                    )
                    transformed = cv2.convertScaleAbs(
                        transformed, alpha=0.70 if count % 4 < 2 else 1.20
                    )
                    extra = observe(model, cv2.flip(transformed, 1))
                    if len(extra.xyz) == 2:
                        augmented.append(extra.xyz)
                        parents.append(len(rows) - 1)
                points.append(coords)
                count += 1
            print(split, count, flush=True)
    finally:
        tracker.close()
    # Check across splits only. Stop before training on near-identical captures.
    previous = []
    for split in SPLITS:
        current = [x for x in signatures if x[0] == split]
        if previous and current:
            a, b = [
                np.stack([x[2].ravel() for x in group]).astype(np.float32)
                for group in (current, previous)
            ]
            distances, idx = cv2.batchDistance(a, b, cv2.CV_32F, normType=cv2.NORM_L1, K=1)
            for i in np.where(distances.ravel() / a.shape[1] < 1.5)[0]:
                raise ValueError(f"Near duplicate: {current[i][1]} and {previous[idx[i, 0]][1]}")
        previous.extend(current)
    with (HOME / "samples.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    stats = {}
    for name in CLASSES:
        items = [r for r in rows if r["name"] == name]
        stats[name] = {
            k: sum(r["reason"] == k for r in items)
            for k in ("ok", "no_hand", "one_hand", "decode_error")
        }
        stats[name]["pair_rate"] = stats[name]["ok"] / len(items) if items else None
    (HOME / "extraction.json").write_text(json.dumps(stats, indent=2))
    print({k: (v["ok"], v["one_hand"], v["no_hand"]) for k, v in stats.items()})
    vectors = [features(p) if r["hands"] == 2 else None for p, r in zip(points, rows)]
    size = next(len(x) for x in vectors if x is not None)
    np.savez_compressed(
        HOME / "data.npz",
        points=points,
        augmented=augmented,
        parents=np.asarray(parents, dtype=int),
        X=[np.full(size, np.nan, np.float32) if v is None else v for v in vectors],
        config=json.dumps(CONFIG),
        **{k: [r[k] for r in rows] for k in rows[0]},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--videos", type=Path, help="Optional root containing train/Rat/*.mp4 etc.")
    args = parser.parse_args()
    if args.videos and not args.videos.is_dir():
        parser.error("Missing videos directory")
    export(args.videos)

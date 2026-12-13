"""Single MediaPipe observation for both seals and AR palms. Input is mirrored BGR."""

from dataclasses import dataclass
import numpy as np
import cv2

from core import ROOT

HOME = ROOT / ".local/landmarks"
CONFIG = dict(
    version=2,
    crop_span=3.0,
    width=512,
    detection=0.34,
    presence=0.33,
    retry="horizontal",
    order="wrist-x",
    scale="mean palm",
    coordinates="height units",
)
UNKNOWN = -1
TIPS = [4, 8, 12, 16, 20]
PALM = [0, 5, 9, 13, 17]


@dataclass
class Observation:
    xyz: np.ndarray  # 0, 1 or 2 x 21 x XYZ. No synthetic points.
    sides: tuple
    retry: bool = False


def observe(model, frame):
    import mediapipe as mp

    h, w = frame.shape[:2]
    width = min(CONFIG["width"], w)
    rgb = cv2.cvtColor(cv2.resize(frame, (width, round(width * h / w))), cv2.COLOR_BGR2RGB)

    def detect(reverse, source=rgb, offset=(0, 0)):
        image = cv2.flip(source, 1) if reverse else source
        raw = model.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=image))
        hands, sides = [], []
        for pts, labels in zip(raw.hand_landmarks, raw.handedness):
            a = np.array([(p.x, p.y, p.z) for p in pts], np.float32)
            if a.shape != (21, 3) or not np.isfinite(a).all():
                continue
            side = labels[0].category_name
            if reverse:
                a[:, 0] = 1 - a[:, 0]
                side = "Left" if side == "Right" else "Right"
            if source is rgb:
                a[:, [0, 2]] *= w / h
            else:
                # Back-project the same single-hand fallback crop in training and live mode.
                a *= (source.shape[1], source.shape[0], source.shape[1])
                a[:, :2] += offset
                a /= rgb.shape[0]
            if np.linalg.norm(a[0] - a[9]) < 0.012:
                continue
            hands.append(a)
            sides.append(side)
        return Observation(np.asarray(hands, np.float32).reshape(-1, 21, 3), tuple(sides), reverse)

    first = detect(False)
    if len(first.xyz) == 2:
        return first
    second = detect(True)
    best = second if len(second.xyz) > len(first.xyz) else first
    if len(best.xyz) != 1:
        return best
    xy = best.xyz[0, :, :2] * rgb.shape[0]
    centre = xy.mean(axis=0)
    radius = CONFIG["crop_span"] * np.ptp(xy, axis=0).max() / 2
    x, y = np.maximum(centre - radius, 0).astype(int)
    right, bottom = (centre + radius).astype(int)
    crop = rgb[y:bottom, x:right]
    if min(crop.shape[:2]) >= 64 and crop.shape != rgb.shape:
        for reverse in (False, True):
            pair = detect(reverse, crop, (x, y))
            if len(pair.xyz) == 2:
                pair.retry = True
                return pair
    return best


def features(points):
    """Use one centre and scale. z is wrist-relative in MediaPipe, not inter-hand depth."""
    p = np.asarray(points, dtype=np.float32)
    if p.shape != (2, 21, 3) or not np.isfinite(p).all():
        raise ValueError("two complete hands required")
    p = p[np.lexsort((p[:, 0, 1], p[:, 0, 0]))].copy()
    p[:, :, :2] -= p[:, PALM, :2].mean(axis=(0, 1))
    p[:, :, 2] -= p[:, 0:1, 2].copy()
    span = np.linalg.norm(p[:, [5, 9, 17]] - p[:, [17, 0, 0]], axis=-1)
    scale = span.mean()
    if scale < 1e-6:
        raise ValueError("invalid palm scale")
    p /= scale
    joints = p[:, 1:].reshape(2, 5, 4, 3)
    v = np.diff(joints, axis=2)
    v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    bend = (v[:, :, :-1] * v[:, :, 1:]).sum(axis=-1)
    tips = p[:, TIPS]
    spread = np.linalg.norm(tips[:, :, None] - tips[:, None], axis=-1)
    i, j = np.triu_indices(5, 1)
    reach = np.linalg.norm(tips - p[:, 0:1], axis=-1)
    between = np.linalg.norm(tips[0, :, None, :2] - tips[1, None, :, :2], axis=-1)
    normal = np.cross(p[:, 5] - p[:, 0], p[:, 17] - p[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-6)
    return np.concatenate(
        [
            x.ravel()
            for x in (
                p,
                bend,
                spread[:, i, j],
                reach,
                between,
                normal,
                p[1, 0, :2] - p[0, 0, :2],
                span / scale,
            )
        ]
    ).astype(np.float32)


def mirror(points):
    flipped = points.copy()
    flipped[..., 0] *= -1
    return flipped

"""Geometry in mirrored camera coordinates. Image lengths are in frame heights."""

from dataclasses import dataclass
from math import atan2, hypot

import numpy as np


@dataclass(frozen=True)
class Eye:
    iris: tuple[float, float]
    radius: float
    center: tuple[float, float]
    width: float
    height: float
    roll: float
    blink: float

    @property
    def closed(self):
        ratio = self.height / self.width
        return ratio < 0.14 or (self.blink > 0.62 and ratio < 0.215)

    @property
    def open(self):
        return self.height / self.width > 0.176 and self.blink < 0.50


@dataclass(frozen=True)
class Face:
    eyes: tuple[Eye, Eye]
    cheeks: tuple[tuple[float, float], tuple[float, float]]
    width: float
    roll: float
    frontal: bool = True
    skull: tuple[float, float] | None = None
    radius: float = 0.0
    yaw: float = 0.0
    pitch: float = 0.0
    jaw: float = 0.0

    @property
    def wink(self):
        """Index of the eye to illuminate. A squint on both sides is not a wink."""
        if self.frontal:
            for i, eye in enumerate(self.eyes):
                other = self.eyes[1 - i]
                if (
                    eye.open
                    and other.closed
                    and (
                        other.blink - eye.blink > 0.32
                        or other.height / other.width < 0.64 * eye.height / eye.width
                    )
                ):
                    return i
        return None

    @property
    def center(self):
        a, b = self.cheeks
        return ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)

    def continuous(self, previous):
        return (
            previous is not None
            and 0.62 < self.width / previous.width < 1.6
            and hypot(self.center[0] - previous.center[0], self.center[1] - previous.center[1])
            < self.width * 0.48
        )


def extract_face(points, expressions, aspect, matrix=None):
    if len(points) < 478:
        return None
    xy = np.array([(p.x * aspect, p.y) for p in points])
    if not np.isfinite(xy).all():
        return None

    def uv(pos):
        return (float(pos[0] / aspect), float(pos[1]))

    # Order by screen position after the camera has been mirrored.
    eyes = []
    for start, end, top, bottom, iris, key in (
        (33, 133, 159, 145, 468, "eyeBlinkRight"),
        (362, 263, 386, 374, 473, "eyeBlinkLeft"),
    ):
        direction = xy[end] - xy[start]
        width = float(np.linalg.norm(direction))
        if width < 0.012:
            return None
        normal = np.array([-direction[1], direction[0]]) / width
        h = float(max(0.0, (xy[bottom] - xy[top]) @ normal))
        center = (xy[start] + xy[end]) * 0.5
        center = center + normal * ((0.5 * (xy[top] + xy[bottom]) - center) @ normal)
        radius = np.linalg.norm(xy[iris + 1 : iris + 5] - xy[iris], axis=1).mean()
        eyes.append(
            Eye(
                uv(xy[iris]),
                float(np.clip(radius, 0.15 * width, 0.265 * width)),
                uv(center),
                width,
                h,
                atan2(direction[1], direction[0]),
                expressions.get(key, 0.0),
            )
        )
    line = xy[263] - xy[33]
    roll = atan2(line[1], line[0])
    width = float(np.linalg.norm(xy[454] - xy[234]))
    # Centroids beneath the outer halves of the eyes, inside the face oval.
    cheeks = tuple(uv(xy[ids].mean(axis=0)) for ids in ([50, 123, 205], [280, 352, 425]))
    left, right = eyes[0].width, eyes[1].width
    if width < 0.08:
        return None
    frontal = (
        min(left, right) / max(left, right) > 0.62
        and abs(roll) < 0.64
        and all(0.01 < e.center[0] < 0.99 and 0.01 < e.center[1] < 0.99 for e in eyes)
    )
    # The temples sit near the skull pivot. Depth keeps the head size steady
    # during a turn even when projected temple spacing narrows.
    span = xy[454] - xy[234]
    depth = (points[454].z - points[234].z) * aspect
    head_width = hypot(width, depth)
    head_height = hypot(
        float(np.linalg.norm(xy[10] - xy[152])), (points[10].z - points[152].z) * aspect
    )
    if head_height < 0.06 or not np.isfinite(head_width + head_height):
        return None
    radius = max(0.94 * head_width, 0.765 * head_height)
    skull = (xy[234] + xy[454]) * 0.5 - np.array([-span[1], span[0]]) * (0.11 * head_width / width)
    yaw = pitch = 0.0
    if matrix is not None and np.isfinite(matrix).all():
        # Convert MediaPipe's up axis into screen-down coordinates.
        nx, ny, nz = matrix[:3, 2]
        yaw = float(np.clip(atan2(nx, nz), -0.98, 0.98))
        pitch = float(np.clip(atan2(-ny, hypot(nx, nz)) - 0.075, -0.66, 0.66))
    gap = float(np.linalg.norm(xy[13] - xy[14])) / head_height
    jaw = float(
        np.clip(max((gap - 0.015) * 6.3, (expressions.get("jawOpen", 0.0) - 0.04) * 1.9), 0.0, 1.0)
    )
    return Face(tuple(eyes), cheeks, width, roll, frontal, uv(skull), radius, yaw, pitch, jaw)

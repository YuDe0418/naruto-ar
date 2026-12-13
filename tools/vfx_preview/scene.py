"""Drive the live renderer with reproducible poses or real tracker results."""

from math import hypot, sin

import cv2
import numpy as np

from ar.casting import ARTS, Session, Spell, Target
from ar.face import Eye, Face

SIZE = (1280, 720)
MOMENTS = (2.1, 0.78, 1.46, 0.61, 1.85, 2.26, 2.68, 6.2)


def backgrounds():
    y, x = np.mgrid[:720, :1280].astype("float32")
    shade = 0.38 + 0.44 * np.exp(-(((x - 355) / 480) ** 2) - y / 650) + 0.17 * (y / 720)
    shade += 0.035 * (x % 170 < 3) + 0.09 * (y > 600)
    room = shade[:, :, None] * np.array([135, 103, 81])
    for left in [45, 195, 1040]:
        cv2.rectangle(room, (left, 60), (left + 122, 452), (144, 117, 87), -1)
        cv2.line(room, (left, 255), (left + 122, 255), (91, 82, 70), 6)
    return tuple(np.clip(room * gain, 0, 255).astype("uint8") for gain in (1, 0.32, 2.35))


def figure(x, y):
    """Synthetic subject and aligned face geometry, no camera or model needed."""
    a = np.zeros((720, 1280, 4), np.uint8)
    px, py = round(x * 1280), round(y * 720)

    def ellipse(dx, dy, w, h, color):
        cv2.ellipse(a, (px + dx, py + dy), (w, h), 0, 0, 360, (*color, 255), -1, cv2.LINE_AA)

    ellipse(0, 270, 124, 212, (32, 42, 63))
    ellipse(0, 182, 124, 98, (45, 62, 87))
    ellipse(0, 99, 53, 41, (22, 36, 57))
    ellipse(0, -6, 85, 105, (25, 31, 48))
    ellipse(0, 10, 73, 87, (201, 152, 120))
    ellipse(0, -54, 76, 40, (30, 39, 58))
    for dx in (-32, 32):
        ellipse(dx, 12, 20, 9, (232, 226, 211))
        ellipse(dx, 12, 9, 9, (48, 35, 34))
    ellipse(0, 52, 14, 4, (111, 62, 61))
    return a


def pose(x, y, age, wink):
    def eye(dx):
        pos = (x + dx / 1280, y + 12 / 720)
        shut = (wink and dx > 0) or (not wink and 4.1 < age < 4.22)
        return Eye(pos, 0.012, pos, 0.055, 0.002 if shut else 0.025, 0, float(shut))

    return Face(
        (eye(-32), eye(32)),
        ((x - 0.04, y + 0.06), (x + 0.04, y + 0.06)),
        0.20,
        0.08 * sin(age * 2),
        skull=(x, y),
        radius=0.17,
        yaw=0.35 * sin(age),
        jaw=0.36 * max(0, sin(age * 3)),
    )


class Stage:
    def __init__(self):
        self.rooms = backgrounds()
        self.state = Session()
        self.current = None
        self.cut = None
        self.pos = None
        self.background = None
        self.last = 0.0

    def hand(self, targets, t, simulated):
        """Use Session for fist debounce, tracking loss and launch, including replay."""
        s = self.state
        if not s.busy:
            return
        if s.anchor is None:
            # Allow a seek directly into flight. Require an open hand to start.
            s.started = None
        elif simulated and targets and s.need_sample(t):
            # A mouse click can intentionally jump further than a real hand.
            p = targets[0]
            if t == self.last or hypot(p.x - s.anchor.x, p.y - s.anchor.y) > 0.32:
                s.anchor = p
        s.track(targets, t)
        if s.anchor is not None:
            s.started = 0.0
            s.tick(t)

    def draw(
        self,
        renderer,
        spell,
        t,
        pos=None,
        room=0,
        variant=0,
        webcam=None,
        fist=False,
        lost=False,
        detection=None,
    ):
        s = self.state
        tracker = ARTS[spell].tracker if spell else ""
        x, y = pos or ((0.69, 0.61) if tracker == "hand" else (0.5, 0.30))
        head = (x, y) if tracker in ("eyes", "person") else (0.5, 0.30)
        bg = self.rooms[room]
        frame = webcam
        if frame is None:
            if head != self.pos or bg is not self.background:
                self.cut = figure(*head)
                self.pos, self.background = head, bg
                self.synthetic = bg.copy()
                cv2.copyTo(
                    cv2.cvtColor(self.cut, cv2.COLOR_RGBA2BGR), self.cut[:, :, 3], self.synthetic
                )
            frame = self.synthetic
        key = (spell, variant, room, webcam is not None)
        if self.current != key or t < self.last:
            s.stop()
            s.pose = s.pose_seen = None
            s.background = bg
            if spell == Spell.MOON:
                s.spell, s.started, s.lit_eye = spell, 0.0, 0
            elif spell:
                s.select(spell, 0.0)
                s.variant = variant
                s.started = 0.0
            self.current = key
        if tracker == "hand":
            if detection is None:
                tips = tuple(
                    (x + dx, y + dy)
                    for dx, dy in (
                        (-0.074, -0.05),
                        (-0.034, -0.163),
                        (0.005, -0.19),
                        (0.048, -0.155),
                        (0.073, -0.107),
                    )
                )
                targets = [
                    Target(
                        x,
                        y,
                        0.128,
                        closed=fist,
                        wrist=(x - 0.044, y + 0.108),
                        tips=tips,
                    )
                ]
            else:
                targets = detection[0]
            self.hand([] if lost else targets, t, detection is None)
        elif detection is not None:
            targets, mask = detection
            if tracker == "eyes":
                if targets:
                    s.pose = targets[0]
                    s.pose_seen = t
                    if spell == Spell.SUMMON and t >= 1.05 and s.leap_at is None:
                        s.leap_at = t
                if spell == Spell.MOON and t >= 3.0:
                    s.moon_since = 3.0
                    if mask is not None:
                        renderer.matte(s.generation, mask)
            elif tracker == "person" and targets and (s.anchor is None or spell == Spell.CLONE):
                s.anchor = targets[0]
                s.last_seen = t
                if spell == Spell.CLONE:
                    renderer.person(s.generation, t, mask)
            elif tracker == "face" and targets and (t < 0.55 or s.anchor is None):
                s.anchor = targets[0]
                s.last_seen = t
            if tracker != "eyes" and s.anchor is None:
                s.started = None
            else:
                s.started = 0.0
        elif tracker == "eyes":
            s.pose = pose(x, y, t, spell == Spell.MOON and t < 3.0)
            s.pose_seen = t
            if spell == Spell.SUMMON and t >= 1.05:
                s.leap_at = 1.05
            if spell == Spell.MOON and t >= 3.0:
                s.moon_since = 3.0
                renderer.matte(s.generation, self.cut[:, :, 3:])
        elif tracker == "person":
            s.anchor = Target(x, min(y + 0.665, 0.99), 0.8)
            s.last_seen = t
            if spell == Spell.CLONE:
                renderer.person(s.generation, t, self.cut)
        elif tracker == "face" and (t < 0.55 or s.anchor is None or t == self.last):
            s.anchor = Target(*(pos or (0.5, 0.372)), 0.2)
            s.last_seen = t
        self.last = t
        renderer.draw(SIZE, s, t, frame)

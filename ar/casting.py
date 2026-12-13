"""A cast owns its input until it ends. All times are monotonic seconds."""

from dataclasses import dataclass
from enum import IntEnum
from math import hypot, exp
from random import randrange


class Spell(IntEnum):
    CLONE = 1
    CHANGE = 2
    LIGHTNING = 3
    SUMMON = 4
    FIRE = 5
    PHOENIX = 6
    SPHERE = 7
    MOON = 8


LAUNCH = 3.0
IMPACT = 3.86
WINK_HOLD = 3.0
WINK_START = 0.18
WINK_GAP = 0.27


@dataclass(frozen=True)
class Art:
    name: str
    title: str
    hint: str
    tracker: str
    duration: float = 0.0


ARTS = {
    Spell.CLONE: Art("影分身之術", "影分身の術", "左右各兩個分身　持續 10 秒", "person", 10),
    Spell.CHANGE: Art("變身術", "変化の術", "以空景替換真人　持續 10 秒", "person", 10),
    Spell.LIGHTNING: Art("千鳥", "千鳥", "張開任一手掌　握拳解除", "hand"),
    Spell.SUMMON: Art("通靈之術", "口寄せの術", "雪豹或山鴞頭套　持續 10 秒", "eyes", 10),
    Spell.FIRE: Art("豪火球之術", "火遁・豪火球の術", "朝向鏡頭　從嘴部發射", "face", 3.25),
    Spell.PHOENIX: Art("鳳仙火之術", "火遁・鳳仙火の術", "朝向鏡頭　連發七顆火球", "face", 4.4),
    Spell.SPHERE: Art("螺旋丸", "螺旋丸", "張掌 3 秒射出　發射前握拳取消", "hand", 5.0),
    Spell.MOON: Art("無限月讀", "無限月読", "閉上單眼 3 秒　空白鍵解除", "eyes"),
}
WAIT = {
    "hand": "請張開任一手掌，讓手腕入鏡",
    "face": "請面向鏡頭，讓嘴部清楚入鏡",
    "person": "請站在鏡頭前，讓身體入鏡",
}


@dataclass(frozen=True)
class Target:
    x: float
    y: float
    size: float
    closed: bool = False
    wrist: tuple = (0.5, 0.7)
    side: str = ""
    opened: bool = True
    tips: tuple = ()


def follow(distance, dt):
    # Equivalent to the previous smoothing at 30 Hz, independent of input cadence.
    return 1.0 - exp(-max(0.0, dt) * (11.6 + min(65.0, distance * 275)))


class Session:
    def __init__(self):
        self.background = None
        self.capture_at = None
        self.generation = 0
        self.eyes_enabled = True
        self.armed = True
        self.pose = self.pose_seen = None
        self.note = ""
        self.until = 0.0
        self.stop()

    def info(self, message, now, seconds=3):
        self.note, self.until = message, now + seconds

    def stop(self):
        if (
            getattr(self, "spell", None) == Spell.MOON
            or getattr(self, "wink_since", None) is not None
        ):
            self.armed = False
        self.wink_since = self.lit_eye = self.moon_since = None
        self.moon_side = 1.0
        self.leap_at = None
        self.heading = 1.0
        self.spell = self.started = self.capture_at = self.anchor = None
        self.intro = 0.0
        self.last_seen = self.fist = None
        self.generation += 1

    @property
    def busy(self):
        return self.spell is not None or self.capture_at is not None

    @property
    def tracker(self):
        if self.capture_at is not None:
            return ""
        if self.spell == Spell.MOON and self.moon_since is not None:
            return "eclipse"
        if self.spell is None or self.spell == Spell.SUMMON:
            return "eyes" if self.eyes_enabled else ""
        return ARTS[self.spell].tracker

    def capture(self, now):
        if self.busy:
            return
        self.until = 0
        self.capture_at = now + 5

    def select(self, spell, now, intro=0.0):
        if self.busy:
            return False
        if spell == Spell.MOON:
            # A click only explains the gesture. It cannot bypass the three-second hold.
            self.info(
                "面向鏡頭，閉上單眼 3 秒　空白鍵解除"
                if self.eyes_enabled
                else "臉部追蹤無法使用",
                now,
                4,
            )
            return False
        self.wink_since = self.lit_eye = None
        if spell == Spell.CHANGE and self.background is None:
            self.info("先按 B 拍空景，倒數時請離開鏡頭", now, 5)
            return False
        self.until = 0
        self.generation += 1
        self.spell, self.requested = spell, now
        self.intro = intro
        self.variant = randrange(2)
        if spell == Spell.SUMMON:
            self.started = now
        return True

    def elapsed(self, now):
        return 0.0 if self.started is None else max(now - self.started, 0.0)

    def age(self, now):
        """Effect clock. Tracking, title and speech start during the spoken introduction."""
        if self.spell == Spell.MOON:
            if self.moon_since is not None:
                return WINK_HOLD + max(0.0, now - self.moon_since)
            return min(WINK_HOLD - 0.001, self.elapsed(now))
        return max(0.0, self.elapsed(now) - self.intro)

    def observe(self, face, now):
        """Require consecutive camera observations, not just a running UI clock."""
        last = self.pose_seen
        previous = self.pose
        if face is not None:
            self.pose, self.pose_seen = face, now
        if self.spell == Spell.SUMMON:
            if face and self.leap_at is None and 1.05 <= self.age(now) < 8.0:
                self.leap_at = self.age(now)
                # Moving across centre changes the landing spot, never the arc's direction.
                self.heading = -1.0 if face.cheeks[self.variant][0] < 0.5 else 1.0
            return
        if (
            self.moon_since is not None
            or self.capture_at is not None
            or self.spell not in (None, Spell.MOON)
        ):
            return
        if face is None:
            # Brief dropped detections may recover. No lock without live evidence.
            return
        if not self.armed:
            if all(eye.open for eye in face.eyes):
                self.armed = True
            return
        eye = face.wink
        if self.wink_since is not None and (
            eye != self.lit_eye
            or last is None
            or now - last > WINK_GAP
            or not face.continuous(previous)
        ):
            if self.spell == Spell.MOON:
                self.stop()
                self.armed = all(e.open for e in face.eyes)
                return
            self.wink_since = self.lit_eye = None
        if eye is None:
            return
        if self.wink_since is None:
            self.wink_since, self.lit_eye = now, eye
        held = now - self.wink_since
        if self.spell is None and held >= WINK_START:
            self.generation += 1
            self.spell = Spell.MOON
            self.started = self.wink_since
            self.until = 0.0
        if held >= WINK_HOLD:
            self.moon_since = now
            self.moon_side = 1.0 if face.center[0] <= 0.5 else -1.0
            self.armed = False

    def need_sample(self, now):
        if not self.tracker:
            return False
        if self.started is None:
            return True
        if self.tracker == "face":
            return self.age(now) < 0.55
        if self.spell == Spell.SPHERE:
            return self.age(now) < LAUNCH
        if self.spell == Spell.CHANGE:
            return False
        return True

    def track(self, targets, now):
        if not self.need_sample(now):
            return
        if self.tracker in ("eyes", "eclipse"):
            self.observe(targets[0] if targets else None, now)
            return
        prev = self.anchor
        if not targets:
            self.fist = None
            return
        if prev is None:
            choices = [p for p in targets if not p.closed and p.opened]
            if not choices:
                return
            p = max(choices, key=lambda a: a.size)
            self.started = now
        else:

            def distance(q):
                return hypot(q.x - prev.x, q.y - prev.y)

            p = min(targets, key=lambda q: distance(q) + 0.16 * (q.side != prev.side))
            if self.tracker == "hand" and (
                distance(p) > 0.32 or (prev.side and p.side != prev.side)
            ):
                self.fist = None
                return
            if p.closed and self.tracker == "hand":
                if self.fist is None or now - self.last_seen > 0.22:
                    self.fist = now
                elif now - self.fist >= 0.32:
                    self.stop()
                    return
            else:
                self.fist = None
            # Smooth small jitter, allow deliberate rapid motion.
            a = follow(distance(p), now - self.last_seen)
            scale = follow(0.0, now - self.last_seen)
            p = Target(
                prev.x + a * (p.x - prev.x),
                prev.y + a * (p.y - prev.y),
                prev.size + scale * (p.size - prev.size),
                p.closed,
                p.wrist,
                p.side,
                p.opened,
                p.tips,
            )
        self.anchor, self.last_seen = p, now

    def tick(self, now, frame=None):
        if self.capture_at is not None and now >= self.capture_at and frame is not None:
            self.background = frame.copy()
            self.stop()
            self.info("空景已就緒　可施放變身術", now)
        if (
            self.wink_since is not None
            and self.moon_since is None
            and now - self.pose_seen > WINK_GAP
        ):
            if self.spell == Spell.MOON:
                self.stop()
            else:
                self.wink_since = self.lit_eye = None
        if not self.spell or self.spell == Spell.MOON:
            return
        if self.started is None:
            if now - self.requested > 10:
                self.stop()
                self.info("未找到施放位置，請調整站位再試", now)
            return
        if (
            self.spell == Spell.SPHERE
            and self.age(now) >= LAUNCH
            and (self.last_seen < self.started + LAUNCH - 0.32 or self.anchor.closed)
        ):
            self.stop()
            self.info("發射前請保持張掌並留在畫面內", now)
            return
        duration = ARTS[self.spell].duration
        if duration and self.age(now) >= duration:
            self.stop()
        elif self.spell != Spell.SUMMON and self.need_sample(now) and now - self.last_seen > 1.25:
            self.stop()
            self.info("追蹤中斷，已解除忍術", now)

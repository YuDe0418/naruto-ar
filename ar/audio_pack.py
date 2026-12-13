"""Offline synthesized tracks shared by gameplay, audition and source audit."""

from io import BytesIO

import numpy as np
import pygame as pg

from ar.casting import ARTS, Spell
from ar.models import ASSETS

RATE = 24000
JAPANESE = ASSETS / "ja"
ROLES = {
    "voice": "日文語音",
    "effect": "施放音效",
    "loop": "持續音效",
    "launch": "發射與衝擊",
    "charge": "閉眼蓄力",
    "release": "解除音效",
}
HANDS = (Spell.LIGHTNING, Spell.SPHERE)


def roles_for(spell):
    extra = {
        Spell.MOON: ("charge",),
        Spell.SPHERE: ("loop", "launch"),
        Spell.LIGHTNING: ("loop",),
    }
    return ("voice", "effect", *extra.get(spell, ()), "release")


def _read(path):
    if path.suffix.lower() not in (".wav", ".mp3", ".ogg"):
        raise ValueError("請選擇 WAV、MP3 或 OGG 音檔")
    if path.stat().st_size > 12 * 1024 * 1024:
        raise ValueError("單段音訊上限為 12 MB")
    try:
        # Decode through SDL_mixer with the same format as the game. File-like
        # objects also handle Unicode paths on older Windows SDL builds.
        sound = pg.mixer.Sound(file=BytesIO(path.read_bytes()))
    except (pg.error, ValueError, TypeError) as exc:
        raise ValueError("無法解碼音訊，請改用 PCM WAV、MP3 或 OGG Vorbis") from exc
    if not 0.045 <= sound.get_length() <= 20:
        raise ValueError("請裁切為 0.045 至 20 秒的片段")
    return sound


def _loop(sound):
    # Crossfade tail into head once. The new seam follows consecutive samples.
    x = pg.sndarray.array(sound).astype(np.float32)
    n = min(int(0.027 * RATE), len(x) // 5)
    if n < 2:
        return sound
    fade = np.linspace(0.0, 1.0, n)[:, None]
    x[-n:] = x[-n:] * (1.0 - fade) + x[:n] * fade
    return pg.sndarray.make_sound(x[n:].astype(np.int16))


class AudioPack:
    """No scan of the user's recording library, even when a voice is missing."""

    def __init__(self, effects):
        self.stock = dict(effects)
        self.errors = {}
        for spell in Spell:
            try:
                voice = _read(JAPANESE / (spell.name.lower() + ".wav"))
                if np.max(np.abs(pg.sndarray.samples(voice).astype(np.int32))) < 32:
                    raise ValueError("語音接近無聲")
                self.stock[spell, "voice"] = voice
            except (OSError, ValueError) as exc:
                self.errors[spell, "voice"] = str(exc)

    def get(self, spell, role):
        return self.stock.get((spell, role))

    def label(self, spell, role):
        if (spell, role) not in self.stock:
            return "無法載入"
        return "日語合成" if role == "voice" else "合成音效"

    def report(self):
        for spell, art in ARTS.items():
            yield (
                art.name
                + "  "
                + "  ".join(f"{ROLES[r]}（{self.label(spell, r)}）" for r in roles_for(spell))
            )
        for (spell, role), err in self.errors.items():
            yield f"{ARTS[spell].name} {ROLES[role]}  {err}"

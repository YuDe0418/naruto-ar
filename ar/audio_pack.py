"""Per-spell local overrides, stored as PCM without modifying the source recording."""

from io import BytesIO
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from uuid import uuid4
import wave

import numpy as np
import pygame as pg

from ar.casting import ARTS, Spell
from ar.models import ASSETS, CACHE

RATE = 24000
ROOT = CACHE / "audio"
JAPANESE = ASSETS / "ja"
ROLES = {
    "voice": "日文語音",
    "mix": "語音含音效",
    "effect": "施放音效",
    "loop": "持續音效",
    "launch": "發射與衝擊",
    "charge": "閉眼蓄力",
    "release": "解除音效",
}
HANDS = (Spell.LIGHTNING, Spell.SPHERE)


def roles_for(spell):
    extra = {Spell.MOON: ("charge",), Spell.SPHERE: ("loop", "launch"), Spell.LIGHTNING: ("loop",)}
    return ("voice", "mix", "effect", *extra.get(spell, ()), "release")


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


def _samples(path, role):
    pcm = pg.sndarray.array(_read(path)).astype(np.float32)
    envelope = np.max(np.abs(pcm), axis=1)
    peak = envelope.max()
    if peak < 32:
        raise ValueError("音檔接近無聲，請確認內容")
    # Remove leading codec padding on calls, not intentional pauses inside a clip.
    if role in ("voice", "mix", "loop"):
        active = np.flatnonzero(envelope >= max(32, peak * 0.012))
        edge = int(RATE * 0.012)
        pcm = pcm[max(0, active[0] - edge) : active[-1] + edge]
    if len(pcm) < int(RATE * (0.14 if role == "loop" else 0.045)):
        raise ValueError("有效音訊太短，請選擇較長的片段")
    # Limit gain for quiet clips. Leave headroom for music and overlaid sounds.
    pcm *= min(4.0, 28500.0 / peak)
    return np.rint(pcm).astype("<i2")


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
    def __init__(self, effects, root=ROOT, japanese=JAPANESE):
        self.root = Path(root)
        self.stock = {}
        self.custom = {}
        self.errors = {}
        self.warnings = []
        for spell in Spell:
            try:
                self.stock[spell, "voice"] = _read(Path(japanese) / (spell.name.lower() + ".wav"))
            except (OSError, ValueError) as exc:
                self.warnings.append(f"{ARTS[spell].name} 缺少日語備援 ({exc})")
            self.stock[spell, "effect"] = effects[9 if spell in HANDS else spell]
            if spell == Spell.MOON:
                self.stock[spell, "effect"] = effects[11]
                self.stock[spell, "charge"] = effects[10]
            elif spell == Spell.SPHERE:
                self.stock[spell, "launch"] = effects[12]
            self.stock[spell, "release"] = effects[8]
            if spell in HANDS:
                self.stock[spell, "loop"] = _loop(effects[spell])
            for role in roles_for(spell):
                path = self.path(spell, role)
                if not path.is_file():
                    continue
                try:
                    self.custom[spell, role] = self._load(path, role)
                except (OSError, ValueError) as exc:
                    self.errors[spell, role] = str(exc)

    @staticmethod
    def _load(path, role):
        sound = _read(path)
        if np.max(np.abs(pg.sndarray.samples(sound).astype(np.int32))) < 32:
            raise ValueError("音檔接近無聲")
        return _loop(sound) if role == "loop" else sound

    def path(self, spell, role):
        if role not in roles_for(spell):
            raise ValueError("此招式沒有這個音軌")
        return self.root / spell.name.lower() / (role + ".wav")

    def get(self, spell, role):
        key = (spell, role)
        return self.custom.get(key, self.stock.get(key))

    def is_custom(self, spell, role):
        return (spell, role) in self.custom or (spell, role) in self.errors

    def label(self, spell, role):
        key = (spell, role)
        if role in ("voice", "effect") and (spell, "mix") in self.custom:
            return "混合軌優先"
        if key in self.custom:
            return "已匯入"
        if key in self.errors:
            return "損壞，已略過" if role == "mix" else "損壞，使用備援"
        if role == "mix":
            return "未匯入"
        if key not in self.stock:
            return "缺少音檔"
        return "日語合成" if role == "voice" else "合成音效"

    def report(self):
        for spell, art in ARTS.items():
            yield (
                art.name
                + "  "
                + "  ".join(f"{ROLES[r]}（{self.label(spell, r)}）" for r in roles_for(spell))
            )
        yield from self.warnings
        for (spell, role), err in self.errors.items():
            yield f"{ARTS[spell].name} {ROLES[role]}  {err}"

    def _backup(self, path):
        folder = self.root / "backups" / path.parent.name
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"{path.stem}-{uuid4().hex}.wav"

    def install(self, spell, role, source):
        dest = self.path(spell, role)
        source = Path(source)
        if dest.exists() and source.samefile(dest):
            raise ValueError("請選擇音訊庫外的原始檔案")
        pcm = _samples(source, role)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=dest.parent, suffix=".wav", delete=False) as out:
            tmp = Path(out.name)
        try:
            with wave.open(str(tmp), "wb") as writer:
                writer.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
                writer.writeframes(pcm.tobytes())
            candidate = self._load(tmp, role)
            if not dest.exists() or dest.read_bytes() != tmp.read_bytes():
                if dest.exists():
                    shutil.copy2(dest, self._backup(dest))
                tmp.replace(dest)
        finally:
            tmp.unlink(missing_ok=True)
        self.custom[spell, role] = candidate
        self.errors.pop((spell, role), None)

    def restore(self, spell, role):
        path = self.path(spell, role)
        if path.exists():
            path.replace(self._backup(path))
        self.custom.pop((spell, role), None)
        self.errors.pop((spell, role), None)

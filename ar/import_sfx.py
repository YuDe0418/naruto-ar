"""Offline cue sheet for the user's NarutoAR-SFX.zip. Keep recordings out of Git."""

import argparse
from hashlib import sha256
from io import BytesIO
import os
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import uuid4
import wave
from zipfile import ZipFile

import numpy as np
import pygame as pg

from ar.audio_pack import RATE, _loop, _read, roles_for
from ar.models import CACHE
from ar.casting import Spell


# Bind the edit points to the exact source recording, never to arbitrary ZIP contents.
DIGEST = "42feb723e6188dfa8721601291fc5e4fa27f1b6509f65d33c6d492e61f5bbbcf"
# Track, in, out, fade-out (seconds). Keep the original Rasengan shout and buildup together.
CUTS = {
    Spell.CLONE: (
        "01_kage_bunshin.mp3",
        [
            ("voice", 0.385, 1.782, 0.024),
            ("effect", 1.825, 3.58, 0.12),
            ("release", 1.875, 3.26, 0.24),
        ],
    ),
    Spell.LIGHTNING: (
        "02_chidori.mp3",
        [
            ("voice", 0.754, 1.437, 0.037),
            ("effect", 0.0, 0.742, 0.018),
            ("loop", 1.428, 3.198, 0.0),
            ("release", 3.14, 4.383, 0.085),
        ],
    ),
    Spell.FIRE: (
        "03_goukakyuu.mp3",
        [("voice", 2.395, 5.013, 0.036), ("effect", 5.013, 7.68, 0.41)],
    ),
    Spell.SPHERE: (
        "04_rasengan.mp3",
        [
            ("mix", 0.0, 2.337, 0.012),
            ("loop", 0.004, 0.501, 0.0),
            ("release", 0.932, 1.458, 0.12),
        ],
    ),
    Spell.SUMMON: (
        "05_kuchiyose.mp3",
        [("voice", 2.655, 4.228, 0.022), ("effect", 4.228, 7.135, 0.21)],
    ),
    Spell.CHANGE: (
        "06_henge_ALT_poof.mp3",
        [("effect", 0.069, 2.56, 0.32), ("release", 0.07, 1.52, 0.28)],
    ),
    Spell.PHOENIX: ("07_housenka_ALT_fireball.mp3", [("effect", 0.484, 0.813, 0.129)]),
}


ROOT = CACHE / "audio"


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


class RecordingArchive:
    """Legacy storage only. No playback path in the app or audition panel."""

    def __init__(self, root):
        self.root = Path(root)
        self.custom = {}
        self.errors = {}
        for spell in Spell:
            for role in (*roles_for(spell), "mix"):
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
        if role != "mix" and role not in roles_for(spell):
            raise ValueError("此招式沒有這個音軌")
        return self.root / spell.name.lower() / (role + ".wav")

    def get(self, spell, role):
        return self.custom.get((spell, role))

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


def segments(archive):
    """Only decode the seven known entries. No archive-supplied paths on disk."""
    with ZipFile(archive) as z:
        for spell, (name, cuts) in CUTS.items():
            sound = pg.mixer.Sound(file=BytesIO(z.read(name)))
            x = pg.sndarray.array(sound)
            for role, start, stop, tail in cuts:
                y = x[round(start * RATE) : round(stop * RATE)].astype(np.float32)
                if len(y) < (stop - start - 0.02) * RATE:
                    raise ValueError(f"解碼長度不符 {name}")
                if role != "loop":
                    n = int(0.007 * RATE)
                    y[:n] *= np.linspace(0.0, 1.0, n)[:, None]
                    n = round(tail * RATE)
                    y[-n:] *= np.linspace(1.0, 0.0, n)[:, None]
                yield spell, role, np.rint(y).astype("<i2")


def install(archive, root=ROOT):
    if archive.stat().st_size != 665402 or sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("與剪輯時的 NarutoAR-SFX.zip 不同，已停止封存")
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    try:
        pg.mixer.init(RATE, -16, 2, 512, allowedchanges=0)
        archive_tracks = RecordingArchive(root)
        clips = list(segments(archive))
        with TemporaryDirectory() as temp:
            path = Path(temp) / "segment.wav"
            for spell, role, x in clips:
                with wave.open(str(path), "wb") as out:
                    out.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
                    out.writeframes(x.tobytes())
                archive_tracks.install(spell, role, path)
                print(spell.name, role, round(archive_tracks.get(spell, role).get_length(), 3))
    finally:
        pg.mixer.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="僅封存舊版音效包，主程式不會播放這些錄音")
    parser.add_argument("archive", type=Path)
    install(parser.parse_args().archive)

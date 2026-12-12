"""Offline cue sheet for the user's NarutoAR-SFX.zip. Keep recordings out of Git."""

import argparse
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import wave
from zipfile import ZipFile

import numpy as np
import pygame as pg

from ar.audio import Audio
from ar.audio_pack import RATE, ROOT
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
        [("mix", 0.0, 2.337, 0.012), ("loop", 0.004, 0.501, 0.0), ("release", 0.932, 1.458, 0.12)],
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
        raise ValueError("與剪輯時的 NarutoAR-SFX.zip 不同，請改用音訊管理器匯入")
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    try:
        audio = Audio(preview=True, root=root)
        if not audio.channels:
            raise RuntimeError(audio.problem)
        clips = list(segments(archive))
        with TemporaryDirectory() as temp:
            path = Path(temp) / "segment.wav"
            for spell, role, x in clips:
                with wave.open(str(path), "wb") as out:
                    out.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
                    out.writeframes(x.tobytes())
                audio.pack.install(spell, role, path)
                print(spell.name, role, round(audio.pack.get(spell, role).get_length(), 3))
    finally:
        pg.mixer.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="離線匯入已核對剪輯點的 NarutoAR-SFX.zip")
    parser.add_argument("archive", type=Path)
    install(parser.parse_args().archive)

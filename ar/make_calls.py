"""Build the eight Japanese fallback calls offline. Not used by the launcher."""

import wave
import numpy as np

from ar.models import ASSETS

# Kana keeps fictional compound readings independent of the active dictionary.
READINGS = {
    "clone": ("カゲブンシンノジュツ！", 1.19, -3.0),
    "change": ("ヘンゲノジュツ！", 1.14, -2.5),
    "lightning": ("チドリ！", 0.92, -4.5),
    "summon": ("クチヨセノジュツ！", 1.14, -4.0),
    "fire": ("カトン、ゴーカキューノジュツ！", 1.26, -4.0),
    "phoenix": ("カトン、ホーセンカノジュツ！", 1.25, -4.0),
    "sphere": ("ラセンガン！", 0.99, -2.5),
    "moon": ("ムゲン、ツクヨミ！", 0.92, -5.5),
}


def build(only=None):
    import pyopenjtalk

    dest = ASSETS / "ja"
    dest.mkdir(exist_ok=True)
    for name, (reading, speed, pitch) in READINGS.items():
        if only and name != only:
            continue
        y, rate = pyopenjtalk.tts(reading, speed=speed, half_tone=pitch, use_vanilla=True)
        active = np.flatnonzero(np.abs(y) > 0.005 * np.max(np.abs(y)))
        y = y[max(0, active[0] - int(0.018 * rate)) : active[-1] + int(0.06 * rate)]
        y = np.tanh(y * (1.8 / np.max(np.abs(y))))
        # A short early reflection, kept quiet enough for intelligible consonants.
        distance = int(0.063 * rate)
        out = np.pad(y, (0, distance)) + 0.115 * np.pad(y, (distance, 0))
        samples = np.rint(out * (28000 / np.max(np.abs(out)))).astype("<i2")
        with wave.open(str(dest / (name + ".wav")), "wb") as f:
            f.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            f.writeframes(samples.tobytes())
        print(name, reading, round(len(out) / rate, 3), pyopenjtalk.g2p(reading, use_vanilla=True))


if __name__ == "__main__":
    build()

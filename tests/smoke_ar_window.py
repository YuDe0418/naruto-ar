"""Exercise SDL and the app loop without ever opening a camera or speaker."""

from pathlib import Path
import os
import ctypes
import sys
from threading import Condition
from time import monotonic
from unittest.mock import patch

os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main
from ar.casting import Spell
from ar.ui import FIRST, ROW, menu_position, zoom
import numpy as np
import pygame as pg


class FakeCamera:
    def __init__(self, index):
        self.ready = Condition()
        self.closed = False
        self.count = 0
        self.frame = np.zeros((720, 1280, 3), np.uint8)
        self.frame[40:340, 10:43, 2] = 210
        self.frame[270:550, 450:760, 1] = 120

    def close(self):
        self.closed = True

    @property
    def latest(self):
        self.count += 1
        n = self.count
        if n > 40:
            raise TimeoutError("Synthetic test event loop did not exit")
        keys = {
            4: pg.K_F1,
            6: pg.K_F11,
            9: pg.K_SPACE,
            10: pg.K_b,
            12: pg.K_SPACE,
            13: pg.K_F11,
            15: pg.K_h,
            17: pg.K_h,
            19: pg.K_m,
            22: pg.K_ESCAPE,
        }
        if n == 2:
            size = pg.display.get_window_size()
            sc = zoom(size)
            top, factor = menu_position(size[1], sc, main.Mode.DEMO)
            pos = round(148 * factor), round(top + (FIRST + 3.5 * ROW) * factor)
            pg.event.post(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=pos))
        if n in keys:
            pg.event.post(pg.event.Event(pg.KEYDOWN, key=keys[n]))
        return self.frame, monotonic(), 30.0

    @latest.setter
    def latest(self, _):
        pass


seen = []
draw = main.draw_ui
mode = pg.display.set_mode


def check(renderer, state, now, hover, audio, hidden, debug, entered):
    seen.append(
        (renderer.size, state.spell, state.capture_at is not None, hidden, bool(debug), audio.muted)
    )
    draw(renderer, state, now, hover, audio, hidden, debug, entered)
    assert renderer.ctx.error == "GL_NO_ERROR"
    if not state.busy:
        # A mirrored red patch in the upper right, beneath the camera controls.
        w, h = renderer.size
        # Read the default Windows framebuffer without selecting an FBO color attachment.
        rgb = (ctypes.c_ubyte * 4)()
        ctypes.windll.opengl32.glReadPixels(
            round(w * 0.98), round(h * 0.65), 1, 1, 0x1908, 0x1401, rgb
        )
        assert renderer.ctx.error == "GL_NO_ERROR"
        assert rgb[0] > 185 and rgb[2] < 10, (renderer.size, rgb)


def hidden_mode(size, flags):
    return mode(size, flags | pg.HIDDEN)


def test_lunar_window():
    """Optional local face pair exercises the real asynchronous pipeline."""
    from smoke_ar_effects import frames

    neutral, wink = frames()
    sequence = []
    start = monotonic()

    class PortraitCamera(FakeCamera):
        @FakeCamera.latest.getter
        def latest(self):
            if monotonic() - start > 14:
                raise TimeoutError(f"Face capture failed to complete: {sequence}")
            # A real camera is flipped by main before inference.
            frame = neutral if "locked" in sequence else wink
            return frame[:, ::-1].copy(), monotonic(), 30.0

    def monitor(renderer, state, now, hover, audio, hidden, debug, entered):
        draw(renderer, state, now, hover, audio, hidden, debug, entered)
        assert renderer.ctx.error == "GL_NO_ERROR"
        if state.spell == Spell.MOON:
            if state.moon_since is None:
                if not sequence:
                    sequence.append("holding")
                assert state.lit_eye == 0 and not audio.launched
            elif "locked" not in sequence:
                assert state.moon_since - state.started >= 3.0 and audio.launched
                sequence.append("locked")
            elif (
                renderer.mask_generation == state.generation
                and all(e.open for e in state.pose.eyes)
                and now - state.moon_since > 0.45
            ):
                sequence.append("both eyes + mask")
                pg.event.post(pg.event.Event(pg.KEYDOWN, key=pg.K_SPACE))
        elif "locked" in sequence:
            sequence.append("stopped")
            pg.event.post(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))

    with (
        patch.object(main, "Camera", PortraitCamera),
        patch.object(main, "draw_ui", monitor),
        patch.object(pg.display, "set_mode", hidden_mode),
    ):
        main.run(windowed=True, mute=True, mode=main.Mode.DEMO)
    assert sequence == ["holding", "locked", "both eyes + mask", "stopped"], sequence
    print("Synthetic camera", sequence)


if __name__ == "__main__":
    with (
        patch.object(main, "Camera", FakeCamera),
        patch.object(main, "draw_ui", check),
        patch.object(pg.display, "set_mode", hidden_mode),
    ):
        main.run(windowed=True, mute=True, mode=main.Mode.DEMO)
    sizes = list(dict.fromkeys(s[0] for s in seen))
    print(len(seen), "frames", sizes)
    assert len(sizes) == 2 and seen[-1][0] == sizes[0]
    assert any(s[1] == Spell.SUMMON for s in seen)
    assert all(any(s[i] for s in seen) for i in (2, 3, 4))
    assert not seen[-1][-1]
    from ar.models import CACHE

    if (CACHE / "test-portrait.png").is_file():
        test_lunar_window()
    print("OK")

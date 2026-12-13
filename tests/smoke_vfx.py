"""Exercise the preview, recording and live compositor with synthetic input only."""

import os
import sys
from pathlib import Path
from time import perf_counter

os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np
import pygame as pg
import moderngl as gl
from ar.models import CACHE
from ar.render import Renderer
from ar.casting import IMPACT, LAUNCH, Session, Spell, Target
from tools.vfx_preview.__main__ import Desk
from tools.vfx_preview.scene import SIZE, MOMENTS, Stage
from tools.vfx_preview.controls import panel, WINDOW
from tools.vfx_preview.monitor import Monitor


def check_fidelity(r, fb):
    """Drop two tiers under simulated load without blurring a one-pixel pattern."""
    state = Session()
    state.select(Spell.LIGHTNING, 0)
    state.track([Target(0.83, 0.53, 0.07)], 0.0)
    test = np.zeros((720, 1280, 3), np.uint8)
    test[:, ::2] = 155
    r.quality.set("high")
    for level in ("high", "medium", "low"):
        r.draw(SIZE, state, 0.02, test)
        assert r.quality.level == level
        assert r.fx.size == r.quality.size(SIZE)
        assert r.tex["camera"].size == SIZE and r.ctx.fbo is fb
        pixels = np.frombuffer(fb.read(viewport=(410, 320, 64, 64)), np.uint8).reshape(64, 64, 3)
        assert pixels[:, ::2].min() > 152 and pixels[:, 1::2].max() < 3
        for _ in range(26):
            r.quality.sample(0.05, True)
    state.stop()
    r.draw(SIZE, state, 1.0)
    assert not r.trail.samples
    assert r.ctx.error == "GL_NO_ERROR"
    r.quality.set("medium")


def check_lightning(r, fb):
    """A leader must grow, survive tier changes, and replay identically after seeking."""
    stage = Stage()
    frame = np.zeros((720, 1280, 3), np.uint8)

    def capture(t, **options):
        stage.draw(r, Spell.LIGHTNING, t, (0.5, 0.5), webcam=frame, **options)
        assert r.ctx.fbo is fb and r.ctx.error == "GL_NO_ERROR"
        return np.frombuffer(fb.read(), np.uint8).reshape(720, 1280, 3)

    y, x = np.ogrid[:720, :1280]
    far = np.hypot(y - 360, x - 640) > 170
    for level in ("low", "high", "medium"):
        r.quality.set(level)
        early = capture(0.017)
        peak = capture(0.104)
        assert np.count_nonzero(peak[far, 2] > 210) > np.count_nonzero(early[far, 2] > 210) + 100
        after = capture(0.29)
        capture(3.70)
        assert np.array_equal(capture(0.29), after)
        assert np.array_equal(capture(0.104), peak)
        for i in range(11):
            final = capture(0.15 + i * 0.04, fist=True)
        assert not stage.state.busy and not final.any()
        assert not r.trail.samples


def check_effect_cues(r, fb):
    """Read actual RGB pixels at the seven audio cues, wavefront and lunar reveal."""
    stage = Stage()

    def sample(spell, t):
        stage.draw(r, spell, t)
        assert r.ctx.fbo is fb and r.ctx.error == "GL_NO_ERROR"
        return np.frombuffer(fb.read(), np.uint8).reshape(720, 1280, 3)[::-1]

    lanes = (
        (0.16, 0.31),
        (0.83, 0.34),
        (0.36, 0.72),
        (0.64, 0.18),
        (0.17, 0.67),
        (0.81, 0.68),
        (0.50, 0.52),
    )
    for level in ("low", "high", "medium"):
        r.quality.set(level)
        for i, (x, y) in enumerate(lanes):
            hit = sample(Spell.PHOENIX, 0.55 + i * 0.275 + 1.04)
            col, row = round(x * 1280), round(y * 720)
            assert hit[row - 7 : row + 7, col - 7 : col + 7, :2].mean() > 215

        # Charge beside the face, cross the centre, expand and dissipate.
        charge = sample(Spell.SPHERE, LAUNCH - 0.05)
        assert charge[350, 865, 2] > 190 and charge[350, 640, 2] < 120
        flight = sample(Spell.SPHERE, IMPACT - 0.22)
        assert flight[324:376, 614:666, 2].mean() > 180
        front = sample(Spell.SPHERE, IMPACT + 0.10)
        after = sample(Spell.SPHERE, IMPACT + 0.29)
        assert int(front[350, 865, 2]) - int(after[350, 865, 2]) > 90

        before = sample(Spell.MOON, 2.98)
        moon = sample(Spell.MOON, 3.7)
        assert moon[180:325, 875:1020, 0].mean() > before[180:325, 875:1020, 0].mean() + 60
        assert moon[234, 640, 1] > 65  # The subject stays in front of the sky.


def smoke():
    pg.display.init()
    pg.font.init()
    screen = pg.display.set_mode(WINDOW)
    ctx = gl.create_standalone_context()
    fb = ctx.simple_framebuffer(SIZE)
    fb.use()
    r = Renderer(ctx)
    desk = Desk()
    m = Monitor(ctx.info["GL_RENDERER"])
    folder = CACHE / "vfx" / "smoke"
    folder.mkdir(exist_ok=True, parents=True)
    desk.record.folder = folder
    try:
        check_fidelity(r, fb)
        check_lightning(r, fb)
        check_effect_cues(r, fb)
        clock = pg.time.Clock()
        desk.t = 2.41
        desk.action("shot", r)
        p = desk.frame(0, r, fb)
        buttons = panel(screen, p, desk, r, m, desk.record, clock)
        pg.image.save(screen, str(folder / "desk.png"))
        assert (folder / desk.note).is_file()
        for key in (
            Spell.LIGHTNING,
            "slow",
            "pause",
            "high",
            "low",
            "replay",
        ):
            area = next(rect for rect, k in buttons if k == key)
            desk.event(
                pg.event.Event(pg.MOUSEBUTTONDOWN, pos=area.center, button=1),
                buttons,
                r,
                1.0,
            )
            desk.frame(0.02, r, fb)
        assert desk.spell == Spell.LIGHTNING and desk.slow and not desk.paused
        assert r.fx.size == (640, 360) and r.tex["camera"].size == SIZE
        desk.action("medium", r)
        desk.action(Spell.SUMMON, r)
        desk.action("variant", r)
        desk.frame(0.02, r, fb)
        assert desk.stage.state.variant == 1
        desk.drag = "seek"
        desk.pointer((770, 605), r)
        desk.drag = None
        preview = desk.frame(0.02, r, fb)
        assert desk.paused and desk.t > 7
        assert pg.image.tobytes(preview, "RGB") == pg.image.tobytes(desk.frame(0.1, r, fb), "RGB")
        for spell in Spell:
            desk.action(spell, r)
            for room in (0, 1, 2):
                desk.room = room
                desk.t = MOMENTS[spell - 1]
                desk.frame(0.02, r, fb)
                assert ctx.error == "GL_NO_ERROR"
                assert r.fx.size == (960, 540)
        for spell in (Spell.LIGHTNING, Spell.SPHERE):
            for mode in ("lost", "fist"):
                desk.action(spell, r)
                for n in range(38):
                    x = 0.35 + 0.25 * np.sin(n / 3.0)
                    desk.stage.draw(
                        r,
                        spell,
                        n * 0.05,
                        (x, 0.6),
                        lost=mode == "lost" and n > 8,
                        fist=mode == "fist" and n > 8,
                    )
                    if n == 10:
                        assert desk.stage.state.busy
                assert not desk.stage.state.busy
            desk.action(spell, r)
            for t in (0.0, 0.12, 0.24, 0.33, 0.49):
                desk.stage.draw(r, spell, t, lost=0.12 < t < 0.33)
            assert desk.stage.state.busy and desk.stage.state.last_seen == 0.49
        desk.stage.draw(r, Spell.SPHERE, 2.98, (0.4, 0.53))
        before = desk.stage.state.anchor
        desk.stage.draw(r, Spell.SPHERE, 3.01, (0.8, 0.4), fist=True)
        assert desk.stage.state.anchor == before and desk.stage.state.busy
        desk.action(Spell.SPHERE, r)
        for n in range(4):
            desk.t = 2.0
            desk.frame(0.02, r, fb)
        for record in (False, True):
            if record:
                desk.action("record", r)
            start = perf_counter()
            for i in range(90):
                desk.frame(1 / 60, r, fb)
            print(
                "Recording",
                record,
                "readback frames/s",
                round(90 / (perf_counter() - start), 1),
            )
        desk.action("record", r)
        cap = cv2.VideoCapture(str(desk.record.file))
        assert cap.isOpened() and cap.get(cv2.CAP_PROP_FRAME_COUNT) > 2
        assert cap.read()[1].shape == (720, 1280, 3)
        cap.release()
        print("Verified preview, replay, loss, cancellation, three backgrounds, capture and MP4")
    finally:
        desk.close()
        m.close()
        r.close()
        fb.release()
        ctx.release()
        pg.quit()


if __name__ == "__main__":
    smoke()

"""Offline synthetic AR compositor test and contact sheet. Never opens a camera."""

from pathlib import Path
import sys
import os
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["MPLCONFIGDIR"] = str(Path(__file__).resolve().parents[1] / ".local/mpl")

import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw
from ar import __version__
from ar.casting import ARTS, Session, Spell, Target
from ar.models import CACHE
from ar.face import Eye, Face
from ar.render import Renderer
from ar.ui import draw_ui, font
from ar.tracking import Worker
from ar.audio import Audio
import pygame as pg


def lunar_session():
    def eye(x, h, blink):
        return Eye((x, 0.30), 0.012, (x, 0.30), 0.06, h, 0.0, blink)

    wink = Face(
        (eye(0.48, 0.02, 0.0), eye(0.52, 0.004, 0.95)), ((0.46, 0.35), (0.54, 0.35)), 0.22, 0.0
    )
    state = Session()
    for step in range(31):
        state.track([wink], step / 10)
    assert state.moon_since == 3.0
    return state


def synthetic():
    y, x = np.mgrid[:720, :1280]
    depth = np.maximum(0, y - 545) * 0.26
    base = np.clip(80 + 25 * np.sin(x * 0.009) + depth + (x % 234 < 3) * 20 + y * 0.03, 0, 190)
    room = np.stack((base * 0.72, base * 0.9, base), axis=-1).astype("uint8")
    figure = Image.new("RGBA", (1280, 720))
    d = ImageDraw.Draw(figure)
    d.ellipse((578, 150, 702, 304), fill="#af8362")
    d.rounded_rectangle((511, 300, 769, 814), radius=83, fill="#253346")
    d.line((522, 436, 754, 436), fill="#468391", width=20)
    cut = np.array(figure)
    frame = np.where(cut[:, :, 3:] > 0, cut[:, :, :3][:, :, ::-1], room)
    return room, frame, cut


def render(ctx, ui=True):
    CACHE.mkdir(parents=True, exist_ok=True)
    size = (960, 540)
    fb = ctx.simple_framebuffer(size)
    fb.use()
    renderer = Renderer(ctx)
    room, frame, cut = synthetic()
    session = Session()
    session.background = room
    audio = SimpleNamespace(muted=False, level=70)
    sheet = Image.new("RGB", (1316, 1712), "#19191d")
    pen = ImageDraw.Draw(sheet)
    pen.text((20, 10), "NarutoAR   /   卷軸與七種點選忍術", font=font(31), fill="#ffedcc")
    pen.text(
        (1295, 18),
        f"v{__version__}    ·    合成畫面測試",
        anchor="ra",
        font=font(19),
        fill="#d3bd98",
    )
    renderer.draw(size, session, 0.0, frame)
    base = np.frombuffer(fb.read(), np.uint8).reshape(540, 960, 3)[::-1]
    for i, (spell, age) in enumerate(
        [(None, 0), (1, 3), (2, 2.5), (3, 0.91), (4, 4), (5, 1.85), (6, 2.12), (7, 3.18)]
    ):
        session.stop()
        if spell:
            spell = Spell(spell)
            session.select(spell, 0)
            session.variant = 0
            a = {
                "person": Target(0.5, 1.0, 0.79),
                "face": Target(0.5, 0.375, 0.2),
                "hand": Target(0.66, 0.53, 0.14, wrist=(0.6, 0.61)),
            }
            if session.tracker in a:
                session.track([a[session.tracker]], 0.0)
            session.last_seen = age
            if spell == Spell.CLONE:
                renderer.person(session.generation, age, cut)
        renderer.draw(size, session, age, frame)
        if ui:
            draw_ui(renderer, session, age, Spell.SPHERE, audio, False, "", -2)
        img = Image.frombytes("RGB", size, fb.read(alignment=1)).transpose(
            Image.Transpose.FLIP_TOP_BOTTOM
        )
        if spell is None:
            img.save(CACHE / "preview.png")
        else:
            assert np.count_nonzero(np.asarray(img)[:, 300:720] != base[:, 300:720]) > 1000
        x, y = 12 + i % 2 * 652, 74 + i // 2 * 410
        sheet.paste(img.resize((640, 360)), (x, y))
        label = ARTS[spell].name if spell else "忍法帖"
        pen.text((x + 6, y + 365), label, font=font(21), fill="#ffedcc")
        if spell:
            pen.text(
                (x + 634, y + 369), ARTS[spell].hint, anchor="ra", font=font(16), fill="#d3bd98"
            )
        assert ctx.error == "GL_NO_ERROR"
    variants = Image.new("RGB", (960, 540))
    for i in range(4):
        session.stop()
        session.select(Spell.CHANGE if i % 2 == 0 else Spell.SUMMON, 0)
        if not i % 2:
            session.track([Target(0.5, 0.94, 0.87)], 0.0)
        session.variant = i // 2
        renderer.draw(size, session, 3.0)
        image = Image.frombytes("RGB", size, fb.read()).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        variants.paste(image.resize((480, 270)), (i % 2 * 480, i // 2 * 270))
    variants.save(CACHE / "variants.png")
    sheet.save(CACHE / "sheet.png")
    moon = lunar_session()
    renderer.matte(moon.generation, cut[:, :, 3:].copy())
    renderer.draw(size, moon, 3.8, frame)
    lunar = np.frombuffer(fb.read(), np.uint8).reshape(540, 960, 3)
    assert lunar[:, :, 0].mean() > lunar[:, :, 2].mean() and renderer.ctx.error == "GL_NO_ERROR"
    renderer.close()
    fb.release()


if __name__ == "__main__":
    ctx = gl.create_standalone_context()
    print(ctx.info["GL_RENDERER"])
    render(ctx)
    ctx.release()
    t = Worker()
    try:
        for i, k in enumerate(("face", "person", "hand", "eyes", "eclipse")):
            t.submit(k, np.zeros((360, 640, 3), np.uint8), i)
            item = t.results.get(timeout=25)
            assert not item.error, item.error
            assert item.generation == i and item.targets == [] and item.key == k
            if k == "eclipse":
                assert item.cutout.shape == (360, 640, 1) and item.picture.shape == (360, 640, 3)
            else:
                assert item.cutout is None
    finally:
        t.close()
    assert not t.thread.is_alive()
    audio = Audio(True)
    assert audio.channels
    assert all(audio.pack.get(spell, "voice") for spell in Spell)
    print("Eight voice tracks loaded")
    for k in Spell:
        s = Session()
        s.background = object()
        if k == Spell.MOON:
            s = lunar_session()
            audio.update(s, 3.1)
            assert audio.launched
            s.stop()
            audio.update(s, 7.0)
            continue
        s.select(k, 0.0)
        if s.tracker != "eyes":
            s.track([Target(0.5, 0.5, 0.2)], 0.0)
        audio.update(s, 0.1)
        audio.update(s, 2.2)
        s.stop()
        audio.update(s, 3.0)
    pg.quit()
    print("Offscreen rendering, blank-frame inference and dummy audio passed")

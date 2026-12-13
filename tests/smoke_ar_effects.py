"""Feed a two-frame synthetic face fixture through the real tracker and GPU.
No camera, speaker, network or training data. Fixture is optional and stays local.
"""

from dataclasses import replace
from math import sin, pi
from pathlib import Path
import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["MPLCONFIGDIR"] = str(Path(__file__).resolve().parents[1] / ".local/mpl")
os.environ["SDL_AUDIODRIVER"] = "dummy"
from types import SimpleNamespace
import cv2
import numpy as np
import moderngl as gl
from PIL import Image, ImageDraw

from ar import __version__
from ar.models import CACHE
from ar.practice import Practice, Mode, SEQUENCES
from ar.casting import Spell, Session, Target
from ar.tracking import Tracker
from ar.render import Renderer, pose_uniforms, project
from ar.ui import draw_ui, font, pill, zoom


def frames():
    path = CACHE / "test-portrait.png"
    if not path.is_file():
        raise FileNotFoundError("Supply .local/ar/test-portrait.png (synthetic open/wink pair)")
    pair = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    width = pair.shape[1] // 2
    for x in (0, width):
        image = cv2.resize(pair[:, x : x + width], (900, 900))
        left = cv2.resize(image[:, :180][:, ::-1], (350, 900))
        right = cv2.resize(image[:, -180:][:, ::-1], (350, 900))
        yield np.concatenate((left, image, right), axis=1)


def pose_input(neutral, t):
    # Drive the actual mask rig from deterministic head and expression cues.
    beat = max(0.0, t - 3.0)
    blink = abs(beat - 1.1) < 0.10
    eyes = tuple(replace(e, blink=1.0) if blink else e for e in neutral.eyes)
    return replace(
        neutral,
        eyes=eyes,
        yaw=0.69 * sin(beat * pi * 0.78),
        pitch=-0.21 * sin(beat * pi * 1.4),
        roll=0.134 * sin(beat * pi),
        jaw=max(0.0, sin(beat * 4.6)) ** 2,
    )


def motion_preview(folder, renderer, frame, wink, neutral, open_eye, mask, audio):
    """Record gameplay with a synthetic camera, simulated hand motion and no audio."""
    size = (1280, 720)
    fps = 24
    out = folder / "preview.mp4"
    movie = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    if not movie.isOpened():
        raise RuntimeError("OpenCV MP4 writer unavailable")
    surface = renderer.ctx.simple_framebuffer(size)
    surface.use()
    session = Practice(Mode.GUIDE)
    session.status = "模擬"
    timeline = (
        (Spell.SUMMON, 0, 6),
        (Spell.SUMMON, 1, 6),
        (Spell.SPHERE, 0, 5),
        (Spell.MOON, 0, 7),
    )
    sc = zoom(size)
    info = pill(sc, "合成人像　／　無聲測試")
    hand = Target(0.24, 0.64, 0.13, side="Left")
    try:
        for spell, variant, duration in timeline:
            session.reset()
            session.guide = spell
            lead = 4 if spell == Spell.SUMMON else 0
            session.mode = Mode.FREE if variant else Mode.GUIDE
            for step in range(-lead * fps, duration * fps):
                t = step / fps
                closed = spell == Spell.MOON and t < 3.12
                if step < 0:
                    sequence = SEQUENCES[spell]
                    idx = (step + lead * fps) * len(sequence) // (lead * fps)
                    session.seal(sequence[idx], 0.93, t, t, audio)
                    session.variant = variant
                if spell == Spell.SUMMON and step == 0:
                    assert session.spell == spell
                target = (
                    replace(hand, x=hand.x + 0.08 * sin(t * pi / 1.5))
                    if spell == Spell.SPHERE
                    else open_eye
                    if closed
                    else pose_input(neutral, t)
                    if spell == Spell.SUMMON
                    else neutral
                )
                if spell == Spell.SPHERE and not session.busy:
                    session.idle_sample([], [target], t)
                elif step >= 0:
                    session.track([target], t)
                session.tick(t)
                if spell == Spell.SPHERE and step >= fps:
                    assert session.auto_sphere and session.started == 0.0
                    assert session.need_sample(t) == (t < 3.0)
                if spell == Spell.MOON and step == 3 * fps:
                    assert session.moon_since == 3.0
                    renderer.matte(session.generation, mask)
                renderer.draw(size, session, t, wink if closed else frame)
                if spell in (Spell.SUMMON, Spell.SPHERE) or session.busy:
                    draw_ui(renderer, session, t, None, audio, False, "", -5)
                renderer.paste("tester", info, round((size[0] - info.width) / 2), round(27 * sc))
                pixels = np.frombuffer(surface.read(), np.uint8).reshape(size[1], size[0], 3)
                movie.write(cv2.cvtColor(pixels[::-1], cv2.COLOR_RGB2BGR))
    finally:
        movie.release()
        surface.release()
    video = cv2.VideoCapture(str(out))
    try:
        assert video.isOpened() and int(video.get(cv2.CAP_PROP_FRAME_COUNT)) == fps * 32
        for second in (1, 8, 12, 19, 24, 27, 31):
            video.set(cv2.CAP_PROP_POS_FRAMES, fps * second)
            ok, pic = video.read()
            assert ok and pic.shape == (720, 1280, 3) and pic.std() > 15.0
    finally:
        video.release()
    print("Verified 32-second silent video", out)


def preview():
    folder = CACHE / ("v" + __version__.replace(".", ""))
    folder.mkdir(exist_ok=True, parents=True)
    face, wink = frames()
    tracker = Tracker()
    ctx = gl.create_standalone_context()
    renderer = Renderer(ctx)
    fb = ctx.simple_framebuffer((1600, 900))
    fb.use()
    session = Session()
    audio = SimpleNamespace(muted=False, level=70, stamp=lambda _: None, intro=lambda _: 0.0)
    tiles = []

    def render(name, label, t, frame=face, ui=False):
        renderer.draw(fb.size, session, t, frame)
        if ui:
            draw_ui(renderer, session, t, Spell.MOON, audio, False, "", -5)
        image = Image.frombytes("RGB", fb.size, fb.read()).transpose(
            Image.Transpose.FLIP_TOP_BOTTOM
        )
        image.save(folder / (name + ".png"))
        if name == "moon2":
            x, y = session.pose.eyes[0].iris
            a, b = round(x * 1600), round(y * 900)
            image.crop((a - 84, b - 45, a + 84, b + 45)).resize(
                (672, 360), Image.Resampling.LANCZOS
            ).save(folder / "eye.png")
        if label:
            tiles.append((image.resize((512, 288), Image.Resampling.LANCZOS), label))
        assert ctx.error == "GL_NO_ERROR"

    def pose(frame, key="eyes"):
        for _ in range(6):
            result, mask = tracker.detect(key, frame)
        assert result
        return result[0], mask

    try:
        neutral, mask = pose(face, "eclipse")
        assert neutral.wink is None and mask.max() > 220 and mask.min() < 50
        session.track([neutral], 0.0)
        session = Practice(Mode.GUIDE)
        session.guide = Spell.SUMMON
        session.status = "模擬"
        for i, label in enumerate(SEQUENCES[Spell.SUMMON][:2]):
            for j in range(6):
                time = i * 0.65 + j * 0.1
                session.seal(label, 0.91, time, time, audio)
        render("guide", "引導模式　／　通靈之術", 1.68, ui=True)
        session.mode = Mode.FREE
        render("free", None, 1.24, ui=True)
        session.switch(Mode.DEMO, 2.0)
        render("menu", None, 5.0, ui=True)
        session = Session()
        for i in (0, 1):
            session.stop()
            session.select(Spell.SUMMON, 0.0)
            session.variant = i
            for j, t in enumerate((0.82, 1.48, 1.96, 4.22)):
                if j == 1:
                    session.track([neutral], 1.1)
                session.track([neutral], t)
                label = (
                    {1: "雪豹疾跑", 3: "通靈頭套　／　雪豹"}
                    if i == 0
                    else {2: "山鴞展翅", 3: "通靈頭套　／　山鴞"}
                ).get(j)
                render(f"pet{i}-{j}", label, t)
            _, companion, leap, visibility = pose_uniforms(session, 4.22, 16 / 9, (1.0, 1.0))
            assert leap >= 1.0 and visibility == 1.0
            assert companion[:2] == project(neutral.skull, 16 / 9, (1.0, 1.0))
            assert companion[3] == neutral.roll
            assert pose_uniforms(session, 4.8, 16 / 9, (1.0, 1.0))[-1] == 0.0
            for name, control in (("turn", 3.43), ("blink", 4.10)):
                session.track([pose_input(neutral, control)], 5.0)
                render(f"{name}{i}", None, 5.0)
        session = Practice(Mode.GUIDE)
        session.guide = Spell.SPHERE
        session.status = "模擬"
        render("sphere-guide", None, 0.0, ui=True)
        hand = Target(0.24, 0.64, 0.13, side="Left")
        for step in range(29):
            t = step / 10
            if session.busy:
                session.track([hand], t)
            else:
                session.idle_sample([], [hand], t)
            session.tick(t)
            if step == 10:
                assert session.auto_sphere and session.started == 0.0
                render("sphere-charge", None, t, ui=True)
        for j, (t, stage) in enumerate(
            ((2.9, "蓄力"), (3.44, "射向鏡頭"), (4.01, "衝擊波"), (4.27, None))
        ):
            session.track([hand], min(t, 2.99))
            session.tick(t)
            assert session.spell == Spell.SPHERE
            render(f"sphere{j}", ("螺旋丸　／　" + stage) if stage else None, t)
        session = Session()
        open_eye, _ = pose(wink)
        print("open eye", open_eye.wink)
        assert open_eye.wink == 0
        for step in range(31):
            t = step * 0.1
            session.track([open_eye], t)
            session.tick(t)
            if step == 19:
                assert session.spell == Spell.MOON and session.moon_since is None
                render("charge", "閉單眼蓄力", t, wink, True)
        assert session.moon_since == 3.0
        renderer.matte(session.generation, mask)
        for j, t in enumerate((3.46, 4.0, 6.75, 32.0)):
            session.track([neutral], t)
            session.tick(t)
            assert session.spell == Spell.MOON
            render(
                f"moon{j}",
                {1: "無限月讀　／　發動", 2: "血月與雲海", 3: "雙眼六芒星　／　持續中"}.get(j),
                t,
                ui=t <= 4.0,
            )
        session.stop()
        assert not session.busy
        reverse, _ = pose(cv2.flip(wink, 1))
        assert reverse.wink == 1
        sheet = Image.new("RGB", (1572, 80 + 332 * 4), "#141215")
        d = ImageDraw.Draw(sheet)
        d.text((14, 11), f"NarutoAR   /   v{__version__}", font=font(30), fill="#f0d9b4")
        d.text((1558, 19), "合成人像　·　離屏特效預覽", font=font(20), fill="#cdae84", anchor="ra")
        for i, (tile, label) in enumerate(tiles):
            x, y = 10 + i % 3 * 521, 67 + i // 3 * 332
            sheet.paste(tile, (x, y))
            d.text((x + 5, y + 293), label, font=font(18), fill="#f8e7cb")
        sheet.save(folder / "sheet.png")
        checks = Image.new("RGB", (1200, 675))
        for i, key in enumerate(
            ("free", "guide", "menu", "turn0", "pet0-3", "blink0", "turn1", "pet1-3", "blink1")
        ):
            with Image.open(folder / f"{key}.png") as tile:
                checks.paste(
                    tile.resize((400, 225), Image.Resampling.LANCZOS), (i % 3 * 400, i // 3 * 225)
                )
        checks.save(folder / "controls.png")
        if "--video" in sys.argv:
            motion_preview(folder, renderer, face, wink, neutral, open_eye, mask, audio)
        sheet.resize((1179, 1056), Image.Resampling.LANCZOS).save(folder / "overview.png")
        print(
            "Verified both iris positions, tracked compositing, masks and projectile previews",
            len(tiles),
        )
    finally:
        tracker.close()
        fb.release()
        renderer.close()
        ctx.release()


if __name__ == "__main__":
    preview()

"""Screen-space calligraphy, illustrated parchment and pointer hit testing."""

from functools import lru_cache
from math import ceil, sin, cos
import os
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from ar.casting import ARTS, WAIT, Spell
from ar.models import ASSETS
from ar.practice import Mode, SEQUENCES, SIGNS

INK = "#2b221d"
RED = "#aa301f"
GOLD = "#ebc283"
WHITE = "#fff3d7"
DARK = (17, 18, 21, 217)
BRUSH = ASSETS / "YujiBoku-Regular.ttf"
TEXT = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/msjhbd.ttc"
CONTROLS = (
    ("capture", 154),
    ("mute", 94),
    ("less", 43),
    ("volume", 64),
    ("more", 43),
    ("hide", 98),
    ("quit", 96),
)
BAR_WIDTH = sum(w for _, w in CONTROLS) + 16
MENU = (22, 46, 332, 808)
ROW = 66
FIRST = 161


@lru_cache(maxsize=28)
def font(size, brush=False):
    return ImageFont.truetype(str(BRUSH if brush else TEXT), size)


def blank(w, h):
    return Image.new("RGBA", (w, h))


def resized(im, scale):
    return im.resize((round(im.width * scale), round(im.height * scale)), Image.Resampling.LANCZOS)


def stroke(draw, x, y, w, h, color, rng):
    for i in range(75):
        v = rng.uniform(-0.5, 0.5)
        f = abs(v) * 2
        a = x + rng.uniform(0, 10 + f * 12)
        b = x + w - rng.uniform(0, 16 + f * 38)
        draw.line(
            [(a, y + h * v + 5), (x + w * 0.4, y + h * v), (b, y + h * v - 4)],
            fill=color,
            width=rng.randrange(1, 6),
        )
    for _ in range(24):
        a = x + w - rng.uniform(0, 48)
        b = y + rng.uniform(-h * 0.48, h * 0.48)
        r = rng.uniform(0.6, 2)
        draw.ellipse((a - r, b - r, a + r, b + r), fill=color)


def landscape(img):
    rng = random.Random(16)
    d = ImageDraw.Draw(img)
    d.ellipse((216, 642, 281, 707), fill="#c2744e")
    for i, c in enumerate(("#ccb78f", "#baa47e", "#847661", "#4a493e")):
        base = 700 + 17 * i
        y = 0
        pts = []
        for x in range(24, 309, 2):
            y = 0.92 * y + rng.gauss(0, 2.0)
            pts.append((x, base + 14 * sin(0.028 * x + i) + 7 * cos(0.06 * x - 2 * i) + y))
        d.polygon(pts + [(308, 779), (24, 779)], fill=c)
    for i in range(12):
        x = rng.randint(25, 305)
        y = rng.randint(733, 757)
        for j in range(6):
            v = j * 5
            d.polygon(
                [(x, y - 29 + v), (x - 2 - j, y - 19 + v), (x + j + 2, y - 20 + v)], fill="#454338"
            )
    for x, y in ((98, 703), (133, 686), (164, 696)):
        d.line(
            [(x - 8, y - 4), (x - 4, y - 3), (x, y), (x + 5, y - 6), (x + 10, y - 7)],
            fill=INK,
            width=2,
        )


@lru_cache(maxsize=1)
def paper(guided=False):
    im = blank(MENU[2], MENU[3])
    shadow = blank(*im.size)
    ImageDraw.Draw(shadow).rectangle((23, 25, 312, 788), fill=(0, 0, 0, 146))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(9)))
    rng = np.random.default_rng(98)
    x = np.arange(286)
    y = np.arange(750)[:, None]
    # A fibrous edge, soft stains and a fine inner border.
    tone = 5 * np.sin(x * 0.031) + 4 * np.cos(y * 0.024) + rng.normal(0, 5, (750, 286))
    tone -= np.exp(-np.minimum(x, 285 - x) * 0.1) * 52
    base = np.clip(tone[:, :, None] + [241, 223, 185], 0, 255).astype("uint8")
    im.paste(Image.fromarray(base), (23, 29))
    landscape(im)
    d = ImageDraw.Draw(im)
    for x in (30, 34, 297, 301):
        d.line([(x, 34), (x, 775)], fill="#9f7448")
    # Hand-bound rollers and brass fittings.
    for y in (24, 780):
        d.rounded_rectangle((0, y - 9, 331, y + 9), radius=4, fill="#29241f", outline="#100f0c")
        for j, shade in enumerate(
            ("#2d1914", "#70351f", "#a95331", "#87422a", "#5a281b", "#341c16")
        ):
            d.rectangle((19, y - 14 + j * 5, 312, y - 10 + j * 5), fill=shade)
        for x in (12, 302):
            d.rounded_rectangle(
                (x, y - 15, x + 17, y + 15), radius=3, fill="#26211d", outline="#130f0d"
            )
            for j in (1, 4, 13, 16):
                d.line((x + j, y - 12, x + j, y + 12), fill="#cc9856", width=1)
            d.line((x + 2, y - 7, x + 15, y - 7), fill="#645846", width=2)
        d.line((34, y - 6, 296, y - 6), fill="#d58751")
    d.ellipse((59, 52, 127, 120), fill="#bb422b")
    d.text((163, 84), "忍法帖", font=font(61, True), anchor="mm", fill=INK, stroke_width=1)
    d.rounded_rectangle((256, 64, 279, 108), radius=2, outline=RED, width=2)
    for i, ch in enumerate("八術"):
        d.text((268, 75 + 19 * i), ch, fill=RED, anchor="mm", font=font(17, True))
    d.text(
        (166, 136),
        "選擇忍術・依序結印" if guided else "點選施放・閉眼覺醒",
        fill="#714734",
        font=font(16),
        anchor="mm",
    )
    for x in (51, 246):
        d.line((x, 136, x + 35, 136), fill="#9a603c")
    return im


@lru_cache(maxsize=10)
def menu(scale, hover, guided=False):
    im = paper(guided).copy()
    d = ImageDraw.Draw(im)
    for i, (key, art) in enumerate(ARTS.items()):
        y = FIRST + ROW * i + ROW // 2
        on = hover == key
        if on:
            d.polygon([(52, y - 17), (260, y - 23), (274, y + 15), (51, y + 22)], fill=RED)
            stroke(d, 36, y, 260, 55, RED, random.Random(26))
        else:
            d.line((54, y - ROW // 2, 279, y - ROW // 2), fill="#bb9c73")
        x = 73
        d.polygon([(x, y - 19), (x + 19, y), (x, y + 19), (x - 19, y)], fill=WHITE if on else RED)
        d.text(
            (x, y - 1),
            "影変雷召炎鳳旋月"[i],
            font=font(21, True),
            anchor="mm",
            fill=RED if on else WHITE,
        )
        d.text((104, y - 2), art.name, font=font(29, True), anchor="lm", fill=WHITE if on else INK)
        if key == Spell.MOON:
            d.text((259, y), "自動", font=font(14), anchor="mm", fill=WHITE if on else RED)
        else:
            d.line([(267, y - 6), (273, y), (267, y + 6)], fill=WHITE if on else "#976441", width=2)
    return resized(im, scale)


def menu_position(height, sc, mode):
    factor = sc * 0.93 if mode else sc
    return (height - MENU[3] * factor + (82 * sc if mode else 0)) / 2, factor


def locate(size, pos, mode=None):
    sc = zoom(size)
    x, y = (pos[0] / sc, pos[1] / sc)
    if mode and 26 <= y <= 82:
        if 33 <= x < 303:
            return list(Mode)[int((x - 33) // 90)]
        if mode != Mode.DEMO and 308 <= x <= 476:
            return "model"
    top, factor = menu_position(size[1], sc, mode)
    row = int(((pos[1] - top) / factor - FIRST) // ROW)
    if (
        mode != Mode.FREE
        and 60 <= pos[0] / factor <= MENU[2] + MENU[0] - 36
        and 0 <= row < len(ARTS)
    ):
        return Spell(row + 1)
    left = size[0] / sc - 26 - BAR_WIDTH + 8
    if 26 < y < 82:
        for name, w in CONTROLS:
            if left <= x < left + w:
                return name if name != "volume" else None
            left += w
    return None


def zoom(size):
    return min(size[0] / 1120, size[1] / 900)


@lru_cache(maxsize=28)
def bar(sc, ready, muted, level, hover):
    im = blank(BAR_WIDTH, 56)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(
        (0, 0, im.width - 1, 55), radius=10, fill=DARK, outline=(207, 177, 124, 159)
    )
    x = 8
    names = (
        "重拍空景  B" if ready else "拍空景  B",
        "開聲  M" if muted else "靜音  M",
        "－",
        f"{level}%",
        "＋",
        "隱藏  H",
        "離開  Esc",
    )
    for (key, w), label in zip(CONTROLS, names):
        if key == hover:
            d.rounded_rectangle((x, 6, x + w, 50), radius=5, fill=RED)
        if key in ("mute", "less", "hide", "quit"):
            d.line((x, 16, x, 40), fill="#655847")
        d.text(
            (x + w / 2, 27),
            label,
            font=font(22 if key in ("less", "more") else 17),
            anchor="mm",
            fill=GOLD if key in ("capture", "volume") else WHITE,
        )
        x += w
    return resized(im, sc)


@lru_cache(maxsize=10)
def title(sc, spell):
    text = ARTS[spell].title
    im = blank(194, 136 + 78 * len(text))
    layer = blank(im.height, im.width)
    d = ImageDraw.Draw(layer)
    rng = random.Random(92)
    stroke(d, 28, 95, layer.width - 50, 108, (18, 16, 17, 215), rng)
    stroke(d, 0, 151, layer.width - 30, 7, RED, rng)
    im.alpha_composite(layer.transpose(Image.Transpose.ROTATE_270))
    d = ImageDraw.Draw(im)
    d.ellipse((43, 23, 154, 134), fill=RED)
    for i, ch in enumerate(text):
        d.text(
            (100 + rng.randint(-5, 4), 88 + i * 78),
            ch,
            font=font(83, True),
            anchor="mm",
            fill=WHITE,
            stroke_width=2,
            stroke_fill="#2c1b16",
        )
    d.rectangle((120, im.height - 83, 155, im.height - 47), fill=RED, outline=GOLD, width=2)
    d.text((138, im.height - 67), "術", font=font(28, True), anchor="mm", fill=WHITE)
    return resized(im, sc)


@lru_cache(maxsize=30)
def pill(sc, text, big=False):
    ft = font(28 if big else 17)
    w, h = ceil(ft.getlength(text)) + 48, 74 if big else 47
    im = blank(w, h)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=8, fill=DARK, outline=(207, 177, 124, 145))
    d.rectangle((9, 13, 12, h - 14), fill=RED)
    d.text((w / 2 + 3, h / 2 - 1), text, font=ft, fill=WHITE if big else GOLD, anchor="mm")
    return resized(im, sc)


@lru_cache(maxsize=32)
def countdown(sc, step, palm=False):
    im = blank(324, 71)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 323, 70), radius=9, fill=DARK, outline="#bd8852")
    d.text(
        (162, 24),
        ("保持手掌張開" if palm else "保持單眼閉合") + f"　{(30 - step) * 0.1:.1f} 秒",
        fill=WHITE,
        font=font(20),
        anchor="mm",
    )
    d.line((24, 50, 300, 50), fill="#443739", width=4)
    x = 24 + 276 * step / 30
    d.line((24, 50, x, 50), fill="#f64630", width=4)
    d.polygon([(x - 5, 50), (x, 45), (x + 5, 50), (x, 55)], fill=GOLD)
    return resized(im, sc)


@lru_cache(maxsize=36)
def mode_bar(sc, mode, model, status, hover):
    width = 450 if mode != Mode.DEMO else 282
    im = blank(width, 56)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, width - 1, 55), radius=9, fill=DARK, outline="#bd9b6a")
    for i, item in enumerate(Mode):
        x = 7 + i * 90
        if mode == item or hover == item:
            d.rounded_rectangle(
                (x, 6, x + 88, 49), radius=5, fill=RED if mode == item else "#604634"
            )
        d.text((x + 17, 28), str(i + 1), fill=GOLD, font=font(15), anchor="mm")
        d.text((x + 53, 27), item.value, font=font(22, True), fill=WHITE, anchor="mm")
    if mode != Mode.DEMO:
        d.line((282, 12, 282, 44), fill="#826247")
        color = "#f09e81" if status == "載入失敗" else GOLD if status == "載入中" else "#a8dfbd"
        d.ellipse((295, 23, 303, 31), fill=color)
        d.text(
            (312, 27),
            f"{model.upper()}  {status}",
            anchor="lm",
            font=font(16),
            fill=WHITE if hover == "model" else color,
        )
        d.text((427, 27), "L", anchor="mm", font=font(15), fill=GOLD)
    return resized(im, sc)


@lru_cache(maxsize=24)
def guide_card(sc, spell, step):
    from tools.detector.display import reference

    im = blank(292, 380)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 291, 379), radius=12, fill=DARK, outline=GOLD, width=2)
    d.rounded_rectangle((10, 10, 281, 369), radius=6, outline="#745336")
    d.text((146, 44), ARTS[spell].name, font=font(32, True), fill=WHITE, anchor="mm")
    seq = SEQUENCES.get(spell)
    d.line((29, 79, 262, 79), fill="#86644a")
    d.polygon([(136, 79), (146, 73), (156, 79), (146, 85)], fill=GOLD)
    if seq:
        label = seq[step]
        d.rounded_rectangle((34, 100, 257, 308), radius=7, fill="white")
        d.text((35, 337), f"第 {step + 1} 印", anchor="lm", font=font(19), fill=GOLD)
        d.text((255, 337), SIGNS[label], anchor="rm", font=font(36, True), fill=WHITE)
    else:
        moon = spell == Spell.MOON
        d.ellipse((73, 110, 219, 256), fill=RED if moon else "#305d7c", outline=GOLD, width=2)
        d.text((146, 182), "瞳" if moon else "掌", font=font(83, True), anchor="mm", fill=WHITE)
        d.text(
            (146, 295),
            "閉一隻眼" if moon else "張開任一手掌",
            font=font(27),
            anchor="mm",
            fill=WHITE,
        )
        d.text((146, 336), "保持 3 秒", font=font(19), anchor="mm", fill=GOLD)
    card = resized(im, sc)
    if seq:
        # Scale once at display resolution, then centre the different row heights.
        img = reference(label, round(205 * sc)).convert("L").convert("RGBA")
        origin = ((card.width - img.width) // 2, round(204.5 * sc - img.height / 2))
        card.alpha_composite(img, origin)
    return card


@lru_cache(maxsize=64)
def trail(sc, sequence, step, guided):
    n = len(sequence)
    w = max(268, 72 * n + 52)
    im = blank(w, 107)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, 106), radius=11, fill=DARK, outline="#a6845c")
    desc = f"結印進度    {step} / {n}" if guided else "已完成的印"
    d.text((w / 2, 22), desc, font=font(16), anchor="mm", fill=GOLD)
    for i, label in enumerate(sequence):
        x = w // 2 + (i - (n - 1) / 2) * 72
        if i:
            d.line((x - 44, 66, x - 29, 66), fill="#bd9464", width=2)
        r = 24
        on = i < step
        d.rounded_rectangle(
            (x - r, 66 - r, x + r, 66 + r),
            radius=4,
            fill=RED if on else "#2b2523",
            outline=GOLD if i == step or on else "#786250",
            width=2,
        )
        d.text(
            (x, 66),
            SIGNS[label],
            font=font(30 if label != 12 else 21, True),
            anchor="mm",
            fill=WHITE if on else GOLD if i == step else "#af9e8a",
        )
    return resized(im, sc)


@lru_cache(maxsize=40)
def stamp(sc, label):
    im = blank(118, 118)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((9, 9, 109, 109), radius=10, fill="#b3281b", outline="#ffdeb1", width=3)
    d.rounded_rectangle((15, 15, 103, 103), radius=6, outline="#ffcf96", width=2)
    d.text(
        (59, 57), SIGNS[label], anchor="mm", font=font(67 if label != 12 else 42, True), fill=WHITE
    )
    return resized(im.rotate(-9, resample=Image.Resampling.BICUBIC), sc)


def practice_ui(renderer, state, sc, now, hover, entered):
    w, h = renderer.size
    mode = getattr(state, "mode", None)
    if mode:
        tabs = mode_bar(
            sc,
            mode,
            state.model,
            state.status,
            hover if isinstance(hover, Mode) or hover == "model" else None,
        )
        renderer.paste("modes", tabs, 26 * sc, 26 * sc)
    if mode != Mode.FREE:
        pick = state.guide if mode == Mode.GUIDE else hover if isinstance(hover, Spell) else None
        top, factor = menu_position(h, sc, mode)
        m = menu(factor, pick, mode == Mode.GUIDE)
        renderer.paste("menu", m, MENU[0] * factor, top, 1.0, min(1.2, (now - entered) * 3.4))
    if mode == Mode.GUIDE:
        card = guide_card(sc, state.guide, state.progress)
        renderer.paste("ref", card, w - card.width - 38 * sc, (h - card.height) / 2)
    if mode in (Mode.FREE, Mode.GUIDE):
        seq = SEQUENCES.get(state.goal, ())
        if mode == Mode.FREE:
            seq = seq[: state.progress]
        if seq:
            steps = trail(sc, seq, state.progress, mode == Mode.GUIDE)
            renderer.paste("steps", steps, (w - steps.width) / 2, h - steps.height - 26 * sc)
        tip = ""
        if state.model_error and state.accepts_seals:
            tip = "辨識無法使用　L 切換模型　3 展示模式"
        elif now < state.until:
            tip = state.note
        elif hover == "model":
            tip = "切換手部分類器　LR ／ RF ／ GB　L"
        elif hover == "capture" or (state.goal == Spell.CHANGE and state.background is None):
            tip = "按 B 拍攝空景　倒數 5 秒時請離開畫面"
        elif state.accepts_seals and state.status == "載入中":
            tip = "正在載入結印模型…"
        elif state.progress:
            tip = f"空白鍵重置　{max(1, ceil(10 - now + state.advanced))} 秒後清除"
        elif mode == Mode.FREE:
            tip = "結印保持 0.4 秒　／　按 2 查看手勢　／　按 3 直接施放"
        elif seq:
            tip = "依序結印　每個印保持 0.4 秒"
        if tip:
            image = pill(sc, tip)
            renderer.paste("hint", image, (w - image.width) / 2, h - (192 if seq else 84) * sc)


def draw_ui(renderer, state, now, hover, audio, hidden, debug, entered):
    w, h = renderer.size
    sc = zoom(renderer.size)

    def show(text, big=False):
        im = pill(sc, text, big)
        renderer.paste("message", im, (w - im.width) / 2, h - im.height - 62 * sc)

    if not hidden:
        if state.capture_at is not None:
            seconds = ceil(state.capture_at - now)
            show(
                f"請離開畫面，保持鏡頭固定　 {seconds}　秒後拍空景"
                if seconds > 0
                else "正在擷取空景…",
                True,
            )
        elif state.spell:
            if state.started is None:
                show(WAIT[state.tracker] + "　 ·　空白鍵取消", True)
            else:
                age = state.elapsed(now)
                moon = state.spell == Spell.MOON
                if moon and state.moon_since is None:
                    meter = countdown(sc, min(29, int(age * 10)))
                    renderer.paste("hold", meter, (w - meter.width) / 2, h - 106 * sc)
                    age = -1.0
                elif moon:
                    age = now - state.moon_since
                    if age < 4.0:
                        im = pill(sc, "空白鍵解除")
                        renderer.paste("message", im, (w - im.width) / 2, h - 85 * sc)
                if 0.0 <= age < 2.2:
                    img = title(sc, state.spell)
                    renderer.paste(
                        "title",
                        img,
                        46 * sc if moon and state.moon_side > 0 else w - img.width - 46 * sc,
                        (h - img.height) / 2,
                        min(1.0, (2.2 - age) * 2.2),
                        min(1.2, age * 2.4),
                    )
                if (
                    state.spell == Spell.SUMMON
                    and state.leap_at is None
                    and 1.0 < state.age(now) < 7.7
                ):
                    show("請面向鏡頭，讓靈獸找到你的頭部")
                if getattr(state, "auto_sphere", False) and age < 3.0:
                    meter = countdown(sc, min(29, int(age * 10)), True)
                    renderer.paste("hold", meter, (w - meter.width) / 2, h - 106 * sc)
                if (
                    state.tracker == "hand"
                    and state.need_sample(now)
                    and now - state.last_seen > 0.43
                ):
                    show("請把手掌移回畫面", True)
        else:
            practice_ui(renderer, state, sc, now, hover, entered)
            b = bar(
                sc,
                state.background is not None,
                audio.muted,
                audio.level,
                hover if isinstance(hover, str) else None,
            )
            renderer.paste("bar", b, w - b.width - 26 * sc, 26 * sc)
            if getattr(state, "mode", None) in (Mode.GUIDE, Mode.FREE):
                msg = None
            elif now < state.until:
                msg = state.note
            elif isinstance(hover, Spell):
                msg = ARTS[hover].hint
                if hover == Spell.CHANGE and state.background is None:
                    msg = "先按 B 拍攝無人的背景"
            elif hover == "capture":
                msg = "倒數 5 秒後拍空景　空白鍵取消"
            else:
                msg = "閉單眼 3 秒施放月讀　空白鍵解除　F1 除錯　F11 全螢幕"
            if msg:
                tip = pill(sc, msg)
                renderer.paste("tip", tip, w - tip.width - 26 * sc, h - tip.height - 26 * sc)
        if getattr(state, "stamp", None) is not None:
            elapsed = now - state.stamped_at
            if 0 <= elapsed < 0.54:
                mark = stamp(sc, state.stamp)
                size = max(1.0, 1.55 - elapsed * 5.0)
                if size > 1.0:
                    mark = resized(mark, size)
                renderer.paste(
                    "stamp",
                    mark,
                    (w - mark.width) / 2,
                    h * 0.63 - mark.height / 2,
                    min(1.0, (0.54 - elapsed) * 5.0),
                )
    if debug:
        img = pill(sc, debug)
        renderer.paste("debug", img, (w - img.width) / 2, 94 * sc)

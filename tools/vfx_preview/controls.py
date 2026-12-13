"""Preview-only operator controls. Times are effect seconds, excluding dialogue."""

from functools import lru_cache
import pygame as pg
from ar.ui import TEXT
from ar.casting import Spell, ARTS
from ar.vfx import TIERS

VIEW = pg.Rect(24, 76, 896, 504)
WINDOW = (1220, 754)
ACCENT = "#67e3cc"
WHITE = "#e8edf4"
MUTED = "#a0b1c4"
PANEL = "#17212e"
SLIDERS = (
    ("particles", "粒子", 0.0, 1.0),
    ("glow", "光暈", 0.0, 2.0),
    ("brightness", "亮度", 0.5, 1.5),
    ("size", "大小", 0.55, 1.45),
)


@lru_cache(maxsize=256)
def font(px):
    return pg.font.Font(str(TEXT), px)


def panel(screen, preview, model, renderer, monitor, rec, clock):
    buttons = []

    def label(x, y, s, size=15, color=WHITE):
        screen.blit(font(size).render(s, True, color), (x, y))

    def button(x, y, w, h, caption, action, active=False):
        area = pg.Rect(x, y, w, h)
        pg.draw.rect(screen, "#224a4b" if active else "#202e3f", area, border_radius=6)
        if active:
            pg.draw.rect(screen, ACCENT, area, 1, border_radius=6)
        txt = font(15).render(caption, True, ACCENT if active else WHITE)
        screen.blit(txt, txt.get_rect(center=area.center))
        buttons.append((area, action))

    screen.fill("#0d141e")
    pg.draw.rect(screen, PANEL, (940, 76, 256, 655), border_radius=10)
    label(24, 18, "NARUTO", 25)
    label(132, 18, "AR", 25, ACCENT)
    label(193, 23, "/    VFX PREVIEW", 17, MUTED)
    label(943, 23, monitor.adapter[:30], 14, MUTED)
    label(
        667,
        21,
        "●   REC" if rec.writer else "●   PREVIEW",
        15,
        "#ff776c" if rec.writer else ACCENT,
    )
    label(789, 21, "1280 × 720", 15)
    screen.blit(pg.transform.smoothscale(preview, VIEW.size), VIEW)
    pg.draw.rect(screen, "#304357", VIEW, 1)
    label(956, 90, "01    忍術", 16, ACCENT)
    for i, spell in enumerate(Spell):
        name = ARTS[spell].name.removesuffix("之術")
        button(
            955 + i % 2 * 116,
            125 + i // 2 * 43,
            109,
            36,
            f"{i + 1}   {name}",
            spell,
            model.spell == spell,
        )
    label(956, 311, "02    畫質", 16, ACCENT)
    for i, key in enumerate(TIERS):
        button(956 + i * 77, 345, 71, 35, key.title(), key, renderer.quality.level == key)
    label(956, 404, "03    特效參數", 16, ACCENT)
    for i, (key, title, lo, hi) in enumerate(SLIDERS):
        y = 443 + 58 * i
        value = getattr(renderer.look, key)
        label(958, y, title)
        label(1138, y, f"{value:.2f}", 14, ACCENT)
        pg.draw.rect(screen, "#35445a", (958, y + 30, 219, 4), border_radius=2)
        length = round(219 * (value - lo) / (hi - lo))
        pg.draw.rect(screen, ACCENT, (958, y + 30, length, 4), border_radius=2)
        pg.draw.circle(screen, ACCENT, (958 + length, y + 32), 6)
        buttons.append((pg.Rect(950, y + 21, 233, 22), ("slider", i)))
    button(955, 682, 225, 34, "重設參數", "reset")
    label(25, 594, ARTS[model.spell].name, 19)
    label(203, 597, f"{model.t:05.2f} s    /    {model.duration:.2f} s", 15, ACCENT)
    pg.draw.rect(screen, "#334258", (378, 605, 540, 4))
    pg.draw.rect(screen, ACCENT, (378, 605, round(540 * model.t / model.duration), 4))
    buttons.append((pg.Rect(378, 593, 541, 28), "seek"))
    actions = (
        ("pause", "繼續" if model.paused else "暫停"),
        ("replay", "重播"),
        ("slow", "0.25 ×"),
        ("room", ("室內", "暗室", "明亮")[model.room]),
        ("camera", "Webcam"),
        ("variant", "造型 " + str(model.variant + 1)),
        ("shot", "截圖"),
        ("record", "停止錄影" if rec.writer else "錄影"),
    )
    for i, (key, caption) in enumerate(actions):
        if key == "variant" and model.spell not in (Spell.CHANGE, Spell.SUMMON):
            label(24 + i * 113 + 26, 644, "造型  —", 15, "#65768b")
            continue
        button(
            24 + i * 113,
            635,
            105,
            36,
            caption,
            key,
            dict(
                pause=model.paused,
                slow=model.slow,
                camera=model.live,
                record=bool(rec.writer),
            ).get(key),
        )
    fps = clock.get_fps()
    rate = f"{fps:.1f} FPS     {1000 / fps:.1f} ms" if fps else "測量中"
    label(
        25,
        686,
        f"{rate}    /    {monitor.status}",
        15,
        ACCENT,
    )
    label(
        25,
        714,
        model.note
        or "拖曳定位或時間軸     Space 暫停     R 重播     F 模擬握拳     G 模擬漏追     Esc 離開",
        14,
        MUTED,
    )
    return buttons

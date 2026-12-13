"""Draw once at the native pixel dimensions of the HighGUI client area."""

from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from core import LABELS, ROOT
from tools.detector.guided import TARGETS

# Interior edges of the supplied 1087 x 1447 sheet. Rows have different heights.
SEAL_COLUMNS = ((26, 357), (382, 713), (737, 1068))
SEAL_ROWS = ((129, 447), (471, 760), (783, 1077), (1102, 1419))
PAPER = "#f2e5ca"
GOLD = "#daba80"
JADE = "#73d8b0"
MUTED = "#b7b3aa"


@lru_cache
def font(size):
    for face in ["msjh.ttc", "mingliu.ttc", "NotoSansCJK-Regular.ttc", "DejaVuSans.ttf"]:
        try:
            return ImageFont.truetype(face, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


@lru_cache(maxsize=1)
def _seal_sheet():
    with Image.open(Path(__file__).with_name("seals.png")) as sheet:
        return sheet.convert("RGB")


@lru_cache
def reference(label, limit=235):
    if label == 12:
        with Image.open(ROOT / "tools/collector/ui/cross.png") as cross:
            image = cross.convert("RGB")
    else:
        row, col = divmod(label, len(SEAL_COLUMNS))
        left, right = SEAL_COLUMNS[col]
        top, bottom = SEAL_ROWS[row]
        image = _seal_sheet().crop((left, top, right, bottom))
    ratio = limit / max(image.size)
    return image.resize(tuple(round(d * ratio) for d in image.size), Image.Resampling.LANCZOS)


def fitted_font(text, size, width):
    face = font(max(1, size))
    length = face.getlength(text)
    if length > width:
        face = font(max(1, int(size * width / length)))
    return face


@lru_cache(maxsize=6)
def shortcuts(width, height):
    image = Image.new("RGB", (width, height), "#191a1c")
    draw = ImageDraw.Draw(image)
    text = "F1 資訊    B 框線    M 鏡像    G 引導    Space 開始    F11 全螢幕    Esc 離開"
    draw.text(
        (width // 2, height // 2),
        text,
        font=fitted_font(text, round(height * 0.35), width * 0.95),
        fill=GOLD,
        anchor="mm",
    )
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)


def draw_camera(canvas, frame, det, cfg, unit):
    h, w = frame.shape[:2]
    height, width = canvas.shape[:2]
    scale = min(width / w, height / h)
    vw, vh = max(1, round(w * scale)), max(1, round(h * scale))
    left, top = (width - vw) // 2, (height - vh) // 2
    view = canvas[top : top + vh, left : left + vw]
    if (vw, vh) == (w, h):
        view[:] = frame
    else:
        method = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
        cv2.resize(frame, (vw, vh), dst=view, interpolation=method)
    if cfg["mirror"]:
        cv2.flip(view, 1, dst=view)
    if det and cfg["boxes"]:
        x, y, r, b = det.box
        if cfg["mirror"]:
            x, r = w - r, w - x
        x, r = round(x * vw / w), round(r * vw / w)
        y, b = round(y * vh / h), round(b * vh / h)
        color = (176, 216, 115)
        cv2.rectangle(view, (x, y), (r, b), color, max(2, round(2 * unit)), cv2.LINE_AA)
        text = f"{LABELS[det.label].split()[-1]}  {det.confidence:.1%}"
        face = cv2.FONT_HERSHEY_SIMPLEX
        size, stroke = 0.62 * unit, max(1, round(1.5 * unit))
        (tw, th), baseline = cv2.getTextSize(text, face, size, stroke)
        pad = max(3, round(5 * unit))
        tx = max(0, min(x, vw - tw - 2 * pad))
        ty = max(0, y - th - baseline - 2 * pad)
        cv2.rectangle(view, (tx, ty), (tx + tw + 2 * pad, ty + th + baseline + 2 * pad), color, -1)
        cv2.putText(
            view, text, (tx + pad, ty + th + pad), face, size, (20, 20, 20), stroke, cv2.LINE_AA
        )


def render(frame, det, stable, guide, stats, cfg, note, now, viewport=(1280, 720)):
    width, height = viewport
    unit = min(width / 1200, height / 700)

    def px(n):
        return round(n * unit)

    panel_w = px(330)
    video_w = width - panel_w
    bar_h = px(48)
    out = np.full((height, width, 3), 20, dtype=np.uint8)
    draw_camera(out[:-bar_h, :video_w], frame, det, cfg, unit)
    out[-bar_h:, :video_w] = shortcuts(video_w, bar_h)
    panel = Image.new("RGB", (panel_w, height), "#212225")
    draw = ImageDraw.Draw(panel)
    margin = px(17)
    end = panel_w - margin

    def line(y, value, color=PAPER, size=17):
        draw.text(
            (margin, px(y)),
            value,
            font=fitted_font(value, px(size), end - margin),
            fill=color,
            anchor="lt",
        )

    def rule(y):
        draw.line((margin, px(y), end, px(y)), fill="#514942", width=max(1, px(1)))

    line(18, "NarutoAR   /   DETECTOR   0.1.3", GOLD)
    model = Path(cfg["model"])
    source = model.parent.parent.name if model.parent.name == "weights" else ""
    line(45, f"{source}  /  {model.name}" if source else model.name, MUTED, 13)
    rule(72)
    line(88, "原始辨識", MUTED, 15)
    line(115, f"{LABELS[det.label]}   {det.confidence:.1%}" if det else "無結印", PAPER, 25)
    line(
        158, "穩定辨識   " + (LABELS[stable.stable] if stable.stable is not None else "—"), JADE, 19
    )
    draw.rectangle((margin, px(189), end, px(193)), fill="#4b4946")
    if stable.label is not None:
        extent = round((end - margin) * min(1, stable.elapsed / stable.hold))
        draw.rectangle((margin, px(189), margin + extent, px(193)), fill=JADE)
    line(
        206,
        f"停留 {stable.elapsed if det else 0:.2f} / {stable.hold:.2f} s     計入 {stats['events']} 次",
        PAPER,
        16,
    )
    line(234, f"Conf {cfg['conf']:.2f}    IoU {cfg['iou']:.2f}    推論 {cfg['size']} px", GOLD, 16)
    h, w = frame.shape[:2]
    line(264, f"鏡頭 {w} × {h}    畫面 {stats['fps']:.1f} FPS", JADE, 17)
    if cfg["debug"]:
        line(292, f"鏡頭 {stats['camera']:.1f} FPS   推論 {stats['infer']:.1f} FPS", MUTED, 15)
        line(316, "前處理 / 推論 / 後處理  (ms)", MUTED, 15)
        line(340, "   /   ".join(f"{v:.2f}" for v in stats["times"]))
        device = "GPU 0" if cfg["device"] == "0" else "CPU"
        line(366, f"{device}     顯存保留 {stats['memory']} MiB", MUTED, 15)
    section = 397 if cfg["debug"] else 296
    rule(section)
    bottom = height / unit
    if guide and not guide.done:
        target = guide.target
        line(
            section + 16,
            f"引導 {len(guide.rows) + 1} / {len(guide.plan)}     {TARGETS[target]}",
            GOLD,
            20,
        )
        if target < 13:
            start = px(section + 52)
            space = px(bottom - 78) - start
            ref = reference(target, min(space, end - margin))
            panel.paste(ref, ((panel_w - ref.width) // 2, start + (space - ref.height) // 2))
        else:
            line(
                section + 100,
                "保持自然，請勿結印" if target == 13 else "連續換手勢，避免停留 0.4 秒",
            )
        line(
            bottom - 64,
            "空白鍵開始本次測試"
            if guide.start is None
            else f"剩餘 {max(0, guide.timeout - now + guide.start):.1f} 秒",
            JADE,
            18,
        )
    elif guide:
        line(
            section + 30,
            f"完成   {sum(r['success'] for r in guide.rows)} / {len(guide.rows)}",
            JADE,
            23,
        )
        line(section + 77, "報告已儲存至 reports/")
        line(section + 120, "按 G 返回自由辨識")
    else:
        line(section + 21, "自由辨識　/　G 引導測試", GOLD, 19)
        for i, text in enumerate(
            [
                "＋ / －   信心門檻",
                "[ / ]       IoU 門檻",
                "I            切換推論尺寸",
                "L           更換模型",
                "R           重設穩定判斷",
            ]
        ):
            line(section + 66 + i * 36, text)
    line(bottom - 30, note[:35], GOLD, 14)
    out[:, video_w:] = cv2.cvtColor(np.asarray(panel), cv2.COLOR_RGB2BGR)
    return out

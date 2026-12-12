"""Render the fixed-size information panel independently of webcam resolution."""

from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from core import LABELS, ROOT
from tools.detector.guided import TARGETS

ASSETS = ROOT / "tools" / "collector" / "ui"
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


@lru_cache
def reference(label):
    if label == 12:
        image = Image.open(ASSETS / "cross.png").convert("RGB")
    else:
        # Same cells as Collector's reference sheet.
        row, col = divmod(label, 3)
        x = [(24, 240, 456), (25, 242, 459), (28, 242, 459), (29, 244, 459)][row][col]
        y = [(335, 336, 336), (591, 592, 592), (848, 849, 849), (1101, 1102, 1102)][row][col]
        with Image.open(ASSETS / "seals.jpeg") as sheet:
            image = sheet.crop((x, y, x + 212, y + 235)).convert("RGB")
    image.thumbnail((140, 138))
    return image


def render(frame, det, stable, guide, stats, cfg, note, now):
    h, w = frame.shape[:2]
    scale = min(960 / w, 640 / h)
    view = cv2.resize(frame, (round(w * scale), round(h * scale)))
    if cfg["mirror"]:
        view = cv2.flip(view, 1)
    if det and cfg["boxes"]:
        x, y, r, b = det.box
        if cfg["mirror"]:
            x, r = w - r, w - x
        xy = tuple(round(v * scale) for v in (x, y, r, b))
        cv2.rectangle(view, xy[:2], xy[2:], (170, 218, 113), 2)
        cv2.putText(
            view,
            f"{LABELS[det.label].split()[-1]} {det.confidence:.1%}",
            (xy[0], max(22, xy[1] - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.68,
            (170, 218, 113),
            2,
        )
    panel = Image.new("RGB", (360, 700), "#212225")
    draw = ImageDraw.Draw(panel)

    def line(y, value, color=PAPER, size=17):
        draw.text((18, y), value, font=font(size), fill=color)

    line(14, "NarutoAR   /   DETECTOR   0.1.2", GOLD)
    line(46, cfg["model"].replace("\\", "/")[-40:], MUTED, 13)
    line(74, "原始辨識", MUTED)
    line(100, f"{LABELS[det.label]}   {det.confidence:.1%}" if det else "無結印", PAPER, 23)
    line(
        143, "穩定辨識   " + (LABELS[stable.stable] if stable.stable is not None else "—"), JADE, 20
    )
    draw.rectangle((18, 181, 338, 185), fill="#4b4946")
    if stable.label is not None:
        draw.rectangle((18, 181, 18 + 320 * min(1, stable.elapsed / 0.4), 185), fill=JADE)
    line(
        196, f"停留 {stable.elapsed if det else 0:.2f} s   /   0.40 s     計入 {stats['events']} 次"
    )
    line(230, f"Conf {cfg['conf']:.2f}    IoU {cfg['iou']:.2f}    {cfg['size']} px", GOLD)
    line(262, f"畫面 {stats['fps']:.1f} FPS     {'GPU 0' if cfg['device'] == '0' else 'CPU'}", JADE)
    if cfg["debug"]:
        line(290, f"鏡頭 {stats['camera']:.1f} FPS   推論 {stats['infer']:.1f} FPS", MUTED, 15)
        line(316, "前處理 / 推論 / 後處理  (ms)", MUTED, 15)
        line(340, "   /   ".join(f"{v:.2f}" for v in stats["times"]))
        line(366, f"顯存保留 {stats['memory']} MiB", MUTED, 15)
    draw.line((18, 404, 338, 404), fill="#514942")
    if guide and not guide.done:
        target = guide.target
        line(418, f"引導測試   {len(guide.rows) + 1} / {len(guide.plan)}", GOLD)
        line(448, TARGETS[target], PAPER, 21)
        if target < 13:
            panel.paste(reference(target), (18, 490))
        else:
            line(500, "保持自然，請勿結印" if target == 13 else "連續換手勢，避免停留 0.4 秒")
        line(
            636,
            "空白鍵開始本次測試"
            if guide.start is None
            else f"剩餘 {max(0, guide.timeout - now + guide.start):.1f} 秒",
            JADE,
        )
    elif guide:
        line(426, f"完成   {sum(r['success'] for r in guide.rows)} / {len(guide.rows)}", JADE, 23)
        line(474, "報告已儲存至 reports/")
        line(514, "按 G 返回自由辨識")
    else:
        line(422, "自由辨識　/　G 引導測試", GOLD)
        for i, text in enumerate(
            [
                "＋ / －   信心門檻",
                "[ / ]       IoU 門檻",
                "I            切換推論尺寸",
                "L           更換模型",
                "R           重設穩定判斷",
            ]
        ):
            line(465 + i * 32, text)
    line(668, note[:35], GOLD, 14)
    out = np.full((700, 1320, 3), 20, dtype=np.uint8)
    top, left = (640 - view.shape[0]) // 2, (960 - view.shape[1]) // 2
    out[top : top + view.shape[0], left : left + view.shape[1]] = view
    out[:, 960:] = cv2.cvtColor(np.asarray(panel), cv2.COLOR_RGB2BGR)
    cv2.putText(
        out,
        "F1/D Info   B Box   M Mirror   G Guide   SPACE Start   ESC Exit",
        (22, 676),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.69,
        (152, 190, 221),
        1,
        cv2.LINE_AA,
    )
    return out

"""Read-only audit of Collector v0.1.1/2 exports."""

import hashlib
import io
import math
import re
import shutil
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

from core import NAMES, check_names

SPLITS = ("train", "val", "test")


def annotation(path):
    match = re.match(r"sv_(\d+)_", path.stem)
    expected = int(match[1]) if match else None
    rows = path.read_text(encoding="utf-8").strip().splitlines()
    if not rows:
        if expected not in (None, 13):
            raise ValueError("正樣本標註為空")
        return 13, None
    if len(rows) != 1 or len(rows[0].split()) != 5:
        raise ValueError("每張正樣本只允許一個雙手框")
    ident, *coords = rows[0].split()
    if ident not in map(str, range(13)):
        raise ValueError("類別必須為 0–12，負樣本請留空")
    label = int(ident)
    if expected not in (None, label):
        raise ValueError("檔名與標註類別不符")
    x, y, w, h = map(float, coords)
    box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    if not (
        0 < w <= 1 and 0 < h <= 1 and all(math.isfinite(n) and -1e-8 <= n <= 1 + 1e-8 for n in box)
    ):
        raise ValueError("框線超出範圍或尺寸無效")
    return label, box


def audit(root):
    root = Path(root).resolve()
    if not (root / "data.yaml").is_file():
        raise ValueError("找不到 data.yaml，請先用 Collector 拍攝或指定資料夾")
    try:
        config = yaml.safe_load((root / "data.yaml").read_text(encoding="utf8"))
    except yaml.YAMLError as exc:
        raise ValueError("data.yaml 格式錯誤") from exc
    if not isinstance(config, dict) or any(config.get(s) != f"images/{s}" for s in SPLITS):
        raise ValueError("需要 Collector 的 train、val、test 相對路徑")
    check_names(config.get("names"))
    errors, warnings, samples = [], [], []
    hashes, counts = {}, {}
    for split in SPLITS:
        images, labels = root / "images" / split, root / "labels" / split
        counts[split] = nums = [0] * 14
        seen = set()
        for image in sorted(images.glob("*")):
            if image.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            label = labels / (image.stem + ".txt")
            name = f"{split}/{image.name}"
            try:
                if label in seen:
                    raise ValueError("有同名不同副檔名的圖片")
                seen.add(label)
                if not label.is_file():
                    raise ValueError("缺標註")
                ident, box = annotation(label)
                blob = image.read_bytes()
                with Image.open(io.BytesIO(blob)) as im:
                    im.load()
                    if min(im.size) < 10 or im.format not in ("JPEG", "PNG"):
                        raise ValueError("圖片格式或尺寸不符")
                    if im.format == "JPEG" and not blob.endswith(b"\xff\xd9"):
                        raise ValueError("JPEG 不完整")
                digest = hashlib.sha256(blob).digest()
                previous = hashes.setdefault(digest, name)
                if previous.split("/")[0] != split:
                    warnings.append(f"跨組重複：{name} / {previous}")
                nums[ident] += 1
                samples.append(dict(split=split, name=image.name, label=ident, box=box))
            except (ValueError, OSError, Image.DecompressionBombError) as exc:
                errors.append(f"{name}：{exc}")
        for orphan in sorted(set(labels.glob("*.txt")) - seen):
            errors.append(f"{split}/{orphan.name} 缺照片")
        if split != "test" and not sum(nums[:13]):
            errors.append(f"{split} 需要正樣本")
        if min(nums[:13]) * 2 < max(nums[:13]):
            warnings.append(f"{split} 類別缺漏或數量差距超過兩倍")
        if not nums[13]:
            warnings.append(f"{split} 尚無負樣本")
    return dict(root=str(root), counts=counts, samples=samples, errors=errors, warnings=warnings)


def preview(report, index):
    item = report["samples"][index]
    with Image.open(Path(report["root"]) / "images" / item["split"] / item["name"]) as img:
        img.thumbnail((960, 600))
        img = img.convert("RGB")
    if item["box"]:
        coords = [round(n * (size - 1)) for n, size in zip(item["box"], img.size * 2)]
        ImageDraw.Draw(img).rectangle(coords, outline="#34edaf", width=3)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()


def snapshot(root, dst):
    """YOLO writes label caches and can repair JPEGs. Isolate those writes."""
    report = audit(root)
    if report["errors"]:
        raise ValueError(report["errors"][0])
    for split in ("train", "val"):
        for folder in ("images", "labels"):
            (dst / folder / split).mkdir(parents=True)
    for item in report["samples"]:
        if item["split"] == "test":
            continue
        photo = Path(item["name"])
        for folder, name in (("images", photo), ("labels", photo.with_suffix(".txt"))):
            rel = Path(folder) / item["split"] / name
            shutil.copyfile(Path(root) / rel, dst / rel)
    config = dict(path=dst.as_posix(), train="images/train", val="images/val", names=NAMES)
    (dst / "data.yaml").write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf8")

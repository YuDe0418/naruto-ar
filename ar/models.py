"""Prepare only local inference assets. No images are sent to the network."""

from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".local/ar"
ASSETS = ROOT / "ar/assets"
HAND = ROOT / "tools/collector/ui/mp/hand.task"
FACE = CACHE / "face.tflite"
MESH = CACHE / "face_landmarker.task"
PERSON = CACHE / "person.tflite"

BASE = "https://storage.googleapis.com/mediapipe-models/"
DOWNLOADS = {
    MESH: (
        "face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    ),
    FACE: (
        "face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite",
        "b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f",
    ),
    PERSON: (
        "image_segmenter/selfie_segmenter/float16/1/selfie_segmenter.tflite",
        "191ac9529ae506ee0beefa6b2c945a172dab9d07d1e802a290a4e4038226658b",
    ),
}


def prepare():
    CACHE.mkdir(parents=True, exist_ok=True)
    if (
        not HAND.is_file()
        or sha256(HAND.read_bytes()).hexdigest()
        != "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
    ):
        raise RuntimeError("請還原 tools/collector/ui/mp/hand.task")
    for path, (remote, digest) in DOWNLOADS.items():
        if path.exists() and sha256(path.read_bytes()).hexdigest() == digest:
            continue
        print(f"準備追蹤模型 {path.name} …")
        with urlopen(BASE + remote, timeout=45) as response:
            data = response.read(8_000_000)
        if sha256(data).hexdigest() != digest:
            raise RuntimeError(f"{path.name} 雜湊驗證失敗，請檢查網路後重試")
        temp = path.with_suffix(".part")
        temp.write_bytes(data)
        temp.replace(path)

"""MediaPipe runs in one worker. Frames and landmarks use mirrored coordinates."""

from dataclasses import dataclass
from queue import Queue, Empty, Full
from threading import Thread
from time import monotonic

import cv2
import numpy as np

from ar.casting import Target
from core.landmarks import CONFIG, observe
from ar.models import HAND, FACE, PERSON, MESH
from ar.face import extract_face


@dataclass
class Result:
    generation: int
    targets: list
    cutout: np.ndarray | None = None
    latency: float = 0
    error: str = ""
    key: str = ""
    sampled: float = 0.0
    picture: np.ndarray | None = None
    hands: tuple = ()
    prediction: tuple | None = None


def hand(points, side, aspect):
    xyz = np.array([(p.x * aspect, p.y, p.z * aspect) for p in points])
    return palm_target(xyz, side, aspect)


def palm_target(xyz, side, aspect):
    center = xyz[[0, 5, 9, 13, 17]].mean(axis=0)
    width = np.linalg.norm(xyz[5] - xyz[17])
    length = np.linalg.norm(xyz[0] - xyz[9])
    # Include depth so extended fingers can also be recognized edge-on.
    folded = 0
    for tip in (8, 12, 16, 20):
        a, b = xyz[tip] - xyz[tip - 2], xyz[tip - 3] - xyz[tip - 2]
        if (
            np.dot(a, b) > -0.22 * np.linalg.norm(a) * np.linalg.norm(b)
            or np.linalg.norm(xyz[tip] - center) < length * 0.73
        ):
            folded += 1
    return Target(
        center[0] / aspect,
        center[1],
        np.clip(max(width, length), 0.056, 0.185),
        folded >= 3,
        (xyz[0, 0] / aspect, xyz[0, 1]),
        side,
        folded <= 1,
        tuple((xyz[i, 0] / aspect, xyz[i, 1]) for i in (4, 8, 12, 16, 20)),
    )


def silhouette(frame, mask):
    if mask.ndim == 3:
        mask = mask[:, :, 0]
    ys, xs = np.where(mask > 0.58)
    if len(xs) < mask.size * 0.012:
        return [], None
    h, w = mask.shape
    x1, x2 = np.percentile(xs, [1, 99]) / w
    y1, y2 = np.percentile(ys, [0.3, 99.7]) / h
    target = Target((x1 + x2) * 0.5, y2, y2 - y1)
    # Keep the source frame paired with its mask for fast-moving silhouettes.
    fh, fw = frame.shape[:2]
    scale = min(1, 1280 / fw, 720 / fh)
    size = (round(fw * scale), round(fh * scale))
    out = cv2.cvtColor(cv2.resize(frame, size), cv2.COLOR_BGR2RGBA)
    out[:, :, 3] = cv2.resize(np.clip((mask - 0.18) * 395, 0, 255).astype("uint8"), size)
    return [target], out


class Tracker:
    def __init__(self):
        import mediapipe as mp

        self.mp = mp
        self.models = {}
        self.timestamp = 0

    def model(self, key):
        if key not in self.models:
            tasks = self.mp.tasks
            vision = tasks.vision
            path = {"hand": HAND, "face": FACE, "person": PERSON, "eyes": MESH}[key]
            base = tasks.BaseOptions(model_asset_buffer=path.read_bytes())
            if key == "hand":
                model = vision.HandLandmarker.create_from_options(
                    vision.HandLandmarkerOptions(
                        base_options=base,
                        num_hands=2,
                        min_hand_detection_confidence=CONFIG["detection"],
                        min_hand_presence_confidence=CONFIG["presence"],
                    )
                )
            elif key == "eyes":
                model = vision.FaceLandmarker.create_from_options(
                    vision.FaceLandmarkerOptions(
                        base_options=base,
                        running_mode=vision.RunningMode.VIDEO,
                        num_faces=1,
                        output_face_blendshapes=True,
                        output_facial_transformation_matrixes=True,
                    )
                )
            elif key == "face":
                model = vision.FaceDetector.create_from_options(
                    vision.FaceDetectorOptions(base_options=base)
                )
            else:
                model = vision.ImageSegmenter.create_from_options(
                    vision.ImageSegmenterOptions(
                        base_options=base,
                        output_category_mask=False,
                        output_confidence_masks=True,
                    )
                )
            self.models[key] = model
        return self.models[key]

    def detect(self, key, frame):
        model = self.model("eyes" if key == "eclipse" else key)
        h, w = frame.shape[:2]
        width = min(720 if key in ("eyes", "eclipse") else 512, w)
        rgb = cv2.cvtColor(cv2.resize(frame, (width, round(width * h / w))), cv2.COLOR_BGR2RGB)
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        if key in ("eyes", "eclipse"):
            self.timestamp = max(int(monotonic() * 1000), self.timestamp + 1)
            result = model.detect_for_video(image, self.timestamp)
            pose = None
            if result.face_landmarks:
                scores = (
                    {c.category_name: c.score for c in result.face_blendshapes[0]}
                    if result.face_blendshapes
                    else {}
                )
                transforms = result.facial_transformation_matrixes
                pose = extract_face(
                    result.face_landmarks[0],
                    scores,
                    w / h,
                    transforms[0] if transforms else None,
                )
            mask = None
            if key == "eclipse":
                segment = self.model("person").segment(image)
                values = segment.confidence_masks[0].numpy_view()
                mask = np.clip(values.squeeze() * 255, 0, 255).astype(np.uint8)[:, :, None]
            return ([pose] if pose is not None else []), mask
        if key == "hand":
            result = model.detect(image)
            return [
                hand(pts, labels[0].category_name, w / h)
                for pts, labels in zip(result.hand_landmarks, result.handedness)
            ], None
        if key == "face":
            targets = []
            for face in model.detect(image).detections:
                mouth = face.keypoints[3]
                targets.append(Target(mouth.x, mouth.y, face.bounding_box.width / image.height))
            return targets, None
        result = model.segment(image)
        return silhouette(frame, result.confidence_masks[0].numpy_view())

    def close(self):
        for m in self.models.values():
            m.close()
        self.models.clear()


def replace_latest(q, item):
    try:
        q.put_nowait(item)
    except Full:
        try:
            q.get_nowait()
        except Empty:
            pass
        q.put_nowait(item)


class Worker:
    def __init__(self):
        self.requests = Queue(1)
        self.results = Queue(1)
        self.thread = Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        tracker = None
        try:
            while (job := self.requests.get()) is not None:
                key, frame, generation, sampled, recognizer = job
                start = monotonic()
                try:
                    if tracker is None:
                        tracker = Tracker()
                    hands = ()
                    prediction = None
                    if key in ("idle", "palm", "seals"):
                        targets, cutout = (
                            tracker.detect("eyes", frame) if key == "idle" else ([], None)
                        )
                        if recognizer is not None:
                            observation = observe(tracker.model("hand"), frame)
                            prediction = recognizer.predict(observation.xyz)
                            aspect = frame.shape[1] / frame.shape[0]
                            hands = tuple(
                                palm_target(pts, side, aspect)
                                for pts, side in zip(observation.xyz, observation.sides)
                            )
                        elif key != "seals":
                            palms, _ = tracker.detect("hand", frame)
                            hands = tuple(palms)
                    else:
                        targets, cutout = tracker.detect(key, frame)
                    result = Result(
                        generation,
                        targets,
                        cutout,
                        monotonic() - start,
                        hands=hands,
                        prediction=prediction,
                    )
                except Exception as exc:
                    result = Result(generation, [], error=str(exc) or type(exc).__name__)
                result.key = key
                result.sampled = sampled
                if key in ("eyes", "eclipse", "idle"):
                    result.picture = frame
                replace_latest(self.results, result)
        finally:
            if tracker:
                tracker.close()

    def submit(self, key, frame, generation, sampled=None, recognizer=None):
        replace_latest(
            self.requests,
            (
                key,
                frame,
                generation,
                monotonic() if sampled is None else sampled,
                recognizer,
            ),
        )

    def poll(self):
        try:
            return self.results.get_nowait()
        except Empty:
            return None

    def close(self):
        replace_latest(self.requests, None)
        self.thread.join(timeout=5)

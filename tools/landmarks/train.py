"""Train on train, select on validation, evaluate the locked model separately."""

import argparse
import csv
from datetime import datetime
from pathlib import Path
import shutil
from hashlib import sha256
import json
from time import perf_counter
import joblib
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from core import NAMES
from tools.landmarks.replay import sequences, negative_events
from core.landmarks import HOME, UNKNOWN, CONFIG, features, mirror
from core.recognition import Recognizer, MARGIN, probabilities, decide

IDS = [*range(len(NAMES)), UNKNOWN]
NAMES_ALL = [*NAMES, "Unknown"]


def report(y, pred, valid):
    def summary(mask):
        if not mask.any():
            return {}
        p, r, f, _ = precision_recall_fscore_support(
            y[mask], pred[mask], labels=IDS, average="macro", zero_division=0
        )
        return dict(
            n=int(mask.sum()),
            accuracy=float(accuracy_score(y[mask], pred[mask])),
            macro_precision=float(p),
            macro_recall=float(r),
            macro_f1=float(f),
        )

    positive = y != UNKNOWN
    matrix = confusion_matrix(y, pred, labels=IDS)
    results = {}
    for i, n in enumerate(NAMES_ALL):
        m = y == IDS[i]
        results[n] = dict(
            total=int(m.sum()),
            pairs=int((m & valid).sum()),
            correct=int(matrix[i, i]),
            recall=float(matrix[i, i] / m.sum()) if m.any() else None,
        )
    return dict(
        end_to_end=summary(np.ones(len(y), bool)),
        located=summary(valid),
        positive_failure_rate=float((~valid[positive]).mean()),
        positive_success=float((pred[positive] == y[positive]).mean()),
        missed=int((positive & (pred == UNKNOWN)).sum()),
        wrong_sign=int((positive & (pred != UNKNOWN) & (pred != y)).sum()),
        false_accepts=int((~positive & (pred != UNKNOWN)).sum()),
        per_class=results,
        confusion=matrix.tolist(),
    )


def save_report(name, stats):
    (HOME / (name + ".json")).write_text(json.dumps(stats, indent=2), encoding="utf8")
    with (HOME / (name + "_confusion.csv")).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["actual/predicted", *NAMES_ALL])
        for label, row in zip(NAMES_ALL, stats["confusion"]):
            w.writerow([label, *row])


def split(data, part):
    idx = data["split"] == part
    return data["points"][idx], data["label"][idx], data["hands"][idx] == 2


def evaluate(model, p, y, valid, threshold):
    pred = np.full(len(p), UNKNOWN)
    if valid.any():
        pred[valid], _ = decide(probabilities(model, p[valid]), model.classes_, threshold)
    return report(y, pred, valid)


def fit(data):
    points, y, valid = split(data, "train")
    if set(y[valid]) != set(IDS):
        raise ValueError("Training requires all 13 classes and paired non-seals")
    # Both views are derived only from training samples.
    parents = data["parents"]
    if not (data["split"][parents] == "train").all():
        raise ValueError("Non-training sample in augmentation")
    training_points = np.concatenate([points[valid], data["augmented"].reshape(-1, 2, 21, 3)])
    x = np.stack([features(q) for p in training_points for q in (p, mirror(p))])
    labels = np.repeat(np.r_[y[valid], data["label"][parents]], 2)
    val, truth, ok = split(data, "val")
    models = {
        "rf": RandomForestClassifier(
            n_estimators=110, random_state=42, class_weight="balanced", n_jobs=1
        ),
        "gb": GradientBoostingClassifier(
            n_estimators=45, learning_rate=0.11, max_depth=3, max_features="sqrt", random_state=42
        ),
        "lr": make_pipeline(
            StandardScaler(),
            LogisticRegression(C=0.20, max_iter=900, class_weight="balanced", random_state=42),
        ),
    }
    meta = dict(
        config=CONFIG,
        classes=NAMES,
        negative=UNKNOWN,
        margin=MARGIN,
        features=x.shape[1],
        sklearn=sklearn.__version__,
        models={},
        data_sha256=sha256((HOME / "data.npz").read_bytes()).hexdigest(),
    )
    ranking = {}
    for name, model in models.items():
        start = perf_counter()
        model.fit(x, labels)
        training = perf_counter() - start
        probs = probabilities(model, val[ok])
        # A small validation-only choice. Never lower the acceptance floor to
        # improve recall on the final split.
        options = []
        for threshold in (0.6, 0.7, 0.8, 0.9):
            pred = np.full(len(truth), UNKNOWN)
            pred[ok], _ = decide(probs, model.classes_, threshold)
            s = report(truth, pred, ok)
            s["sequences"] = sequences(truth, pred)
            s["negative_events"] = negative_events(truth, pred)
            wrong = sum(r["wrong"] for r in s["sequences"].values())
            successes = sum(r["success"] for r in s["sequences"].values())
            # Optimize for confirmed events, not just a single isolated frame.
            rank = (
                -(s["negative_events"] + wrong),
                successes,
                s["end_to_end"]["macro_f1"],
                -s["false_accepts"],
                threshold,
            )
            options.append((rank, s))
        rank, stats = max(options, key=lambda item: item[0])
        threshold = rank[-1]
        lat = []
        for sample in val[ok][:80]:
            start = perf_counter()
            decide(probabilities(model, [sample]), model.classes_, threshold)
            lat.append((perf_counter() - start) * 1000)
        path = HOME / (name + ".joblib")
        joblib.dump(model, path, compress=3)
        p50, p95 = np.percentile(lat, [50, 95])
        info = dict(
            threshold=threshold,
            train_s=training,
            inference_ms_p50=p50,
            inference_ms_p95=p95,
            sha256=sha256(path.read_bytes()).hexdigest(),
        )
        meta["models"][name] = info
        ranking[name] = (rank[0], p95 <= 10, *rank[1:4], -p95)
        print(name, "temporal rank", rank, flush=True)
        save_report("val_" + name, dict(**stats, **info))
        print(
            name,
            "threshold",
            threshold,
            "validation",
            stats["end_to_end"],
            "FP",
            stats["false_accepts"],
            "p95",
            round(p95, 2),
            flush=True,
        )
    meta["selected"] = max(ranking, key=ranking.get)
    print("selected", meta["selected"])
    (HOME / "model.json").write_text(json.dumps(meta, indent=2), encoding="utf8")


def capture_time(source):
    parts = Path(source).stem.split("_")
    if len(parts) == 5 and parts[0] == "sv":
        return datetime.strptime(parts[2], "%Y%m%d-%H%M%S").timestamp()
    return None


def refit(data):
    """Keep the selected architecture and operating point. Never fit on test."""
    meta = json.loads((HOME / "model.json").read_text())
    if (
        "release" in meta
        or meta["data_sha256"] != sha256((HOME / "data.npz").read_bytes()).hexdigest()
    ):
        raise ValueError("Run validation model selection first")
    name = meta["selected"]
    original = Recognizer()
    prior = HOME / "selection"
    prior.mkdir(exist_ok=True)
    for item in HOME.iterdir():
        if item.suffix == ".joblib" or item.name in (
            "model.json",
            "test.json",
            "test_confusion.csv",
            "window.json",
        ):
            shutil.copy2(item, prior / item.name)
    # Keep a one-minute exclusion zone between same-sign capture times.
    # Use filenames only for split isolation. Never inspect test features here.
    splits = data["split"]
    sources = data["source"]
    labels = data["label"]
    times = [capture_time(s) for s in sources]
    held = [(times[i], labels[i]) for i in np.flatnonzero(splits == "test") if times[i] is not None]
    allowed = np.isin(splits, ["train", "val"])
    for i in np.flatnonzero(allowed):
        if times[i] is not None and any(y == labels[i] and abs(times[i] - t) < 60 for t, y in held):
            allowed[i] = False
    excluded = set(data["group"][~allowed])
    allowed &= ~np.isin(data["group"], list(excluded))
    use = allowed & (data["hands"] == 2)
    parents = data["parents"]
    extra = allowed[parents]
    if not (splits[parents] == "train").all() or (splits[use] == "test").any():
        raise ValueError("Invalid release split")
    points = np.concatenate([data["points"][use], data["augmented"].reshape(-1, 2, 21, 3)[extra]])
    target = np.r_[labels[use], labels[parents[extra]]]
    x = np.stack([features(q) for p in points for q in (p, mirror(p))])
    model = original.model.fit(x, np.repeat(target, 2))
    path = HOME / (name + ".joblib")
    joblib.dump(model, path, compress=3)
    meta["models"][name]["sha256"] = sha256(path.read_bytes()).hexdigest()
    meta["release"] = {s: int((use & (splits == s)).sum()) for s in ("train", "val", "test")}
    meta["release"]["augmented"] = int(extra.sum())
    (HOME / "model.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
    print("Frozen release", name, original.threshold, meta["release"])


def final_test(data):
    meta = json.loads((HOME / "model.json").read_text())
    if meta["data_sha256"] != sha256((HOME / "data.npz").read_bytes()).hexdigest():
        raise ValueError("Dataset changed after model selection")
    recognizer = Recognizer()
    p, y, ok = split(data, "test")
    stats = evaluate(recognizer.model, p, y, ok, recognizer.threshold)
    pred = np.full(len(p), UNKNOWN)
    for i in np.flatnonzero(ok):
        label, _ = recognizer.predict(p[i])
        if label is not None:
            pred[i] = label
    if report(y, pred, ok)["confusion"] != stats["confusion"]:
        raise AssertionError("Batch and live decisions differ")
    stats.update(sequences=sequences(y, pred), negative_events=negative_events(y, pred))
    save_report("test", dict(**stats, model=recognizer.name, threshold=recognizer.threshold))
    print(recognizer.name, stats["end_to_end"], "FP", stats["false_accepts"])
    print({k: (v["pairs"], v["correct"], v["total"]) for k, v in stats["per_class"].items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--test", action="store_true", help="Evaluate the frozen winner only")
    mode.add_argument(
        "--release",
        action="store_true",
        help="Refit with eligible validation groups after selection",
    )
    args = parser.parse_args()
    with np.load(HOME / "data.npz", allow_pickle=False) as data, threadpool_limits(limits=1):
        if json.loads(str(data["config"])) != CONFIG:
            raise ValueError("Regenerate the dataset first")
        if args.release:
            refit(data)
        elif args.test:
            final_test(data)
        else:
            fit(data)

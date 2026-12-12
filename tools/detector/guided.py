"""One timed attempt per explicit start, including background and transitions."""

import csv
import json
from datetime import datetime
from statistics import mean

from core import LABELS, ROOT
from core.detector import Stabilizer

TARGETS = LABELS + ["手勢過渡"]


class Guide:
    def __init__(self, repeats, timeout):
        self.plan = list(range(len(TARGETS))) * repeats
        self.timeout = timeout
        self.rows = []
        self.start = None

    @property
    def done(self):
        return len(self.rows) == len(self.plan)

    @property
    def target(self):
        return None if self.done else self.plan[len(self.rows)]

    def begin(self, now):
        if not self.done and self.start is None:
            self.start = now
            self.filter = Stabilizer()

    def update(self, label, now):
        if self.start is None:
            return
        elapsed = now - self.start
        result = self.filter.update(label, now) if elapsed <= self.timeout else None
        if result is None and elapsed < self.timeout:
            return
        expected = self.target if self.target < 13 else None
        self.rows.append(
            dict(
                target=TARGETS[self.target],
                prediction=LABELS[result] if result is not None else "無穩定結印",
                success=result == expected,
                seconds=round(min(elapsed, self.timeout), 3),
            )
        )
        self.start = None

    def summary(self):
        for target in TARGETS:
            trials = [r for r in self.rows if r["target"] == target]
            if trials:
                hits = [r["seconds"] for r in trials if r["success"]]
                yield dict(
                    target=target,
                    attempts=len(trials),
                    successes=len(hits),
                    rate=round(len(hits) / len(trials), 4),
                    mean_success_seconds=round(mean(hits), 3)
                    if hits and target in LABELS[:13]
                    else None,
                )

    def export(self, settings, directory=ROOT / "reports"):
        directory.mkdir(parents=True, exist_ok=True)
        base = directory / datetime.now().strftime("detector_%Y%m%d_%H%M%S_%f")
        data = dict(
            settings=settings,
            timeout=self.timeout,
            complete=self.done,
            summary=list(self.summary()),
            attempts=self.rows,
        )
        base.with_suffix(".json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8"
        )
        for suffix, rows in [("_summary", data["summary"]), ("_trials", self.rows)]:
            if rows:
                with (directory / (base.name + suffix + ".csv")).open(
                    "x", newline="", encoding="utf-8-sig"
                ) as file:
                    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)
        return base.name

"""Local-only Trainer v0.1.3."""

import argparse
import json
import re
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from core import LABELS, ROOT, RUNS
from tools.trainer.dataset import audit, preview
from tools.trainer.export import export_colab
from tools.trainer.training import curves, environment, read, settings, write

HERE = Path(__file__).resolve().parent
DEFAULT = ROOT / "tools" / "collector" / "dataset"
KEY = secrets.token_urlsafe()
LOCK = threading.Lock()
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


def lookup(name):
    if not re.fullmatch(r"train_[0-9_]+", name) or not (RUNS / name / "job.json").is_file():
        raise ValueError("找不到訓練紀錄")
    return RUNS / name


def history():
    return [
        dict(
            id=p.name,
            **read(p / "job.json"),
            status=read(p / "status.json"),
            summary=read(p / "summary.json"),
        )
        for p in sorted(RUNS.glob("train_*"), reverse=True)
        if (p / "job.json").is_file() and re.fullmatch(r"train_[0-9_]+", p.name)
    ]


def detail(run):
    log = run / "training.log"
    tail = ""
    if log.exists():
        with log.open("rb") as file:
            file.seek(max(0, log.stat().st_size - 2400))
            tail = re.sub(r"\x1b\[[0-9;]*m", "", file.read().decode("utf8", "replace"))
    files = [
        "confusion_matrix.png",
        "confusion_matrix_normalized.png",
        "results.png",
        *[p.name for p in sorted(run.glob("val_batch*_pred.jpg"))],
    ]
    return dict(curves=curves(run), log=tail, plots=[f for f in files if (run / f).is_file()])


class Jobs:
    process = run = report = None

    def __init__(self):
        self.env = environment()

    def active(self):
        if self.process is None:
            return None
        if self.process.poll() is None:
            return self.run.name
        status = read(self.run / "status.json")
        if status.get("state") not in ("已暫停", "失敗", "完成"):
            write(self.run / "status.json", dict(state="失敗", error="程序中止，請查看紀錄"))
        self.process = None
        return None

    def action(self, action, body):
        active = self.active()
        if action == "/state":
            return dict(active=active, history=history(), now=time.time())
        if action == "/audit":
            self.report = audit(Path(body["root"].strip().strip('"') or DEFAULT))
            return self.report
        if action == "/preview":
            if not self.report or self.report["root"] != body["root"]:
                raise ValueError("請重新檢查資料集")
            return preview(self.report, int(body["index"])), "image/jpeg"
        if action == "/detail":
            return detail(lookup(body["id"]))
        if action == "/plot":
            run = lookup(body["id"])
            if not re.fullmatch(
                r"(confusion_matrix(_normalized)?|results)\.png|val_batch\d+_pred\.jpg",
                body["file"],
            ):
                raise ValueError("無效圖表")
            return (run / body["file"]).read_bytes(), "image/png" if body["file"].endswith(
                ".png"
            ) else "image/jpeg"
        if action == "/stop" and active == body.get("id") and active:
            (self.run / "stop").touch()
            return {}
        if active:
            raise ValueError("已有訓練執行中")
        if action == "/export":
            return export_colab(Path(body["root"].strip().strip('"') or DEFAULT))
        if action == "/start":
            if not self.report or self.report["errors"] or body["root"] != self.report["root"]:
                raise ValueError("請先完成資料集檢查")
            cfg = settings(body, self.env["GPU"])
            run = RUNS / datetime.now().strftime("train_%Y%m%d_%H%M%S_%f")
            run.mkdir(parents=True)
            write(run / "job.json", dict(root=body["root"], settings=cfg))
        elif action == "/resume":
            run = lookup(body["id"])
            if (
                read(run / "status.json").get("state") != "已暫停"
                or not (run / "weights" / "last.pt").is_file()
            ):
                raise ValueError("沒有可續訓的檢查點")
            if not (run / "dataset" / "data.yaml").is_file():
                raise ValueError("原訓練資料快照遺失")
            (run / "stop").unlink(missing_ok=True)
        else:
            raise ValueError("無法執行此操作")
        cmd = [sys.executable, "-X", "utf8", "-u", "-m", "tools.trainer.training", str(run)]
        if action == "/resume":
            cmd.append("--resume")
        with (run / "training.log").open("ab") as log:
            self.process = subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        self.run = run
        return {"id": run.name}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.local():
            return self.reply(403, {})
        if self.path == "/init":
            return self.reply(
                200, dict(key=KEY, env=self.server.jobs.env, root=str(DEFAULT), labels=LABELS)
            )
        if self.path not in ASSETS:
            return self.reply(404, {})
        name, mime = ASSETS[self.path]
        self.reply(200, (HERE / "ui" / name).read_bytes(), mime + "; charset=utf-8")

    def do_POST(self):
        if not self.local() or self.headers.get("X-Session") != KEY:
            return self.reply(403, {"error": "請重新整理頁面"})
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 16384:
                raise ValueError("請求大小無效")
            body = json.loads(self.rfile.read(size))
            with LOCK:
                result = self.server.jobs.action(self.path, body)
            if isinstance(result, tuple):
                return self.reply(200, *result)
            self.reply(200, result)
        except (ValueError, OSError, TypeError, KeyError, AttributeError, IndexError) as exc:
            self.reply(400, {"error": str(exc)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.jobs = Jobs()
        url = f"http://127.0.0.1:{server.server_port}/"
        print("NarutoAR Trainer v0.1.3", url, flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

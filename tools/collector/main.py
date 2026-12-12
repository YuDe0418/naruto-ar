"""Shinobi Vision 0.1.2 - local capture service. Requires Python 3.9+."""
import argparse
import base64
import json
import math
import secrets
import struct
import threading
import uuid
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAMES = "Rat Ox Tiger Rabbit Dragon Snake Horse Ram Monkey Bird Dog Boar Clone".split()
SPLITS = ("train", "val", "test")
KEY = secrets.token_urlsafe(32)
LOCK = threading.Lock()


def dimensions(blob):
    """Read dimensions from a browser-generated JPEG frame header."""
    if not blob.startswith(b'\xff\xd8') or not blob.endswith(b'\xff\xd9'):
        raise ValueError("JPEG 格式錯誤")
    p = 2
    while p + 9 < len(blob) and blob[p] == 255:
        tag = blob[p+1]
        size = int.from_bytes(blob[p+2:p+4], 'big')
        if size < 2 or p + size + 2 > len(blob) or tag == 218:
            break
        if tag in (192, 193, 194):
            h, w = struct.unpack('>HH', blob[p+5:p+9])
            if 32 <= min(w,h) and max(w,h) <= 8192:
                return w,h
            break
        p += size + 2
    raise ValueError("找不到有效的 JPEG 尺寸")


def annotation(label, box):
    if label == -1 and box is None:
        return ''
    if not isinstance(box, list) or len(box) != 4 or not all(
        type(n) in (int,float) and math.isfinite(n) and 0 <= n <= 1 for n in box
    ):
        raise ValueError('標註座標格式有誤')
    x,y,r,b = box
    if min(r-x,b-y) < .02:
        raise ValueError('框太小，請重新框選雙手')
    return f'{label} {(x+r)/2:.8f} {(y+b)/2:.8f} {r-x:.8f} {b-y:.8f}\n'


class Dataset:
    def __init__(self, root):
        self.root = Path(root).resolve()
        for s in SPLITS:
            for folder in ('images','labels'):
                (self.root / folder / s).mkdir(parents=True,exist_ok=True)
        # YOLO resolves an omitted path relative to the YAML file.
        yaml = ''.join(f'{s}: images/{s}\n' for s in SPLITS)
        yaml += 'names:\n' + ''.join(f'  {i}: {n}\n' for i,n in enumerate(NAMES))
        config = self.root / 'data.yaml'
        if config.exists() and 'YangWater' in config.read_text(encoding='utf8'):
            raise SystemExit('Old dataset detected. See README.md for import instructions.')
        if not config.exists():
            config.write_text(yaml,encoding='utf8')

    def counts(self):
        result = {}
        for split in SPLITS:
            counts = [0]*(len(NAMES)+1)
            for f in (self.root/'images'/split).glob('sv_*.jpg'):
                ident = f.stem.split('_')[1]
                if ident.isdigit() and int(ident) < len(counts) and (
                    self.root/'labels'/split/(f.stem+'.txt')).is_file():
                    counts[int(ident)] += 1
            result[split] = counts
        return result

    def save(self, data):
        if not isinstance(data, dict):
            raise ValueError("資料格式錯誤")
        split, label, frames = data.get('split'), data.get('label'), data.get('frames')
        if split not in SPLITS or type(label) is not int or not -1 <= label < len(NAMES):
            raise ValueError("未知類別或資料集")
        if not isinstance(frames,list) or not 1 <= len(frames) <= 10:
            raise ValueError('每批可儲存 1 至 10 張')
        batch = datetime.now().strftime('%Y%m%d-%H%M%S')+'_'+uuid.uuid4().hex[:12]
        records = []
        for i,frame in enumerate(frames):
            if not isinstance(frame,dict) or not isinstance(frame.get('image'),str):
                raise ValueError("無影像")
            blob = base64.b64decode(frame['image'],validate=True)
            dimensions(blob)
            txt = annotation(label,frame.get('box'))
            name = f'sv_{label if label>=0 else len(NAMES):02}_{batch}_{i:02}'
            records.append((self.root/'images'/split/(name+'.jpg'),blob))
            records.append((self.root/'labels'/split/(name+'.txt'),txt.encode('ascii')))
        written = []
        try:
            for path,content in records:
                with path.open('xb') as f:
                    written.append(path)
                    f.write(content)
        except OSError:
            for path in written:
                path.unlink(missing_ok=True)
            raise
        return len(frames)


class App(BaseHTTPRequestHandler):
    def reply(self,code,body,kind='application/json'):
        if not isinstance(body,bytes):
            body = json.dumps(body,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Permissions-Policy','camera=(self), microphone=()')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        return self.headers.get('Host') == '127.0.0.1:'+str(self.server.server_port)

    def do_GET(self):
        if not self.local():
            return self.reply(403,{})
        if self.path == '/state':
            with LOCK:
                return self.reply(200,dict(key=KEY,counts=self.server.dataset.counts(),names=NAMES))
        assets = {'/cross.png':('cross.png','image/png'),'/':('index.html','text/html; charset=utf-8'),'/style.css':('style.css','text/css'),
                  '/app.js':('app.js','text/javascript; charset=utf-8'),'/seals.jpeg':('seals.jpeg','image/jpeg')}
        assets['/tracking.js'] = ('tracking.js', 'text/javascript')
        types = {'.mjs':'text/javascript', '.js':'text/javascript',
                 '.wasm':'application/wasm', '.task':'application/octet-stream'}
        for path in (ROOT/'ui'/'mp').iterdir():
            if path.suffix in types and path.is_file():
                assets['/mp/'+path.name] = ('mp/'+path.name, types[path.suffix])
        if self.path not in assets:
            return self.reply(404,{})
        file,kind = assets[self.path]
        self.reply(200,(ROOT/'ui'/file).read_bytes(),kind)

    def do_POST(self):
        if not self.local() or self.path != '/save' or self.headers.get('X-Session') != KEY:
            return self.reply(403,{'error':'請重新開啟本機介面'})
        try:
            size = int(self.headers.get('Content-Length','0'))
            if not 0 < size <= 40*1024*1024:
                raise ValueError('請減少連拍張數')
            data = json.loads(self.rfile.read(size))
            with LOCK:
                n = self.server.dataset.save(data)
                counts = self.server.dataset.counts()
            self.reply(200,dict(saved=n,counts=counts))
        except (ValueError,OverflowError) as e:
            self.reply(400,{'error':str(e)})
        except OSError as e:
            print(e)
            self.reply(500,{'error':'寫入失敗，請檢查資料夾權限及磁碟空間'})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--output',type=Path,default=ROOT/'dataset')
    args = parser.parse_args()
    try:
        server = ThreadingHTTPServer(('127.0.0.1', args.port),App)
    except OSError:
        server = ThreadingHTTPServer(('127.0.0.1',0),App)
    server.dataset = Dataset(args.output)
    url = 'http://127.0.0.1:'+str(server.server_port)+'/'
    print('Shinobi Vision 0.1.2 |',url,'| Ctrl+C to stop',flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

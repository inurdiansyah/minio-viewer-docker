#!/usr/bin/env python3
"""MinIO viewer: daftar file + preview di sidebar kanan. Read-only.
Mengambil data dari rclone (remote 'minio:') dan WebDAV lokal 127.0.0.1:8080."""
import hashlib, http.client, io, json, mimetypes, os, subprocess, sys, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
RCLONE = os.environ.get("RCLONE", os.path.expanduser("~/.local/bin/rclone"))
REMOTE = "minio:"
DAV_HOST, DAV_PORT = os.environ.get("DAV_HOST", "127.0.0.1"), int(os.environ.get("DAV_PORT", "8080"))
BIND = (os.environ.get("VIEWER_HOST", "127.0.0.1"), int(os.environ.get("VIEWER_PORT", "8081")))

CACHE = os.environ.get("CACHE_DIR", os.path.expanduser("~/.cache/minio-viewer"))
os.makedirs(CACHE, exist_ok=True)
THUMB_MAX = 1600
THUMB_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

TEXT_EXT = {".txt", ".md", ".json", ".jsonl", ".csv", ".tsv", ".log", ".yml", ".yaml", ".xml",
            ".py", ".js", ".ts", ".tsx", ".jsx", ".css", ".sql", ".sh", ".toml", ".ini", ".env",
            ".html", ".htm", ".go", ".rs", ".java", ".c", ".h", ".cpp"}


def clean(path: str):
    path = path.strip("/")
    parts = [p for p in path.split("/") if p]
    if any(p in (".", "..") for p in parts):
        return None
    return "/".join(parts)


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "minio-viewer"

    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            b = open(os.path.join(HERE, "index.html"), "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        elif u.path == "/api/list":
            p = clean(q.get("path", [""])[0])
            if p is None:
                return self.send_json({"error": "bad path"}, 400)
            try:
                r = subprocess.run([RCLONE, "lsjson", REMOTE + p, "--fast-list=false"],
                                   capture_output=True, text=True, timeout=60)
            except subprocess.TimeoutExpired:
                return self.send_json({"error": "timeout"}, 504)
            if r.returncode != 0:
                return self.send_json({"error": r.stderr.strip()[-300:]}, 500)
            items = json.loads(r.stdout or "[]")
            out = [{"name": i["Name"], "dir": i["IsDir"], "size": i.get("Size", -1),
                    "mtime": i.get("ModTime", "")} for i in items]
            out.sort(key=lambda x: (not x["dir"], x["name"].lower()))
            self.send_json({"path": p, "items": out})
        elif u.path == "/file":
            p = clean(q.get("path", [""])[0])
            if not p:
                return self.send_json({"error": "bad path"}, 400)
            self.proxy(p, download=q.get("dl", ["0"])[0] == "1")
        elif u.path == "/thumb":
            p = clean(q.get("path", [""])[0])
            if not p:
                return self.send_json({"error": "bad path"}, 400)
            self.thumb(p)
        else:
            self.send_json({"error": "not found"}, 404)

    def thumb(self, p):
        ext = os.path.splitext(p)[1].lower()
        if ext not in THUMB_EXT:
            return self.proxy(p, download=False)
        try:
            c = http.client.HTTPConnection(DAV_HOST, DAV_PORT, timeout=60)
            c.request("HEAD", "/" + urllib.parse.quote(p))
            hr = c.getresponse(); hr.read()
            key = hashlib.sha1((p + "|" + str(hr.getheader("Content-Length")) + "|" + str(hr.getheader("Last-Modified"))).encode()).hexdigest()
            f = os.path.join(CACHE, key + ".webp")
            if not os.path.exists(f):
                c.request("GET", "/" + urllib.parse.quote(p))
                r = c.getresponse(); data = r.read()
                from PIL import Image
                im = Image.open(io.BytesIO(data))
                im.load()
                if max(im.size) > THUMB_MAX:
                    im.thumbnail((THUMB_MAX, THUMB_MAX))
                if im.mode not in ("RGB", "RGBA"):
                    im = im.convert("RGBA" if "A" in im.getbands() or im.mode == "P" else "RGB")
                buf = io.BytesIO(); im.save(buf, "WEBP", quality=80, method=4)
                tmp = f + ".tmp"; open(tmp, "wb").write(buf.getvalue()); os.replace(tmp, f)
            b = open(f, "rb").read()
        except Exception:
            return self.proxy(p, download=False)  # gagal kecilkan: kirim asli
        self.send_response(200)
        self.send_header("Content-Type", "image/webp")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "private, max-age=3600")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "sandbox")
        self.end_headers()
        self.wfile.write(b)

    def proxy(self, p, download):
        hdr = {}
        if self.headers.get("Range"):
            hdr["Range"] = self.headers["Range"]
        try:
            c = http.client.HTTPConnection(DAV_HOST, DAV_PORT, timeout=60)
            c.request("GET", "/" + urllib.parse.quote(p), headers=hdr)
            r = c.getresponse()
        except Exception as e:
            return self.send_json({"error": str(e)}, 502)
        name = os.path.basename(p)
        ext = os.path.splitext(name)[1].lower()
        ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
        if ext in TEXT_EXT:
            ctype = "text/plain; charset=utf-8"  # html/xml/dll jadi teks, tidak dieksekusi
        self.send_response(r.status)
        self.send_header("Content-Type", ctype)
        for h in ("Content-Length", "Content-Range", "Accept-Ranges"):
            if r.getheader(h):
                self.send_header(h, r.getheader(h))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "sandbox")
        if download:
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(name))
        self.end_headers()
        try:
            while True:
                chunk = r.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            c.close()


if __name__ == "__main__":
    ThreadingHTTPServer(BIND, H).serve_forever()

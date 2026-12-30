#!/usr/bin/env python3
"""AITutorAir 内置的本地静态服务：白板 + 活页课本（LiveBook）。

只监听 127.0.0.1 的随机端口，仅用于本机 QWebEngine / 普通浏览器访问，不对外网暴露。
白板通过 `/__board/board.html` 加载，这样白板里的 `<iframe>` 和 LiveBook 的
ES module / 3D 资源都走同源 HTTP，既不依赖 file:// 的跨域限制，也保持纯离线。

路由：
  /__board/*                   → tutor/ 下的 board.html、widgets/、assets/、livebook/catalog.js
  /livebook/*                  → tutor/livebook/dist/（活页课本构建产物）
  /assets/* /books/* /brand/* /audio/* /english/* /pdfjs/* → tutor/livebook/dist/ 对应静态资源
  /physics/* /chemistry/* /math/* /geography/* /english/* → LiveBook 的 SPA 路由回退到 index.html
"""
from __future__ import annotations

import mimetypes
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

TUTOR = Path(__file__).resolve().parent
LIVEBOOK = TUTOR / "livebook"
DIST = LIVEBOOK / "dist"
_BOARD_STATIC = ("board.html", "widgets", "assets", "livebook")
_LB_ROOT_DIRS = ("assets", "books", "brand", "audio", "english", "pdfjs")
_SPA_PREFIXES = ("physics", "chemistry", "math", "geography", "english")

_MIME_EXTRA = {
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".wasm": "application/wasm",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".wav": "audio/wav",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".bcmap": "application/octet-stream",
}

_lock = threading.Lock()
_server: Optional[ThreadingHTTPServer] = None
_port: Optional[int] = None


def _safe_join(base: Path, rel: str) -> Optional[Path]:
    try:
        target = (base / rel.lstrip("/")).resolve()
        base_r = base.resolve()
        if target == base_r or base_r in target.parents:
            return target
    except Exception:
        pass
    return None


class _Handler(BaseHTTPRequestHandler):
    server_version = "AITutorAirLiveBook/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:  # 静默，避免污染 brain/board 日志
        return

    def do_GET(self) -> None:  # noqa: N802
        self._serve(head=False)

    def do_HEAD(self) -> None:  # noqa: N802
        self._serve(head=True)

    def _send(self, code: int, body: bytes = b"", ctype: str = "text/plain; charset=utf-8",
              head: bool = False, cache: str = "no-store") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not head and body:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _file(self, target: Path, head: bool) -> None:
        if not target.exists():
            self._send(404, b"not found", head=head)
            return
        if target.is_dir():
            target = target / "index.html"
            if not target.exists():
                self._send(404, b"not found", head=head)
                return
        try:
            st = target.stat()
            # 大文件（js/音频/图片）允许浏览器缓存；HTML 不缓存，保证更新立刻生效
            ctype = _MIME_EXTRA.get(target.suffix.lower()) or mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            cache = "no-store" if target.suffix.lower() == ".html" else "public, max-age=3600"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(st.st_size))
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if head:
                return
            with target.open("rb") as fh:
                while True:
                    chunk = fh.read(256 * 1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            self._send(500, b"internal error", head=head)

    def _serve(self, head: bool) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parsed.path or "/")
        if path == "/favicon.ico":
            self._send(204, b"", head=head)
            return
        if path in ("/", "/livebook", "/livebook/"):
            self._file(DIST / "index.html", head)
            return

        # 1) 白板静态资源
        if path == "/__board" or path == "/__board/":
            path = "/__board/board.html"
        if path.startswith("/__board/"):
            rel = path[len("/__board/"):]
            first = rel.split("/", 1)[0]
            if first == "widgets":
                target = _safe_join(TUTOR / "widgets", rel[len("widgets/"):]) if "/" in rel else None
            elif first == "assets":
                target = _safe_join(TUTOR / "assets", rel[len("assets/"):]) if "/" in rel else None
            elif first == "livebook":
                target = _safe_join(LIVEBOOK, rel[len("livebook/"):])
            elif rel == "board.html":
                target = TUTOR / "board.html"
            else:
                target = None
            if target is None:
                self._send(404, b"not found", head=head)
            else:
                self._file(target, head)
            return

        # 2) LiveBook 页面
        if path.startswith("/livebook/"):
            rel = path[len("/livebook/"):] or "index.html"
            target = _safe_join(DIST, rel)
            if target is None:
                self._send(404, b"not found", head=head)
            else:
                self._file(target, head)
            return

        # 3) LiveBook 根路径静态资源（Vite 以 base=/ 构建，页面会请求 /assets/... 等）
        first = path.lstrip("/").split("/", 1)[0]
        if first in _LB_ROOT_DIRS:
            target = _safe_join(DIST, path)
            if target is None:
                self._send(404, b"not found", head=head)
            else:
                self._file(target, head)
            return

        # 4) LiveBook SPA 路由（如 /physics/pep/compulsory-1）
        if first in _SPA_PREFIXES:
            self._file(DIST / "index.html", head)
            return

        self._send(404, b"not found", head=head)


def ensure_server() -> Optional[int]:
    """启动（或复用）本地静态服务，返回端口；dist 不存在或端口启动失败时返回 None。"""
    global _server, _port
    with _lock:
        if _server is not None and _port:
            return _port
        if not (DIST / "index.html").exists():
            return None
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
            httpd.daemon_threads = True
            port = int(httpd.server_address[1])
            th = threading.Thread(target=httpd.serve_forever, name="aitutorair-livebook-http", daemon=True)
            th.start()
            _server = httpd
            _port = port
            return port
        except Exception:
            return None


def board_url(port: int) -> str:
    return f"http://127.0.0.1:{int(port)}/__board/board.html"


def livebook_url(port: int, lesson: str = "", book: str = "") -> str:
    base = f"http://127.0.0.1:{int(port)}/livebook/index.html"
    q = f"?book={urllib.parse.quote(book)}" if book else ""
    h = f"#live={urllib.parse.quote(lesson)}" if lesson else ""
    return base + q + h


def stop_server() -> None:
    global _server, _port
    with _lock:
        if _server is not None:
            try:
                _server.shutdown()
            except Exception:
                pass
            _server = None
            _port = None
#!/usr/bin/env python3
"""
Local static HTTP server for Hong Kong Field Flora PWA (app/).
Zero third-party dependencies — uses Python standard library http.server.
"""
import argparse
import functools
import http.server
import mimetypes
import socket
import webbrowser
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent / "app"

# Ensure proper MIME types on Windows (especially .js ES modules & .webmanifest)
mimetypes.add_type("application/javascript; charset=utf-8", ".js")
mimetypes.add_type("text/css; charset=utf-8", ".css")
mimetypes.add_type("application/manifest+json; charset=utf-8", ".webmanifest")
mimetypes.add_type("application/json; charset=utf-8", ".json")
mimetypes.add_type("image/svg+xml", ".svg")


class FloraHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".mjs": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".html": "text/html; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".webmanifest": "application/manifest+json; charset=utf-8",
        ".svg": "image/svg+xml",
    }

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


def get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve Hong Kong Field Flora PWA")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    handler = functools.partial(FloraHandler, directory=str(APP_DIR))
    server = http.server.ThreadingHTTPServer((args.host, args.port), handler)

    local_url = f"http://localhost:{args.port}/"
    lan_ip = get_lan_ip()
    print("=" * 58)
    print("  香港植物誌 · Hong Kong Field Flora (FOHK x FOSZ)")
    print("=" * 58)
    print(f"  電腦瀏覽器網址 : {local_url}")
    print(f"  同 Wi-Fi 手機  : http://{lan_ip}:{args.port}/")
    print("  按 Ctrl+C 停止伺服器")
    print("=" * 58)

    if not args.no_browser:
        webbrowser.open(local_url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n伺服器已停止。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

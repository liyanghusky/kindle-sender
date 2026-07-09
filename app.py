# -*- coding: utf-8 -*-
"""Local web app for kindle-sender — wabi-sabi UI.

    python app.py
starts a small local server and opens a quiet page where you paste (or drop)
text, and either export an EPUB or send it straight to your Kindle mailbox.

Pure standard library; the EPUB/SMTP core lives in kindle_core.py.
"""
import os, sys, json, threading, webbrowser, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import kindle_core as kc


def _res_dir():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _data_dir():
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.expanduser("~"), "Kindle Books")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports")


HERE = _res_dir()
OUT_DIR = _data_dir()
PORT = 8778
UI_FILE = os.path.join(HERE, "ui.html")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, ctype, body):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        return self._send(code, "application/json; charset=utf-8",
                          json.dumps(obj, ensure_ascii=False))

    def do_GET(self):
        route = urllib.parse.urlparse(self.path).path
        if route in ("/", "/index.html"):
            try:
                html = open(UI_FILE, encoding="utf-8").read()
            except Exception as e:
                html = "<h1>UI file missing</h1><p>%s</p>" % e
            return self._send(200, "text/html; charset=utf-8", html)

        if route == "/api/settings":
            s = kc.load_settings()
            s["smtp_pass"] = "*" * 8 if s["smtp_pass"] else ""
            return self._json(200, s)

        if route == "/api/open":
            try:
                os.makedirs(OUT_DIR, exist_ok=True)
                if sys.platform == "win32":
                    os.startfile(OUT_DIR)  # noqa
                return self._json(200, {"ok": True, "path": OUT_DIR})
            except Exception as e:
                return self._json(500, {"error": str(e)})

        return self._send(404, "text/plain", "not found")

    def do_POST(self):
        route = urllib.parse.urlparse(self.path).path
        try:
            n = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
        except Exception as e:
            return self._json(400, {"error": "bad request: %s" % e})

        if route == "/api/settings":
            # keep the stored password when the client sends the mask back
            if payload.get("smtp_pass", "").strip("*") == "":
                payload.pop("smtp_pass", None)
            s = kc.save_settings(payload)
            s["smtp_pass"] = "*" * 8 if s["smtp_pass"] else ""
            return self._json(200, s)

        if route == "/api/book":
            action = payload.get("action", "export")
            try:
                epub, meta = kc.build_epub(payload.get("text", ""),
                                           payload.get("title") or None,
                                           payload.get("author") or None)
            except ValueError:
                return self._json(400, {"error": "empty"})
            fn = kc.safe_filename(meta["title"])

            if action == "export":
                os.makedirs(OUT_DIR, exist_ok=True)
                path = os.path.join(OUT_DIR, fn)
                with open(path, "wb") as f:
                    f.write(epub)
                return self._json(200, {"ok": True, "mode": "export",
                                        "path": path, "meta": meta})

            if action == "send":
                try:
                    kc.send_epub(epub, fn, kc.load_settings())
                except ValueError as e:
                    return self._json(400, {"error": "settings", "detail": str(e)})
                except Exception as e:
                    return self._json(502, {"error": "smtp", "detail": str(e)})
                return self._json(200, {"ok": True, "mode": "send",
                                        "to": kc.load_settings()["kindle_email"],
                                        "meta": meta})

            return self._json(400, {"error": "unknown action"})

        return self._send(404, "text/plain", "not found")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = "http://127.0.0.1:%d/" % PORT
    print("kindle-sender running at %s" % url)
    print("EPUB exports go to: %s" % OUT_DIR)
    print("(close this window to quit)")
    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""Native Windows shell for kindle-sender.

Runs the local server in a background thread and shows the wabi-sabi UI in a
real desktop window (pywebview / Edge WebView2) — no browser tab, no console.
This is the file PyInstaller bundles into Kindle-Sender.exe.
"""
import os, time, threading, urllib.request
from http.server import ThreadingHTTPServer

import app  # reuses Handler, PORT, OUT_DIR, UI_FILE


def _serve():
    httpd = ThreadingHTTPServer(("127.0.0.1", app.PORT), app.Handler)
    httpd.serve_forever()


def main():
    os.makedirs(app.OUT_DIR, exist_ok=True)
    threading.Thread(target=_serve, daemon=True).start()

    url = "http://127.0.0.1:%d/" % app.PORT
    for _ in range(60):
        try:
            urllib.request.urlopen(url, timeout=1); break
        except Exception:
            time.sleep(0.1)

    import webview
    webview.create_window("渡 · Send to Kindle",
                          url, width=880, height=860, min_size=(560, 560))
    webview.start()


if __name__ == "__main__":
    main()

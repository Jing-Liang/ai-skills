#!/usr/bin/env python3
"""
Reusable Desktop (1440x960) + Mobile (390x844) QA gate for static sites.
Checks every route for:
  - 0 uncaught page errors / console errors
  - 0 broken images (img[src] with complete && naturalWidth === 0)
  - 0 mobile horizontal overflow (scrollWidth <= viewportWidth + 1)

Usage:
  python3 qa_verify.py --dist ./dist --routes / /work/ /projects/ /travel/ /about/
"""
import argparse, http.server, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright


def make_handler(directory: str):
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=directory, **kw)
        def log_message(self, *a):
            pass
    return QuietHandler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default="./dist", help="Built static output directory")
    ap.add_argument("--routes", nargs="+", default=["/", "/work/", "/projects/", "/travel/", "/about/"])
    ap.add_argument("--chrome", default="", help="Optional local Chrome executable path")
    args = ap.parse_args()

    dist_abs = os.path.abspath(args.dist)
    if not os.path.isdir(dist_abs):
        sys.exit(f"dist directory not found: {dist_abs}")

    httpd = socketserver.TCPServer(("127.0.0.1", 0), make_handler(dist_abs))
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    errors = []
    launch_kw = {}
    if args.chrome:
        launch_kw["executable_path"] = args.chrome
    elif os.path.exists("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        launch_kw["executable_path"] = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kw)
            for vw, vh, label in [(1440, 960, "DESKTOP"), (390, 844, "MOBILE")]:
                ctx = browser.new_context(viewport={"width": vw, "height": vh})
                pg = ctx.new_page()
                pg.on("pageerror", lambda e, l=label: errors.append(f"[{l}] pageerror: {e}"))
                pg.on("console", lambda m, l=label: errors.append(f"[{l}] console.error: {m.text}") if m.type == "error" else None)

                for route in args.routes:
                    pg.goto(f"http://127.0.0.1:{port}{route}", wait_until="networkidle")
                    pg.wait_for_timeout(150)
                    broken = pg.evaluate(
                        "() => [...document.querySelectorAll('img[src]')]"
                        ".filter(i => i.complete && i.naturalWidth === 0).map(i => i.src)"
                    )
                    sw = pg.evaluate("document.documentElement.scrollWidth")
                    status = "OK"
                    if broken:
                        errors.append(f"[{label}] {route} broken images: {broken}")
                        status = "BROKEN_IMG"
                    if label == "MOBILE" and sw > vw + 1:
                        errors.append(f"[{label}] {route} horizontal overflow: scrollWidth={sw} > {vw}")
                        status = "OVERFLOW"
                    print(f"  {label:7s} {route:14s} scrollWidth={sw:<4} broken={len(broken)} -> {status}")
                ctx.close()
            browser.close()
    finally:
        httpd.shutdown()

    if errors:
        print("\nQA FAILED:")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print("\nQA PASSED: 0 console errors, 0 broken images, 0 mobile overflow!")


if __name__ == "__main__":
    main()

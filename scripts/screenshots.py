import sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
PORT = sys.argv[1] if len(sys.argv) > 1 else "8018"
BASE = f"http://127.0.0.1:{PORT}"
OUT = Path("docs/screenshots"); OUT.mkdir(parents=True, exist_ok=True)
for _ in range(60):
    try: urllib.request.urlopen(BASE + "/api/overview", timeout=2); break
    except Exception: time.sleep(0.5)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 980})
    for n, path in [("overview", "/#/overview"), ("violations", "/#/violations"), ("rules", "/#/rules")]:
        pg.goto(BASE + path, wait_until="networkidle"); pg.wait_for_timeout(600)
        pg.screenshot(path=str(OUT / f"{n}.png")); print("shot", n)
    b.close()

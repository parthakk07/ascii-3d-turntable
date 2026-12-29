#!/usr/bin/env python3
"""
Headless Chrome capture for ascii-3d-turntable.
Modes:
  shots  - capture 8 angles (0..315 deg every 45 deg) + 2x4 contact sheet
  frames - capture all seamless loop frames at --fps
"""
import argparse, os, shutil, subprocess, sys, time
from playwright.sync_api import sync_playwright
from PIL import Image

def find_chrome():
    for cand in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if os.path.exists(cand):
            return cand
    return shutil.which("google-chrome") or shutil.which("chromium")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["shots", "frames"])
    ap.add_argument("--app-dir", required=True, help="Directory containing index.html, app.js, cloud.json")
    ap.add_argument("--out-dir", required=True, help="Directory to write PNG frames or shots")
    ap.add_argument("--contact", default="", help="Output path for 2x4 contact sheet (shots mode)")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--port", type=int, default=8831)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--query", default="", help="Extra query string params (e.g. speed=6&clean=1)")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    srv = subprocess.Popen(
        ["python3", "-m", "http.server", str(args.port)],
        cwd=args.app_dir,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(0.7)
    errs = []
    try:
        with sync_playwright() as p:
            exe = find_chrome()
            launch_kw = {"args": ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader-webgl", "--enable-webgl"]}
            if exe:
                launch_kw["executable_path"] = exe
            browser = p.chromium.launch(**launch_kw)
            page = browser.new_page(viewport={"width": args.width, "height": args.height})
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(str(e)))
            q = f"?capture=1&{args.query}" if args.query else "?capture=1"
            page.goto(f"http://localhost:{args.port}/{q}")
            page.wait_for_function("window.__ready === true", timeout=20000)
            period = float(page.evaluate("getPeriod()"))

            if args.mode == "shots":
                paths = []
                for deg in range(0, 360, 45):
                    t = period * (deg / 360.0)
                    page.evaluate(f"renderLoopAt({t})")
                    page.wait_for_timeout(30)
                    outp = os.path.join(args.out_dir, f"spin-{deg:03d}.png")
                    page.screenshot(path=outp)
                    paths.append(outp)
                    print(f"shot {deg:03d} deg (t={t:.2f}s)")
                if args.contact:
                    tw, th = args.width // 2, args.height // 2
                    sheet = Image.new("RGB", (tw * 2, th * 4), (5, 5, 5))
                    for idx, pth in enumerate(paths):
                        im = Image.open(pth).resize((tw, th), Image.LANCZOS)
                        sheet.paste(im, ((idx % 2) * tw, (idx // 2) * th))
                    os.makedirs(os.path.dirname(os.path.abspath(args.contact)), exist_ok=True)
                    sheet.save(args.contact)
                    print(f"Saved contact sheet: {args.contact}")
            else:
                n_frames = int(round(period * args.fps))
                t0 = time.time()
                for f in range(n_frames):
                    t = f / float(args.fps)
                    page.evaluate(f"renderLoopAt({t})")
                    page.screenshot(path=os.path.join(args.out_dir, f"f{f:04d}.png"))
                    if (f + 1) % 30 == 0 or f == n_frames - 1:
                        print(f"frame {f+1}/{n_frames} ({time.time()-t0:.1f}s)")
            browser.close()
    finally:
        srv.terminate()
    print("console errors:", errs)
    if errs:
        sys.exit(1)

if __name__ == "__main__":
    main()

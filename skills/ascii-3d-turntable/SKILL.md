---
name: ascii-3d-turntable
description: Use when someone wants a 3D object, word, year, or logo made of ASCII/text characters spinning as a seamless looping turntable video or interactive web page.
---

# ASCII 3D Turntable

Build a crisp, shaded 3D point-cloud sculpture rendered entirely out of monospace ASCII characters (WebGL point sprites + glyph atlas) and export it as both a runnable local web page and a seamless looping H.264 MP4 video.

## Prerequisites
- Python 3 with `numpy`, `scipy`, `pillow`, and `playwright`
- Chrome or Chromium (for headless WebGL capture)
- `ffmpeg` and `ffprobe` (for H.264 encoding)
- `curl` or `wget` (to fetch Geist / Geist Mono fonts into the working folder)
- Optional (only for photo-to-3D mode): `rembg`, `onnxruntime`, `torch`, `transformers`

## Workflow

### 1. Define the brief
Pick:
- **Subject**: a word/year (`--text "2027"`), a silhouette/logo PNG (`--image logo.png`), or a side-profile photo (`--photo object.png`).
- **Palette**: near-black `#050505` background, monochrome silver/white characters, and **one** muted accent color (e.g. `#d8b87a` champagne gold, `#4c6b94` muted navy, `#7ea88e` muted sage). No glow, no gradients, no neon.
- **Motion**: full 360-degree linear turntable spin in `period` seconds (default `9.0` s), plus optional animated sub-parts (orbital rings, base clock dial with sweep beacon, or 3D ASCII firework bursts) whose cycles divide `period` evenly.

### 2. Stage the working folder and fetch fonts
Create a working directory (e.g. `out/app`), copy the renderer, and download Geist and Geist Mono into the working folder (never into the skill directory):

```bash
mkdir -p out/app/fonts out/shots
cp scripts/renderer/index.html scripts/renderer/app.js out/app/
bash scripts/get_fonts.sh out/app/fonts
```

If you prefer a different local TTF/OTF font for `--text`, skip `get_fonts.sh` and pass `--font /path/to/font.ttf`. The WebGL renderer automatically falls back to system monospace if Geist Mono is not present in `out/app/fonts/`.

### 3. Build `cloud.json`
**Path A: Text, year, or logo PNG (recommended default)**
```bash
python3 scripts/build_text_cloud.py \
  --text "HELLO" \
  --accent "#d8b87a" \
  --period 6.0 \
  --rings \
  --out out/app/cloud.json
```
Useful flags:
- `--image logo.png` instead of `--text` to extrude any transparent or high-contrast logo PNG.
- `--font /path/to/font.ttf` to use a custom font (defaults to `out/app/fonts/Geist-VariableFont_wght.ttf`).
- `--rings` adds two counter-rotating gyroscopic meridian rings.
- `--dial` adds a 360-degree base clock dial with an orbiting sweep beacon.
- `--fireworks` adds staggered 3D ASCII firework bursts (cycle = `period / 2`).
- `--caption "YOUR CAPTION"` adds an understated monospace micro-caption at the bottom.
- `--depth 0.76 --cell 0.036 --weight 850` tune extrusion thickness, character density, and font weight.

**Path B: Side-profile photo of a physical object**
```bash
python3 scripts/build_photo_cloud.py \
  --photo subject.png \
  --period 9.0 \
  --out out/app/cloud.json
```
Cuts out the subject with `rembg` (u2net), estimates depth with `depth-anything/Depth-Anything-V2-Small-hf`, and builds closed superellipse cross-sections so the 3D form has no holes from any angle.

### 4. Verify 8 angles visually before rendering video
Capture 8 views (every 45 degrees) and a 2x4 contact sheet:

```bash
python3 scripts/capture.py shots \
  --app-dir out/app \
  --out-dir out/shots \
  --contact out/contact.png
```

Open `out/contact.png` and check:
- **Legibility**: subject reads cleanly in 1 second.
- **Edge-on solidity (90 and 270 deg)**: extruded walls are dense with zero holes.
- **Framing**: no rings, ticks, or bursts clip the viewport edges at any angle.
- **Console errors**: must be `[]`.

If anything needs adjustment, tune flags (see `references/style-and-tuning.md`) and re-run steps 3 and 4.

### 5. Capture all loop frames and encode MP4
```bash
python3 scripts/capture.py frames \
  --app-dir out/app \
  --out-dir out/frames \
  --fps 30

bash scripts/encode.sh out/frames out/turntable.mp4 30 22
```

To preview the live interactive page locally:
```bash
cd out/app && python3 -m http.server 8812
# Open http://localhost:8812 (Space: pause, R: replay intro, Up/Down: speed, ?clean=1: hide caption)
```

## Quality Checklist
- [ ] Near-black `#050505` background, monochrome characters, at most one muted accent color.
- [ ] No glow, no gradients, no neon purple/indigo.
- [ ] Solid extruded side walls with zero holes when edge-on.
- [ ] Seamless loop: integer `turns` per `period`, burst `cycle` divides `period`, frames `0 .. period*fps - 1`.
- [ ] Encoded H.264 `yuv420p` MP4 with `+faststart`, under ~15 MB for 1080p.

## Further Reading
- `references/how-it-works.md` for the `cloud.json` schema and WebGL shader internals.
- `references/style-and-tuning.md` for loop math and troubleshooting common artifacts.

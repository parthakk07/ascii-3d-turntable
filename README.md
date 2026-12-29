# ascii-3d-turntable

Turn any word, year, logo PNG, or photo into a shaded 3D ASCII turntable animation and seamless looping MP4.

![A 3D helicopter made of ASCII characters spinning on a turntable](assets/helicopter.gif)

## Install

```bash
npx skills add parthakk07/ascii-3d-turntable
```

### Manual install

Copy `skills/ascii-3d-turntable` into your agent's skills folder:

```bash
# Global
cp -r skills/ascii-3d-turntable ~/.claude/skills/ascii-3d-turntable

# Project
cp -r skills/ascii-3d-turntable .cursor/skills/ascii-3d-turntable
```

## What it can make

- **Word or year**: extrudes any text into thick, 45-degree bevelled 3D ASCII block geometry with solid side walls and optional orbiting rings, clock dial, and 3D ASCII firework bursts.
- **Logo PNG**: extrudes any transparent or high-contrast silhouette PNG into a spinning 3D ASCII sculpture.
- **Photo**: cuts out a side-profile photo, estimates depth, and reconstructs closed superellipse cross-sections into a hole-free 3D ASCII turntable.

Every build outputs both a runnable local WebGL page (`index.html` + `app.js` + `cloud.json`) and a seamless looping H.264 MP4.

## Make a video with it

### With an AI agent

After installing, ask your agent in plain words. For example:

```text
Use ascii-3d-turntable to make a 9 second seamless 1080p loop of "2027" in silver with a muted gold accent, with rings, a clock dial and fireworks.
```

```text
Use ascii-3d-turntable on logo.png and make a 6 second spinning loop with a muted navy accent.
```

```text
Use ascii-3d-turntable on this side photo of my bike and make a 9 second turntable video.
```

The agent builds the 3D character model, checks 8 angles, renders every frame and hands you an MP4 plus a live web page.

### By hand

Run these from inside `skills/ascii-3d-turntable`:

```bash
# 1. working folder, renderer and fonts
mkdir -p out/app/fonts
cp scripts/renderer/index.html scripts/renderer/app.js out/app/
bash scripts/get_fonts.sh out/app/fonts

# 2. build the 3D character model (try --image logo.png or the photo script instead)
python3 scripts/build_text_cloud.py --text "2027" --accent "#d8b87a" --period 9 \
  --rings --dial --fireworks --caption "HAPPY NEW YEAR" --out out/app/cloud.json

# 3. check 8 angles on one contact sheet
python3 scripts/capture.py shots --app-dir out/app --out-dir out/shots --contact out/contact.png

# 4. render the loop and encode the MP4
python3 scripts/capture.py frames --app-dir out/app --out-dir out/frames --fps 30
bash scripts/encode.sh out/frames out/turntable.mp4 30 22
```

Your video is `out/turntable.mp4`. To play with it live, run `cd out/app && python3 -m http.server 8812` and open http://localhost:8812 (Space pauses, R replays the intro, arrow keys change speed).

Tips: keep one muted accent colour on a near-black background, and keep `--period` a whole number of seconds so the loop is seamless.

## Example prompt

```text
Use the ascii-3d-turntable skill to make a 9-second 1080p seamless looping 3D ASCII turntable animation of "2027" in monochrome silver with a muted champagne-gold accent, orbital rings, a midnight dial, and ASCII fireworks.
```

## Requirements

- Python 3 with `numpy`, `scipy`, `pillow`, and `playwright`
- Chrome or Chromium
- `ffmpeg` and `ffprobe`
- `curl` or `wget` (downloads Geist and Geist Mono into your working folder at setup time)
- Optional (photo-to-3D mode only): `rembg`, `onnxruntime`, `torch`, `transformers`

## License

MIT, see [LICENSE](LICENSE).

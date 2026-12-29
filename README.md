# ascii-3d-turntable

Turn any word, year, logo PNG, or photo into a shaded 3D ASCII turntable animation and seamless looping MP4.

![ASCII 3D turntable demo](assets/demo.gif)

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

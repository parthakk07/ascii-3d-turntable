# Style Rules and Tuning Guide

## Visual Language
- **Background**: solid near-black (`#050505`). Never use gradients, vignettes, or bloom/glow filters.
- **Palette**: crisp monochrome white/silver (`#eaeaea`, `#9e9ea5`) with at most **one** muted accent color (for example muted champagne gold `#d8b87a` for celebrations, muted navy `#3d5a80` for aviation/industrial, muted sage `#7ea88e` for botanical/tech). Avoid purple/indigo neon accents.
- **Typography**: bold geometric sans (Geist ExtraBold, weight 850) for extruded 3D text; Geist Mono for the glyph atlas and optional bottom micro-caption.

## Loop Math (Seamless Loops)
For a clip of length `T = period` seconds at `fps` frames per second:
- Total frames = `round(T * fps)`, rendered for `f = 0 .. total_frames - 1` (never include `t = T`, which duplicates `f = 0`).
- Main turntable: exactly 1 full turn (`-2 * pi * t / T`).
- Every spinning sub-part (`turns`): must be a non-zero integer (`1, -2, 3, ...`) so `t = 0` and `t = T` match exactly.
- Every burst cycle (`cycle`): must evenly divide `T` (for example `cycle = T / 2`).
- Twinkle frame counter wraps modulo `round(T * 30)`.

## Fixing Common Artifacts
- **Holes when edge-on (90 / 270 deg)**: decrease `--cell` (e.g. `0.032`) or increase `--depth` so the extruded side walls have dense z-columns.
- **Clipping at top/bottom**: increase `meta.bounds.w` and `meta.bounds.h` in `cloud.json`, or reduce orbital ring radii / tilt angles.
- **Half of a horizontal ring disappears**: static `part 0` is back-face culled. Give horizontal rings upward-facing normals `(0, -1, 0)` when camera pitch is negative, or assign them a two-sided part id.
- **File size over 15 MB**: ASCII frames have high spatial frequency. Encode with `crf=22` (or `23`) and `-maxrate 10M -bufsize 20M`.

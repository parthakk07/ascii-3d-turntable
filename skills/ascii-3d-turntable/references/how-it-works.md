# How the ASCII 3D Turntable Engine Works

## Cloud JSON Schema (`cloud.json`)
Every subject is stored as a compact JSON point cloud:
- `meta`:
  - `title`: page title
  - `cell`: world-space spacing between adjacent character points (default `0.036`)
  - `bounds`: `{ "w": ..., "h": ... }` framing box used to compute the responsive camera scale
  - `period`: seconds per full 360-degree revolution (default `9.0`)
  - `pitch`: camera elevation angle in radians (negative looks slightly down from above, default `-0.15`)
  - `bg`: page background hex (default `#050505`)
  - `caption`: optional uppercase micro-caption rendered in Geist Mono at the bottom
  - `parts`: array of part descriptors:
    - `{ "id": 0, "type": "static" }`: main body (rotates with turntable, back-face culled)
    - `{ "id": 1|2|3, "type": "spin", "hub": [x,y,z], "axis": [ax,ay,az], "turns": int, "trailLag": float, "twoSided": true }`: spins around an arbitrary 3D axis using Rodrigues' rotation formula in the vertex shader
    - `{ "id": 4, "type": "burst", "cycle": float, "gravity": float, "drag": float, "twoSided": true }`: 3D radial particle bursts with drag, gravity droop, and trailing ASCII sparks
- `p`: array of 12-element point tuples:
  `[x, y, z, r, g, b, nx, ny, nz, part, trail, lum]`
  - Coordinate system: `+x` right, `+y` down, `+z` toward viewer.
  - For `part == 4` (bursts), `(x,y,z)` is the burst origin, `(nx,ny,nz)` stores the unnormalized initial 3D velocity vector, `trail` is the spark-tail offset `[0..1]`, and `lum` stores the staggered phase offset `[0..1)`.

## WebGL Glyph Atlas Renderer (`scripts/renderer/app.js`)
1. Builds a horizontal 2D canvas texture atlas containing the luminance ramp `.:-=+*#%@` plus intro/twinkle noise glyphs.
2. Uploads all points once to a single static WebGL vertex buffer (14 floats per point).
3. In the vertex shader:
   - Animates spinning sub-parts (`part 1..3`) and firework bursts (`part 4`).
   - Applies turntable yaw and camera pitch.
   - Back-face culls static points (`dot(n, view) < 0.02`); keeps animated sub-parts two-sided.
   - Computes key light, rim light, and specular highlight, mapping final shaded luminance to one of the 9 ASCII ramp glyphs.
4. In capture mode (`?capture=1`), `window.renderLoopAt(t)` renders deterministic loop frames where yaw, sub-part turns, burst phases, camera bob, and character twinkle all wrap cleanly at `t = period`.

#!/usr/bin/env python3
"""
Build a dense, bevelled 3D ASCII point cloud (cloud.json) from any text/word/year
or a transparent/silhouette logo image.

Examples:
  python3 scripts/build_text_cloud.py --text "HELLO" --out work/app/cloud.json
  python3 scripts/build_text_cloud.py --text "2027" --caption "HAPPY NEW YEAR" --accent "#d8b87a" --rings --dial --fireworks --out work/app/cloud.json
  python3 scripts/build_text_cloud.py --image logo.png --out work/app/cloud.json
"""
import argparse, json, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

def resolve_font(font_arg, out_path):
    if font_arg:
        if os.path.isfile(font_arg):
            return font_arg
        raise FileNotFoundError(
            f"Font not found at '{font_arg}'. Run 'bash scripts/get_fonts.sh out/app/fonts' or pass --font /path/to/font.ttf."
        )
    out_dir = os.path.dirname(os.path.abspath(out_path))
    candidates = [
        os.path.join(out_dir, "fonts", "Geist-VariableFont_wght.ttf"),
        os.path.join("out", "app", "fonts", "Geist-VariableFont_wght.ttf"),
        os.path.join("fonts", "Geist-VariableFont_wght.ttf"),
    ]
    for cand in candidates:
        if os.path.isfile(cand):
            return cand
    raise FileNotFoundError(
        "Geist font not found in working directory. Run 'bash scripts/get_fonts.sh out/app/fonts' first, or pass --font /path/to/font.ttf."
    )

def parse_hex_color(s):
    s = s.strip().lstrip("#")
    if len(s) != 6:
        raise ValueError(f"Expected #RRGGBB hex color, got: {s}")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))

def brighten(col, factor=1.1):
    return tuple(min(255, int(round(c * factor))) for c in col)

def norm3(v):
    l = math.sqrt(v[0]**2 + v[1]**2 + v[2]**2) or 1.0
    return [round(v[0]/l, 5), round(v[1]/l, 5), round(v[2]/l, 5)]

def add_pt(pts, x, y, z, col, nx, ny, nz, part=0, trail=0.0, lum=0.82):
    l = math.sqrt(nx*nx + ny*ny + nz*nz)
    if l > 1e-6:
        nx /= l; ny /= l; nz /= l
    pts.append([
        round(float(x), 4), round(float(y), 4), round(float(z), 4),
        int(col[0]), int(col[1]), int(col[2]),
        round(float(nx), 3), round(float(ny), 3), round(float(nz), 3),
        int(part), round(float(trail), 3), round(float(lum), 3)
    ])

def mask_from_text(text, font_path, weight=850, tracking=26, font_size=340):
    font = ImageFont.truetype(font_path, font_size)
    try:
        font.set_variation_by_axes([weight])
    except Exception:
        pass
    chars = list(text)
    boxes = [font.getbbox(c) for c in chars]
    widths = [max(1, b[2] - b[0]) for b in boxes]
    total_w = sum(widths) + tracking * max(0, len(chars) - 1)
    max_h = max(b[3] - b[1] for b in boxes)
    pad = 40
    W = total_w + pad * 2
    H = max_h + pad * 2
    img = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(img)
    cx = pad
    min_top = min(b[1] for b in boxes)
    for c, b, w in zip(chars, boxes, widths):
        if c == " ":
            cx += int(font_size * 0.35) + tracking
            continue
        draw.text((cx - b[0], pad - min_top), c, fill=255, font=font)
        cx += w + tracking
    return np.array(img) > 127

def mask_from_image(image_path):
    im = Image.open(image_path).convert("RGBA")
    arr = np.array(im)
    alpha = arr[:, :, 3]
    if alpha.min() < 250:
        mask = alpha > 127
    else:
        gray = arr[:, :, :3].mean(axis=2)
        # Auto-detect light-on-dark vs dark-on-light
        border = np.concatenate([gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]]).mean()
        mask = (gray < 127) if border > 127 else (gray > 127)
    return mask

def build_bevelled_mask(pts, mask, target_w, depth, cell, col_accent, y_offset=-0.10):
    col_face = (234, 234, 238)
    col_back = (186, 186, 192)
    col_side = (158, 158, 165)

    ys, xs = np.where(mask)
    if len(xs) == 0:
        raise ValueError("Empty mask: no foreground pixels found.")
    x0, x1 = max(0, xs.min() - 4), min(mask.shape[1], xs.max() + 5)
    y0, y1 = max(0, ys.min() - 4), min(mask.shape[0], ys.max() + 5)
    mask = mask[y0:y1, x0:x1]
    mh, mw = mask.shape

    px_to_world = target_w / mw
    target_h = mh * px_to_world
    half_z = depth * 0.5

    dist_in = ndi.distance_transform_edt(mask)
    gy, gx = np.gradient(ndi.gaussian_filter(dist_in, sigma=1.2))

    step_px = max(1, int(round(cell / px_to_world)))
    bevel_px = max(5.0, 0.085 / px_to_world)
    bevel_z = min(0.078, half_z * 0.25)

    for iy in range(0, mh, step_px):
        for ix in range(0, mw, step_px):
            d = dist_in[iy, ix]
            if d <= 0.5:
                continue
            wx = (ix - mw * 0.5) * px_to_world
            wy = (iy - mh * 0.5) * px_to_world + y_offset
            tex_f = 0.80 + 0.14 * math.sin(wy * 18.0 + wx * 2.5) + 0.05 * math.cos(wx * 9.0)
            tex_b = 0.66 + 0.18 * abs(math.sin(wx * 14.0))

            if d < bevel_px:
                frac = d / bevel_px
                z_val = (half_z - bevel_z) + bevel_z * frac
                nx2, ny2 = -gx[iy, ix], -gy[iy, ix]
                nl = math.hypot(nx2, ny2)
                if nl > 1e-5:
                    nx2 /= nl; ny2 /= nl
                else:
                    nx2, ny2 = 0.0, 0.0
                bnx, bny, bnz = nx2 * 0.707, ny2 * 0.707, 0.707
                add_pt(pts, wx, wy, +z_val, col_accent, bnx, bny, +bnz, part=0, lum=0.92)
                add_pt(pts, wx, wy, -z_val, col_accent, bnx, bny, -bnz, part=0, lum=0.84)
            else:
                add_pt(pts, wx, wy, +half_z, col_face, 0.0, 0.0, +1.0, part=0, lum=tex_f)
                add_pt(pts, wx, wy, -half_z, col_back, 0.0, 0.0, -1.0, part=0, lum=tex_b)

    eroded = ndi.binary_erosion(mask)
    boundary = mask & (~eroded)
    by, bx = np.where(boundary)
    wall_cell = cell * 0.84
    seen_xy = set()
    z_max = half_z - bevel_z
    n_z = max(8, int(round((2.0 * z_max) / wall_cell)))
    z_vals = np.linspace(-z_max, z_max, n_z)

    for iy, ix in zip(by, bx):
        wx = (ix - mw * 0.5) * px_to_world
        wy = (iy - mh * 0.5) * px_to_world + y_offset
        key = (int(round(wx / wall_cell)), int(round(wy / wall_cell)))
        if key in seen_xy:
            continue
        seen_xy.add(key)
        nx2, ny2 = -gx[iy, ix], -gy[iy, ix]
        nl = math.hypot(nx2, ny2)
        if nl < 1e-5:
            continue
        nx2 /= nl; ny2 /= nl
        for zv in z_vals:
            if abs(zv) < 0.045:
                add_pt(pts, wx, wy, zv, col_accent, nx2, ny2, 0.0, part=0, lum=0.90)
            else:
                add_pt(pts, wx, wy, zv, col_side, nx2, ny2, 0.0, part=0, lum=0.72 + 0.12 * math.cos(zv * 10.0))
    return target_h

def add_orbital_rings(pts, cell, col_accent):
    col_bright = brighten(col_accent, 1.1)
    col_silver = (172, 172, 180)
    col_silver_b = (240, 240, 245)

    def make_ring(part_id, radius, tilt_x, tilt_z, col, accent, n_notches):
        cx, sx = math.cos(tilt_x), math.sin(tilt_x)
        cz, sz = math.cos(tilt_z), math.sin(tilt_z)
        def tilt(x, y, z):
            y1 = y * cx - z * sx
            z1 = y * sx + z * cx
            return x * cz - y1 * sz, x * sz + y1 * cz, z1
        n = int(round(2 * math.pi * radius / (cell * 1.3)))
        for i in range(n):
            a = 2 * math.pi * i / n
            ca, sa = math.cos(a), math.sin(a)
            for dy in (-0.018, 0.018):
                px, py, pz = tilt(radius * ca, dy, radius * sa)
                nx, ny, nz = tilt(ca, dy * 6.0, sa)
                add_pt(pts, px, py, pz, col, nx, ny, nz, part=part_id, lum=0.78)
        for k in range(n_notches):
            base_a = 2 * math.pi * k / n_notches
            for tr in (0.0, 0.30, 0.62):
                for da in (-0.025, 0.0, 0.025):
                    a = base_a + da
                    ca, sa = math.cos(a), math.sin(a)
                    for dr in (-0.045, 0.045):
                        rr = radius + dr
                        px, py, pz = tilt(rr * ca, 0.0, rr * sa)
                        nx, ny, nz = tilt(ca, 0.0, sa)
                        add_pt(pts, px, py, pz, accent, nx, ny, nz, part=part_id, trail=tr, lum=0.95)

    make_ring(1, 3.18, 0.29, 0.18, col_accent, col_bright, 6)
    make_ring(2, 3.36, -0.31, -0.20, col_silver, col_silver_b, 8)

def add_dial(pts, cell, col_accent, y_base=1.32, radius=2.82):
    col_dial = (142, 142, 150)
    col_ring_s = (172, 172, 180)
    col_bright = brighten(col_accent, 1.1)
    for r, lum in [(radius, 0.72), (radius - 0.17, 0.62)]:
        n = int(round(2 * math.pi * r / (cell * 1.1)))
        for i in range(n):
            a = 2 * math.pi * i / n
            ca, sa = math.cos(a), math.sin(a)
            add_pt(pts, r * ca, y_base, r * sa, col_dial, 0.0, -1.0, 0.0, part=0, lum=lum)
            add_pt(pts, r * ca, y_base + 0.035, r * sa, col_dial, ca, 0.0, sa, part=0, lum=lum * 0.82)
    for k in range(60):
        a = 2 * math.pi * k / 60.0
        ca, sa = math.cos(a), math.sin(a)
        is_h = (k % 5 == 0)
        is_top = (k == 0)
        r0 = radius - (0.34 if is_top else (0.26 if is_h else 0.18))
        r1 = radius + (0.14 if is_top else (0.08 if is_h else 0.02))
        col = col_bright if is_top else (col_accent if is_h else col_ring_s)
        lum = 0.96 if is_top else (0.88 if is_h else 0.68)
        steps = 8 if is_top else (5 if is_h else 3)
        for s in range(steps):
            rr = r0 + (r1 - r0) * s / max(1, steps - 1)
            add_pt(pts, rr * ca, y_base - (0.025 if is_top else 0.0), rr * sa, col, 0.0, -1.0, 0.0, part=0, lum=lum)
    for tr in (0.0, 0.22, 0.45, 0.70, 0.95):
        for s in range(7):
            rr = radius - 0.30 + 0.44 * (s / 6.0)
            add_pt(pts, rr, y_base - 0.02, 0.0, col_bright, 0.0, -1.0, 0.0, part=3, trail=tr, lum=0.98)

def add_fireworks(pts, col_accent, seed=2027):
    col_bright = brighten(col_accent, 1.1)
    col_silver = (240, 240, 245)
    bursts = [
        (-3.3, -1.45, -1.5, col_bright, 0.00, 1.38),
        ( 3.2, -1.35, -1.4, col_silver, 0.10, 1.32),
        ( 0.2, -1.75, -2.5, col_accent, 0.20, 1.42),
        (-3.0, -1.10,  1.8, col_silver, 0.30, 1.28),
        ( 3.4, -1.45,  1.5, col_bright, 0.40, 1.38),
        (-1.7, -1.65, -2.3, col_silver, 0.50, 1.28),
        ( 2.0, -1.60,  2.1, col_accent, 0.60, 1.32),
        ( 0.0, -1.55,  2.6, col_silver, 0.70, 1.36),
    ]
    golden = math.pi * (3.0 - math.sqrt(5.0))
    rng = np.random.default_rng(seed)
    for bx, by, bz, col, phase, spd in bursts:
        n_rays = 50
        for i in range(n_rays):
            yd = 1.0 - (i / float(n_rays - 1)) * 2.0
            rxy = math.sqrt(max(0.0, 1.0 - yd * yd))
            th = golden * i
            s = spd * (0.58 if (i % 4 == 0) else 1.0) * float(rng.uniform(0.86, 1.14))
            vx, vy, vz = math.cos(th) * rxy * s, yd * s, math.sin(th) * rxy * s
            for tr in (0.0, 0.22, 0.45, 0.70, 0.96):
                pts.append([round(bx,4), round(by,4), round(bz,4), int(col[0]), int(col[1]), int(col[2]),
                            round(vx,4), round(vy,4), round(vz,4), 4, round(tr,3), round(phase,4)])

def main():
    ap = argparse.ArgumentParser(description="Build a bevelled 3D ASCII point cloud from text or a logo image.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="Word, year, or short phrase to extrude in 3D")
    src.add_argument("--image", help="Silhouette or transparent PNG logo to extrude in 3D")
    ap.add_argument("--out", required=True, help="Output cloud.json path")
    ap.add_argument("--font", default="", help="TTF/OTF font path for --text (defaults to <out_dir>/fonts/Geist-VariableFont_wght.ttf)")
    ap.add_argument("--weight", type=int, default=850, help="Variable font weight (default 850)")
    ap.add_argument("--width", type=float, default=5.45, help="World width of extruded subject")
    ap.add_argument("--depth", type=float, default=0.76, help="Extrusion thickness")
    ap.add_argument("--cell", type=float, default=0.036, help="Point spacing in world units")
    ap.add_argument("--accent", default="#d8b87a", help="Single muted accent hex color")
    ap.add_argument("--period", type=float, default=9.0, help="Seconds per full 360 revolution")
    ap.add_argument("--pitch", type=float, default=-0.15, help="Camera pitch in radians")
    ap.add_argument("--caption", default="", help="Optional small Geist Mono bottom caption")
    ap.add_argument("--title", default="", help="HTML document title")
    ap.add_argument("--rings", action="store_true", help="Add dual counter-rotating orbital rings")
    ap.add_argument("--dial", action="store_true", help="Add base clock dial + orbiting sweep beacon")
    ap.add_argument("--fireworks", action="store_true", help="Add 3D ASCII firework bursts")
    args = ap.parse_args()

    col_accent = parse_hex_color(args.accent)
    mask = mask_from_text(args.text, resolve_font(args.font, args.out), weight=args.weight) if args.text else mask_from_image(args.image)

    pts = []
    h = build_bevelled_mask(pts, mask, args.width, args.depth, args.cell, col_accent)
    if args.dial:
        add_dial(pts, args.cell, col_accent)
    if args.rings:
        add_orbital_rings(pts, args.cell, col_accent)
    if args.fireworks:
        add_fireworks(pts, col_accent)

    bw = 9.2 if (args.rings or args.fireworks) else max(6.8, args.width + 1.6)
    bh = 5.1 if (args.rings or args.dial or args.fireworks) else max(3.6, h + 1.6)
    burst_cycle = args.period / 2.0

    parts = [{"id": 0, "type": "static"}]
    if args.rings:
        parts.append({"id": 1, "type": "spin", "hub": [0,0,0], "axis": norm3([0.18, 0.95, 0.25]), "turns": 1, "trailLag": 0.20, "twoSided": True})
        parts.append({"id": 2, "type": "spin", "hub": [0,0,0], "axis": norm3([-0.20, 0.94, -0.27]), "turns": -2, "trailLag": 0.24, "twoSided": True})
    if args.dial:
        parts.append({"id": 3, "type": "spin", "hub": [0, 1.32, 0], "axis": [0, 1, 0], "turns": 3, "trailLag": 0.24, "twoSided": True})
    if args.fireworks:
        parts.append({"id": 4, "type": "burst", "cycle": burst_cycle, "gravity": 0.48, "drag": 1.45, "twoSided": True})

    data = {
        "meta": {
            "title": args.title or (args.text or "ASCII 3D Turntable"),
            "cell": args.cell,
            "bounds": {"w": round(bw, 2), "h": round(bh, 2)},
            "period": args.period,
            "pitch": args.pitch,
            "bg": "#050505",
            "caption": args.caption,
            "parts": parts,
        },
        "p": pts,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"Wrote {args.out}: {len(pts)} points ({os.path.getsize(args.out)/(1024*1024):.2f} MB)")

if __name__ == "__main__":
    main()

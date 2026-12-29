#!/usr/bin/env python3
"""
Build a closed 3D ASCII point cloud (cloud.json) from a side-profile photo of an object.
Pipeline:
  1. Upscale photo and cut out subject with rembg (u2net).
  2. Estimate relative depth with Depth Anything V2 Small (transformers).
  3. Reconstruct closed superellipse cross-sections per image column (mirroring near side
     to far side) with exact analytical surface normals so there are no holes at any angle.

Optional dependencies for photo mode:
  pip install pillow numpy scipy rembg onnxruntime torch transformers

Usage:
  python3 scripts/build_photo_cloud.py --photo subject.png --out work/app/cloud.json
"""
import argparse, json, math, os
import numpy as np
from PIL import Image

def run_cutout_and_depth(photo_path, work_dir, upscale=2):
    os.makedirs(work_dir, exist_ok=True)
    from rembg import remove, new_session
    from transformers import pipeline

    img = Image.open(photo_path).convert("RGB")
    W, H = img.size
    up = img.resize((W * upscale, H * upscale), Image.LANCZOS)
    up_path = os.path.join(work_dir, "up.png")
    up.save(up_path)

    cut = remove(up, session=new_session("u2net"))
    cut_path = os.path.join(work_dir, "cut.png")
    cut.save(cut_path)

    pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device="cpu")
    depth = pipe(up)["predicted_depth"].squeeze().numpy()
    depth_img = Image.fromarray(((depth - depth.min()) / max(1e-6, depth.max() - depth.min()) * 255).astype(np.uint8)).resize(up.size)
    depth_norm = np.array(depth_img, dtype=np.float32) / 255.0
    np.save(os.path.join(work_dir, "depth.npy"), depth_norm)
    return cut, depth_norm

def build_superellipse_cloud(cut_rgba, depth_norm, target_w=6.4, thickness_ratio=0.45, cell=0.036, super_n=2.4):
    arr = np.array(cut_rgba.convert("RGBA"))
    alpha = arr[:, :, 3] > 128
    ys, xs = np.where(alpha)
    if len(xs) == 0:
        raise ValueError("Cutout has no foreground pixels.")
    x0, x1 = xs.min(), xs.max()
    y0, y1 = ys.min(), ys.max()

    arr = arr[y0:y1+1, x0:x1+1]
    alpha = alpha[y0:y1+1, x0:x1+1]
    depth = depth_norm[y0:y1+1, x0:x1+1]
    mh, mw = alpha.shape
    px_to_w = target_w / mw
    step_x = max(1, int(round(cell / px_to_w)))

    pts = []
    for ix in range(0, mw, step_x):
        col_y = np.where(alpha[:, ix])[0]
        if len(col_y) < 4:
            continue
        ya, yb = int(col_y.min()), int(col_y.max())
        cy = 0.5 * (ya + yb)
        ry = max(1.0, 0.5 * (yb - ya)) * px_to_w
        # Modulate section depth gently by median depth in this column
        d_med = float(np.median(depth[col_y, ix]))
        rz = ry * thickness_ratio * (0.85 + 0.30 * d_med)
        wx = (ix - mw * 0.5) * px_to_w

        perim = 2.0 * math.pi * math.sqrt(0.5 * (ry * ry + rz * rz))
        n_ring = max(12, int(round(perim / cell)))
        for k in range(n_ring):
            th = 2.0 * math.pi * k / n_ring
            ct, st = math.cos(th), math.sin(th)
            # Superellipse section in YZ plane
            sy = math.copysign(abs(st) ** (2.0 / super_n), st)
            sz = math.copysign(abs(ct) ** (2.0 / super_n), ct)
            wy = (cy - mh * 0.5) * px_to_w + ry * sy
            wz = rz * sz

            # Sample RGB from nearest valid pixel in this column
            py = int(np.clip(round(cy + (ry / px_to_w) * sy), ya, yb))
            rgb = arr[py, ix, :3]
            lum = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0

            # Analytical outward normal on superellipse
            ny = math.copysign(abs(st) ** (2.0 - 2.0 / super_n), st) / max(ry, 1e-4)
            nz = math.copysign(abs(ct) ** (2.0 - 2.0 / super_n), ct) / max(rz, 1e-4)
            nl = math.hypot(ny, nz) or 1.0
            pts.append([
                round(wx, 4), round(wy, 4), round(wz, 4),
                int(rgb[0]), int(rgb[1]), int(rgb[2]),
                0.0, round(ny / nl, 3), round(nz / nl, 3),
                0, 0.0, round(float(np.clip(lum, 0.15, 0.98)), 3)
            ])
    return pts, mh * px_to_w

def main():
    ap = argparse.ArgumentParser(description="Build a 3D ASCII turntable cloud.json from a photo.")
    ap.add_argument("--photo", required=True, help="Input photo path")
    ap.add_argument("--out", required=True, help="Output cloud.json path")
    ap.add_argument("--work-dir", default="work/photo-prep", help="Scratch directory for cutout and depth")
    ap.add_argument("--width", type=float, default=6.4, help="World width")
    ap.add_argument("--thickness", type=float, default=0.45, help="Depth-to-height ratio of cross-sections")
    ap.add_argument("--cell", type=float, default=0.036, help="Point spacing")
    ap.add_argument("--period", type=float, default=9.0, help="Seconds per full 360 revolution")
    ap.add_argument("--caption", default="", help="Optional bottom caption")
    args = ap.parse_args()

    cut, depth = run_cutout_and_depth(args.photo, args.work_dir)
    pts, h = build_superellipse_cloud(cut, depth, args.width, args.thickness, args.cell)
    data = {
        "meta": {
            "title": os.path.splitext(os.path.basename(args.photo))[0],
            "cell": args.cell,
            "bounds": {"w": round(args.width + 1.4, 2), "h": round(h + 1.4, 2)},
            "period": args.period,
            "pitch": -0.17,
            "bg": "#050505",
            "caption": args.caption,
            "parts": [{"id": 0, "type": "static"}],
        },
        "p": pts,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"Wrote {args.out}: {len(pts)} points")

if __name__ == "__main__":
    main()

#!/usr/bin/env bash
set -euo pipefail
# Usage: bash scripts/encode.sh <frames_dir> <output.mp4> [fps=30] [crf=22]
FRAMES_DIR="${1:?Usage: encode.sh <frames_dir> <output.mp4> [fps] [crf]}"
OUT_MP4="${2:?Usage: encode.sh <frames_dir> <output.mp4> [fps] [crf]}"
FPS="${3:-30}"
CRF="${4:-22}"

mkdir -p "$(dirname "$OUT_MP4")"
ffmpeg -y -framerate "$FPS" -i "$FRAMES_DIR/f%04d.png" \
  -c:v libx264 -preset slow -crf "$CRF" -maxrate 10M -bufsize 20M \
  -pix_fmt yuv420p -movflags +faststart "$OUT_MP4"

ffprobe -v error -show_entries format=duration,size,bit_rate \
  -show_entries stream=width,height,r_frame_rate,codec_name,pix_fmt \
  -of default=noprint_wrappers=1 "$OUT_MP4"

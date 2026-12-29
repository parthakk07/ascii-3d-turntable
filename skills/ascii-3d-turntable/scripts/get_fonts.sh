#!/usr/bin/env bash
set -euo pipefail
# Download Geist and Geist Mono variable fonts into a working folder (not into the skill).
# Usage: bash scripts/get_fonts.sh [dest_dir]
DEST="${1:-out/app/fonts}"
mkdir -p "$DEST"

GEIST_URL="https://raw.githubusercontent.com/google/fonts/main/ofl/geist/Geist%5Bwght%5D.ttf"
GEIST_MONO_URL="https://raw.githubusercontent.com/google/fonts/main/ofl/geistmono/GeistMono%5Bwght%5D.ttf"

fetch() {
  local url="$1"
  local out="$2"
  if [ -s "$out" ]; then
    echo "Already present: $out"
    return 0
  fi
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$url" -o "$out"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$out" "$url"
  else
    echo "Error: curl or wget is required to download fonts." >&2
    exit 1
  fi
  echo "Downloaded: $out"
}

fetch "$GEIST_URL" "$DEST/Geist-VariableFont_wght.ttf"
fetch "$GEIST_MONO_URL" "$DEST/GeistMono-VariableFont_wght.ttf"

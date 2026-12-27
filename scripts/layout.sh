#!/bin/bash
# Draw a layout and pack it:  scripts/layout.sh SCENE.py OUT_DIR [--still T]
#
#   --still T   draw a single frame, at T seconds, for a quick look before the full render
#
# The full render writes OUT_DIR/ref.mp4 (the video model's input), OUT_DIR/truth.json (boxes and events of every frame)
# and OUT_DIR/sheet.jpg (look at it). Needs Blender 5.x, uv and ffmpeg. BLENDER=/path/to/blender picks another Blender.
set -e
case "${1:-}" in -h|--help) sed -n '2,7s/^# \{0,1\}//p' "$0"; exit 0;; esac
[ $# -ge 2 ] || { sed -n '2,7s/^# \{0,1\}//p' "$0"; exit 2; }
S=$1 O=$2; shift 2; D=$(cd "$(dirname "$0")" && pwd); B=${BLENDER:-}
for b in "$(command -v blender || true)" /Applications/Blender.app/Contents/MacOS/Blender "$HOME/Applications/Blender.app/Contents/MacOS/Blender"; do
  [ -n "$B" ] || { [ -x "$b" ] && B=$b; } || true
done
[ -n "$B" ] || { echo "Blender not found; set BLENDER=/path/to/blender" >&2; exit 1; }
[ -f "$S" ] || { echo "no such scene: $S" >&2; exit 1; }
mkdir -p "$O"
[ "${1:-}" = --still ] || rm -rf "$O/rgb" "$O/mask"      # frames of an older version must not mix in
"$B" -b --factory-startup --python-exit-code 3 -P "$D/layout.py" -- "$S" "$O" "$@" > "$O/render.log" 2>&1 || {
  grep -E "Error|line [0-9]|needs|at most" "$O/render.log" || tail -5 "$O/render.log"; exit 1; }
grep DONE "$O/render.log"
if [ "${1:-}" = --still ]; then echo "$O/rgb/$(printf %04d "$(echo "($2*24+0.5)/1" | bc)").png"; exit; fi
uv run --quiet "$D/layout_pack.py" "$O"

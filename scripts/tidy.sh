#!/bin/bash
# Make a painted clip fit its layout again:  scripts/tidy.sh CLIP.mp4 OUT.mp4 LAYOUT_DIR
#
# Cuts the extra last frame, drops the sound the model adds, and tags the colors as BT.709.
# (HappyWan's files carry an sRGB transfer tag, which the hardware decoder on my board refused.)
set -e
case "${1:-}" in -h|--help) sed -n '2,5s/^# \{0,1\}//p' "$0"; exit 0;; esac
[ $# -eq 3 ] || { sed -n '2,5s/^# \{0,1\}//p' "$0"; exit 2; }
N=$(python3 -c 'import json, sys; print(len(json.load(open(sys.argv[1]))["frames"]))' "$3/truth.json")
ffmpeg -v error -y -i "$1" -an -frames:v "$N" -vf "scale=iw:ih:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709" \
  -c:v libx264 -crf 12 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv "$2"
echo "wrote $2, $N frames"

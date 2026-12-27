#!/bin/bash
# The layout and the painted clip next to each other:  scripts/side_by_side.sh LAYOUT.mp4 CLIP.mp4 OUT.gif
set -e
case "${1:-}" in -h|--help) sed -n '2s/^# //p' "$0"; exit 0;; esac
[ $# -eq 3 ] || { sed -n '2s/^# //p' "$0"; exit 2; }
ffmpeg -v error -y -i "$1" -i "$2" -filter_complex "[0:v]fps=12,scale=440:-2:flags=lanczos,setsar=1[a];[1:v]fps=12,scale=440:-2:flags=lanczos,setsar=1[b];[a][b]hstack=shortest=1,split[p][q];[p]palettegen=max_colors=160:stats_mode=diff[r];[q][r]paletteuse=dither=bayer:bayer_scale=4" "$3"
echo "wrote $3"

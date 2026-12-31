#!/usr/bin/env bash
# Render Fill once at physical resolution so the wallpaper daemon can present
# the dither at 1:1. Only the bundled pixel edition uses this display mode.
set -euo pipefail
src=${1:?} w=${2:?} h=${3:?} out=${4:?}
[[ $w =~ ^[1-9][0-9]{0,4}$ && $h =~ ^[1-9][0-9]{0,4}$ && -f $src ]]
(( w*h <= 50000000 ))

# One 4x4 Bayer threshold per output pixel, shared across RGB to keep neutral
# highlights neutral. Eight values per channel give a 512-color palette.
fine='2*mod(X+Y,2)+mod(Y,2)'
coarse='2*mod(floor(X/2)+floor(Y/2),2)+mod(floor(Y/2),2)'
threshold="(0.5+4*($fine)+$coarse)/16"
channel() {
    printf "%s='round(255/7*floor(%s(X,Y)*7/255+%s))'" "$1" "$1" "$threshold"
}
fill="scale=$w:$h:force_original_aspect_ratio=increase:flags=lanczos+accurate_rnd,crop=$w:$h"
# Tighten interpolated contours but cap them to the surrounding 3x3 color
# range. This avoids white rings around the flag and the black lettering.
kernel='0 -2 0 -2 9 -2 0 -2 0'
edges="split=3[a][b][c];[a]erosion[lo];[b]dilation[hi];[c]convolution=$kernel:$kernel:$kernel[edge];[edge][lo][hi]maskedclamp"
dots="geq=$(channel r):$(channel g):$(channel b):i=nearest"
exec ffmpeg -v error -nostdin -n -protocol_whitelist file -i "$src" \
    -vf "format=gbrp,$fill,format=gbrp,$edges,$dots,format=rgb24" \
    -frames:v 1 -compression_level 3 -update 1 "$out"

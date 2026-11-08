#!/usr/bin/env bash
set -euo pipefail
HERE=$(cd -- "$(dirname "$0")" && pwd)
OUTPUT=${1:-/srv/chromium-build/chromium-pen/fixtures}
DURATION=${2:-4}
case "$DURATION" in ''|*[!0-9]*) exit 2 ;; esac
[ "$DURATION" -ge 4 ] && [ "$DURATION" -le 60 ] || exit 2
mkdir -p "$OUTPUT"
cp "$HERE/fixtures/media.html" "$OUTPUT/media.html"
ffmpeg -hide_banner -nostdin -n -f lavfi -i testsrc2=size=1280x720:rate=30 \
  -t "$DURATION" -c:v libx264 -preset ultrafast -profile:v baseline -crf 23 \
  -pix_fmt yuv420p -g 30 -an -movflags +faststart "$OUTPUT/test-720p30.mp4"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames \
  -of json "$OUTPUT/test-720p30.mp4"
sha256sum "$OUTPUT/test-720p30.mp4"

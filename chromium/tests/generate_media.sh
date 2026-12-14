#!/usr/bin/env bash
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
set -euo pipefail
HERE=$(cd -- "$(dirname "$0")" && pwd)
OUTPUT=${1:-/srv/Pb-build/Pb/fixtures}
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

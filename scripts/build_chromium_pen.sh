#!/usr/bin/env bash
# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
set -euo pipefail
PROJECT=$(cd -- "$(dirname "$0")/.." && pwd)
source "$PROJECT/scripts/build-env.sh"
ROOT=$CHROMIUM_PEN_ROOT
SOURCE=${CHROMIUM_SOURCE:-$CHROMIUM_WORK_ROOT/research/chromium/chromium-150}
mkdir -p "$ROOT/logs"
exec 9>"$ROOT/build.lock"
flock -n 9 || { echo 'Another Chromium build owns the shared output' >&2; exit 75; }
source "$PROJECT/chromium/build-support/env.sh"
ROOT_TARGET=//content/shell
TARGETS=(content_shell)
ENGINE=${CHROMIUM_ENGINE:-content_shell}
BUILD_STARTED_NS=$(date +%s%N)
case "$ENGINE" in
  content_shell) ;;
  pen_browser)
    ROOT_TARGET=//pen_browser
    TARGETS=(pen_browser pen_state pen-update-verify)
    python3 "$PROJECT/chromium/stage_embedder.py" "$SOURCE" > "$ROOT/embedder-inputs.json"
    ;;
  *) echo 'Invalid CHROMIUM_ENGINE' >&2; exit 2 ;;
esac
if [[ "${CHROMIUM_NATIVE_TESTS:-0}" = 1 ]]; then
  [[ "$ENGINE" = content_shell ]] || { echo 'Native tests are separate diagnostic targets' >&2; exit 2; }
  ROOT_TARGET=//content/shell:pen_memory_checks
  TARGETS+=(pen_memory_unittests)
  TARGETS+=(pen_memory_pressure_unittests)
fi
if [[ "${CHROMIUM_AUDIO_TESTS:-0}" = 1 ]]; then
  [[ "$ENGINE" = pen_browser ]] || { echo 'Audio module tests require the production configuration' >&2; exit 2; }
  TARGETS+=(services/audio:pen_audio_mixer_tests)
fi
if [[ "${CHROMIUM_CAPTURE_TESTS:-0}" = 1 ]]; then
  [[ "$ENGINE" = pen_browser ]] || { echo 'Capture tests require the production configuration' >&2; exit 2; }
  TARGETS+=(media/capture/video/linux:pen_camera_discovery_tests)
  TARGETS+=(media/capture/video/linux:pen_camera_stream_tests)
  TARGETS+=(third_party/blink/renderer/modules/mediarecorder:pen_recorder_frame_tests)
fi
if [[ "${CHROMIUM_SESSION_TESTS:-0}" = 1 ]]; then
  [[ "$ENGINE" = pen_browser ]] || { echo 'Session tests require the production configuration' >&2; exit 2; }
  TARGETS+=(pen_session_restore_test)
fi
mkdir -p "$ROOT/logs"
python3 "$PROJECT/chromium/verify_source.py" "$SOURCE"
SOURCE_INPUT_SHA=$(sha256sum "$ROOT/logs/source-inputs.json" | cut -d' ' -f1)
python3 "$PROJECT/chromium/build-support/audit_deps.py" --source "$SOURCE" \
  --manifest "${CHROMIUM_DEPS_MANIFEST:-$CHROMIUM_BUILD_ROOT/logs/deps-revisions.json}"
mkdir -p "$SOURCE/out/dictpen-arm64"
cp "$PROJECT/chromium/args.gn" "$SOURCE/out/dictpen-arm64/args.gn"
if [[ "$ENGINE" = pen_browser ]]; then
  sed -i '/^content_shell_\(product_name\|version\|major_version\) = /d' "$SOURCE/out/dictpen-arm64/args.gn"
  printf '\npen_production_embedder = true\n' >> "$SOURCE/out/dictpen-arm64/args.gn"
fi
python3 "$PROJECT/chromium/build-support/run_checked.py" --reserve-gb 20 --cwd "$SOURCE" \
  --log "$ROOT/logs/gn.log" --status "$ROOT/logs/gn.json" -- \
  "$CHROMIUM_BUILD_ROOT/tools/gn/gn" gen out/dictpen-arm64 \
  --root-target="$ROOT_TARGET" --fail-on-unused-args
if [[ "$ENGINE" = pen_browser ]]; then
  python3 "$PROJECT/chromium/verify_embedder_deps.py" \
    --gn "$CHROMIUM_BUILD_ROOT/tools/gn/gn" --source "$SOURCE" \
    --receipt "$ROOT/logs/pen-browser-deps.json"
  audit=$(mktemp -d "$ROOT/logs/ffmpeg.XXXXXXXX")
  python3 -B "$PROJECT/chromium/scripts/audit_ffmpeg_inputs.py" \
    --source "$SOURCE" --output "$audit/inputs.json"
  mv "$audit/inputs.json" "$ROOT/logs/ffmpeg-inputs.json"
  rmdir "$audit"
fi
python3 "$PROJECT/chromium/build-support/run_checked.py" --reserve-gb 20 --cwd "$SOURCE" \
  --log "$ROOT/logs/ninja.log" --status "$ROOT/logs/ninja.json" -- \
  ninja -C out/dictpen-arm64 -j "${JOBS:-6}" "${TARGETS[@]}"
python3 "$PROJECT/chromium/engine_build.py" --root "$ROOT" --source "$SOURCE" --engine "$ENGINE" \
  --expected-source-sha "$SOURCE_INPUT_SHA" --started-ns "$BUILD_STARTED_NS"
file "$SOURCE/out/dictpen-arm64/$ENGINE"
sha256sum "$SOURCE/out/dictpen-arm64/$ENGINE"

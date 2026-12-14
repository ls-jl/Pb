#!/usr/bin/env python3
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
"""Test platform startup policy and keep firmware admission out of Views."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

tests = Path(__file__).resolve().parent
embedder = tests.parent / 'embedder'
firmware = re.compile(r'pen-(gpu-(owner|stock-profile)|boot-readback)\.h|/dev/(mali[0-9]|dma_heap/)|stock-boot-mismatch|/sys/module/(bifrost|pen_gpu)')
device_access = re.compile(
    r'<(?:gio/|alsa/|linux/(?:media|videodev))|org\.(?:bluez|bluealsa)|'
    r'/dev/(?:snd/|video[0-9]|media[0-9]|input/|dri/)|\bsnd_pcm_\w+\s*\(')
for path in sorted([*embedder.glob('pen_window*'), *embedder.glob('pen_audio_routes.*'),
                    *embedder.glob('pen_local_keyboard*')]):
    assert not firmware.search(path.read_text()), f'Firmware decision in Views: {path.name}'
    assert not device_access.search(path.read_text()), f'Direct system device access in Views: {path.name}'
with tempfile.TemporaryDirectory(prefix='pen-platform-startup-') as temp:
    binary = Path(temp) / 'startup'
    subprocess.run(['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I', str(embedder),
                    str(tests / 'pen_platform_startup_test.cc'), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=10,
                   env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Platform startup policy ASan/UBSan and Views boundary passed')

with tempfile.TemporaryDirectory(prefix='pen-host-platform-') as temp:
    binary = Path(temp) / 'touch'
    subprocess.run(['c++', '-std=c++11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                    str(tests / 'host_touch_platform_test.cc'), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=10,
                   env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Host touch publication ASan/UBSan passed')

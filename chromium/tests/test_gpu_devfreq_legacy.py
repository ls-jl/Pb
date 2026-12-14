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
"""Reproduce embedded-profile late release in the actual supplied devfreq core."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_g17_opp_power import function


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root / 'drivers/devfreq/devfreq.c'
    body = function(source.read_text(), 'static void devfreq_dev_release(')
    fixture = Path(__file__).with_name('gpu_devfreq_legacy_release_test.c')
    actors = [Path(__file__), fixture, source, Path(__file__).with_name('test_g17_opp_power.py')]
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-legacy-') as tmp:
        root = Path(tmp)
        (root / 'legacy_devfreq_release.inc').write_text(body)
        binary = root / 'legacy'
        subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
            '-I' + str(root), str(fixture), '-o', str(binary)], check=True, timeout=30)
        for case in ('synchronous', 'late'):
            done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=5,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
            if case == 'late':
                if done.returncode != -6 or 'heap-use-after-free' not in done.stderr:
                    raise RuntimeError('Actual core did not reproduce late embedded-profile access: ' + done.stderr)
            elif done.returncode or done.stderr:
                raise RuntimeError('Synchronous control failed: ' + done.stderr)
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p, h in inputs.items())
    print(json.dumps(dict(inputs_sha256=inputs, actual_core_release_sha256=hashlib.sha256(body.encode()).hexdigest(),
        synchronous_control_passed=True, late_embedded_profile_use_after_free_reproduced=True,
        held_device_reference_and_kernel_services_mocked=True, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()

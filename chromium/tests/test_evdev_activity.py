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
"""Actual diagnostic counters/read paths; real device admission stays on-device."""
from pathlib import Path
import subprocess
import tempfile

project=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='evdev-activity-') as temporary:
    root=Path(temporary);cli=root/'activity';test=root/'test'
    flags=['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fno-pie','-no-pie']
    subprocess.run([*flags,str(project/'tools/diagnostics/pen_evdev_activity.c'),'-o',str(cli)],check=True,timeout=30)
    subprocess.run([*flags,'-fsanitize=address,undefined','-fno-omit-frame-pointer',
        str(Path(__file__).with_name('evdev_activity_test.c')),'-o',str(test)],check=True,timeout=30)
    subprocess.run([str(test)],check=True,timeout=5)
    for args in ([],['0','hyn_ts','/dev/input/by-path/hyn_ts'],
                 ['601','hyn_ts','/dev/input/by-path/hyn_ts'],
                 ['1x','hyn_ts','/dev/input/by-path/hyn_ts'],
                 ['1','hyn_ts','/dev/input/event0'],
                 ['1','hyn_ts','/dev/input/by-path/../event0'],
                 ['1','bad"name','/dev/input/by-path/hyn_ts']):
        result=subprocess.run([str(cli),*args],text=True,capture_output=True,timeout=2)
        assert result.returncode==2 and result.stdout=='',(args,result)
print('Activity CLI rejects invalid duration/name/path before device access; no hardware acceptance inferred')

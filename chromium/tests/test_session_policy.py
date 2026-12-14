# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Reject invalid package deadlines before runtime lookup or device changes."""
from pathlib import Path
import subprocess
import sys

project = Path(__file__).resolve().parents[2]
for flags in (['--diagnostic-timeout-seconds','15'],
              ['--diagnostics','--diagnostic-timeout-seconds','14'],
              ['--capture','--diagnostic-timeout-seconds','3601'],
              ['--capture','--diagnostic-timeout-seconds','-1'],
              ['--capture','--diagnostic-timeout-seconds','15.5']):
    result = subprocess.run([sys.executable,str(project/'chromium/build_miniapp.py'),
        '--without-log-upload','--runtime','/missing-native-lifetime-fixture',*flags],text=True,capture_output=True)
    assert result.returncode == 2 and 'diagnostic' in result.stderr
    assert 'FileNotFoundError' not in result.stderr,result.stderr
print('Session packaging preflight: invalid and ordinary timed launches rejected')

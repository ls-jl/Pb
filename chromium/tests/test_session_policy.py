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

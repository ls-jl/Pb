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

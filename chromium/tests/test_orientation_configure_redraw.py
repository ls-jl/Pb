"""Replay the production Wayland patch and execute its latch under sanitizers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
UNIT='ui/ozone/platform/wayland/host/wayland_window.cc'
PATCH=ROOT/'chromium/patches/0950-complete-state-only-wayland-configures.patch'
ORIGINAL='25d77fb93db5557e237a4f2d293a237c92aa74f7e4ab731075d7155743cf0f6c'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=Path(os.environ.get(
        'CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150')))
    args=parser.parse_args()
    if not args.source.is_dir():
        print('SKIP configure redraw: pinned Chromium checkout unavailable');return
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    revision=json.loads((ROOT/'chromium/sources.json').read_text())['chromium']['revision']
    original=subprocess.check_output(['git','-C',str(args.source),'show',revision+':'+UNIT],
        env=dict(os.environ,GIT_NO_LAZY_FETCH='1'))
    assert hashlib.sha256(original).hexdigest()==ORIGINAL
    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
    with tempfile.TemporaryDirectory(prefix='pen-configure-redraw-') as temporary:
        temp=Path(temporary);unit=temp/UNIT;unit.parent.mkdir(parents=True)
        unit.write_bytes(original)
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=temp,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=temp,check=True)
        for name,text in [('baseline',original.decode()),('patched',unit.read_text())]:
            (temp/'latch.inc').write_text(method(text,'void WaylandWindow::LatchStateRequest(')+'\n')
            binary=temp/name
            subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-O1','-g',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(temp),
                str(ROOT/'chromium/tests/wayland_configure_redraw_test.cc'),'-o',str(binary)],check=True)
            subprocess.run([str(binary)]+(['control'] if name=='baseline' else []),check=True,env=env)
            if name=='baseline':
                failed=subprocess.run([str(binary)],capture_output=True,text=True,env=env)
                assert failed.returncode==-signal.SIGABRT and 'w.redraws==1' in failed.stderr
    print('state-only configure: baseline reproduced; 20 no-input completions, bounded redraw and lifetime checks passed')

if __name__=='__main__':main()

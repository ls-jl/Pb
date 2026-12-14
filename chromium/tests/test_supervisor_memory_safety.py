# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real supervisor under injected meminfo; no production injection switches."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from supervisor_runtime_fixture import stage_runtime_boundary

PROJECT=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pen-memory-supervisor-') as temporary:
    root=Path(temporary);(root/'lib').mkdir();stage_runtime_boundary(root)
    def program(name,body):
        path=root/name;path.write_text(body);path.chmod(0o755)
    program('weston','''#!/usr/bin/python3
import os,socket,signal,time
from pathlib import Path
path=Path(os.environ['XDG_RUNTIME_DIR'])/'pen-chromium'
server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);server.bind(str(path))
signal.signal(signal.SIGTERM,lambda *_:exit(0))
while True:time.sleep(.02)
''')
    program('pen_browser','''#!/usr/bin/python3
import os,sys,time
from pathlib import Path
var=Path(os.environ['CHROMIUM_VAR_DIR'])
session=os.environ['CHROMIUM_SESSION_ID']
generation=int(next(a.split('=',1)[1] for a in sys.argv if a.startswith('--pen-control-generation=')))
control=int(next(a.split('=',1)[1] for a in sys.argv if a.startswith('--pen-control-fd=')))
deadline=time.monotonic()+1
while int(Path('/proc/self/oom_score_adj').read_text())<800 and time.monotonic()<deadline:time.sleep(.01)
assert int(Path('/proc/self/oom_score_adj').read_text())>=800
ready=Path(os.environ['XDG_RUNTIME_DIR'])/'browser-ready'
ready.write_text(session+'\\n'+str(generation)+'\\n'+str(os.getpid()));ready.chmod(0o600)
(var/'holding').write_text(str(os.getpid()))
data=b''
while len(data)<41:
    try:
        part=os.read(control,41-len(data))
        if not part:raise RuntimeError('stop channel closed')
        data+=part
    except BlockingIOError:time.sleep(.01)
assert data==b'PEN\\x01\\x01'+session.encode()+generation.to_bytes(4,'little')
(var/'drained').write_text('1')
if os.environ.get('MEMORY_FLUSH_FAILURE')=='1':sys.exit(76)
''')
    wrapper=root/'memory-reader.cc'
    wrapper.write_text('''
#include <cstdarg>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <sys/types.h>
extern "C" int __real_open(const char*,int,...);
extern "C" int __wrap_open(const char* path,int flags,...) {
  mode_t mode=0;
  if(flags&O_CREAT){va_list args;va_start(args,flags);mode=va_arg(args,mode_t);va_end(args);}
  if(!std::strcmp(path,"/proc/meminfo")) {
    if(const auto* fixture=std::getenv("MEMORY_READER_FIXTURE")) path=fixture;
  }
  return __real_open(path,flags,mode);
}
''')
    subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror','-DPEN_SUPERVISOR_HOST_TEST',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(PROJECT/'chromium/embedder'),
        str(PROJECT/'chromium/runtime/pen-supervisor.cc'),str(PROJECT/'chromium/embedder/pen_exit.cc'),
        str(PROJECT/'chromium/embedder/pen_control.cc'),str(wrapper),'-Wl,--wrap=open',
        '-pthread','-lsqlite3','-o',str(root/'browser-supervisor')],check=True,timeout=90)
    subprocess.run(['cc','-std=c11',str(PROJECT/'jsapi/tools/browser-spawn.c'),'-o',str(root/'browser-spawn')],check=True,timeout=30)
    base={k:v for k,v in os.environ.items() if not k.startswith('CHROMIUM_')}
    base.update(CHROMIUM_GPU_MODE='off',CHROMIUM_MPP_MODE='off',CHROMIUM_DRM_DEVICE='/dev/dri/card2',
        CHROMIUM_OUTPUT_MODE='cooperative',CHROMIUM_PEN_GPU_LIBRARY_SCOPE='scoped',CHROMIUM_TEST_TIMEOUT='0',
        CHROMIUM_DIAGNOSTIC_NO_SANDBOX='1',CHROMIUM_PANEL_WIDTH='960',CHROMIUM_PANEL_HEIGHT='266',
        CHROMIUM_PANEL_ROTATION='270',CHROMIUM_SCANOUT_X='107',CHROMIUM_SCANOUT_Y='0',
        ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
    for name,available,swap,trip in [('sustained',4096,0,True),('old-immediate',20000,10000,False),
                                     ('flush-failure',1024,0,True),('ram-headroom',20000,0,False),
                                     ('swap-headroom',20000,200000,False),('invalid',None,None,False)]:
        var=root/name;var.mkdir(mode=0o700)
        session='a'*32
        marker=var/'browser-session';marker.write_text(session);marker.chmod(0o600)
        memory=var/'meminfo'
        memory.write_text('invalid\n' if available is None else
            f'MemTotal: 1048576 kB\nMemAvailable: {available} kB\nSwapTotal: 524284 kB\nSwapFree: {swap} kB\n')
        env=dict(base,CHROMIUM_VAR_DIR=str(var),CHROMIUM_SESSION_ID=session,MEMORY_READER_FIXTURE=str(memory))
        if name=='flush-failure':env['MEMORY_FLUSH_FAILURE']='1'
        began=time.monotonic()
        child=subprocess.Popen([str(root/'browser-spawn'),str(os.getpid()),str(root),'about:blank'],
            env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            if not trip:
                deadline=time.monotonic()+5
                while not (var/'holding').exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.02)
                assert (var/'holding').exists() and child.poll() is None
                time.sleep(.7);assert child.poll() is None
                child.terminate()
            _,error=child.communicate(timeout=22)
            expected=76 if name=='flush-failure' else 137 if trip else 143
            assert child.returncode==expected,(name,child.returncode,error)
            receipt=json.loads((var/'browser-exit.json').read_text())
            assert receipt['reason']==('crash' if name=='flush-failure' else 'memory_pressure' if trip else 'host_stop'),receipt
            assert receipt['shutdown']==('exited_with_error' if name=='flush-failure' else 'orderly'),receipt
            assert (var/'drained').read_text()=='1'
            assert not list(root.glob('ipc-*'))
            if name=='sustained':assert time.monotonic()-began>=10
            assert 'retrying CPU' not in error and 'retrying firmware' not in error
            assert 'AddressSanitizer' not in error and 'runtime error:' not in error
        finally:
            if child.poll() is None:child.terminate();child.communicate(timeout=10)
print('Supervisor memory containment: real control drain, OOM preference, emergency/missing samples and no restart passed')

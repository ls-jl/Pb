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
"""Execute the real native supervisor/helper; only UI children are fixtures."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from supervisor_runtime_fixture import stage_runtime_boundary

PROJECT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    (root/'lib').mkdir()
    stage_runtime_boundary(root)
    def program(name, source):
        path=root/name;path.write_text(source);path.chmod(0o755)
    program('weston', '''#!/usr/bin/python3
import os,signal,socket,time
from pathlib import Path
path=Path(os.environ['XDG_RUNTIME_DIR'])/'pen-chromium'
server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);server.bind(str(path))
if os.environ.get('LIFETIME_UNKNOWN_IPC')=='1':(path.parent/'unknown').write_text('retain')
signal.signal(signal.SIGTERM,lambda *_:exit(0))
while True:time.sleep(.02)
''')
    program('pen_browser', '''#!/usr/bin/python3
import os,sys,time
from pathlib import Path
var=Path(os.environ['CHROMIUM_VAR_DIR']);count=var/'count'
n=int(count.read_text())+1 if count.exists() else 1;count.write_text(str(n))
if os.environ.get('LIFETIME_RESTART')=='1' and n<3:time.sleep(.1);sys.exit(73 if n==1 else 75)
if os.environ.get('LIFETIME_PRESENTED','1')=='1':
    generation=int(next(arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--pen-control-generation=')))
    ready=Path(os.environ['XDG_RUNTIME_DIR'])/'browser-ready'
    ready.write_text(os.environ['CHROMIUM_SESSION_ID']+'\\n'+str(generation)+'\\n'+str(os.getpid()));ready.chmod(0o600)
(var/'holding').write_text(str(os.getpid()))
fd=int(next(arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--pen-control-fd=')))
data=b''
while len(data)<41:
    try:data+=os.read(fd,41-len(data))
    except BlockingIOError:time.sleep(.01)
generation=int(next(arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--pen-control-generation=')))
assert data==b'PEN\\x01\\x01'+os.environ['CHROMIUM_SESSION_ID'].encode()+generation.to_bytes(4,'little')
(var/'drained').write_text('1')
if os.environ.get('LIFETIME_FLUSH_FAILURE')=='1':sys.exit(76)
''')
    binary=root/'browser-supervisor';helper=root/'browser-spawn'
    subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror','-DPEN_SUPERVISOR_HOST_TEST',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(PROJECT/'chromium/embedder'),
        str(PROJECT/'chromium/runtime/pen-supervisor.cc'),str(PROJECT/'chromium/embedder/pen_exit.cc'),
        '-pthread','-lsqlite3','-o',str(binary)],check=True)
    subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(PROJECT/'jsapi/tools/browser-spawn.c'),'-o',str(helper)],check=True)
    base=dict(os.environ,CHROMIUM_GPU_MODE='off',CHROMIUM_MPP_MODE='off',
        CHROMIUM_DRM_DEVICE='/dev/dri/card2', CHROMIUM_OUTPUT_MODE='cooperative',CHROMIUM_PEN_GPU_LIBRARY_SCOPE='scoped',
        CHROMIUM_DIAGNOSTIC_NO_SANDBOX='1',CHROMIUM_PANEL_WIDTH='960',CHROMIUM_PANEL_HEIGHT='266',
        CHROMIUM_PANEL_ROTATION='270',CHROMIUM_SCANOUT_X='107',CHROMIUM_SCANOUT_Y='0',
        ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
    for key in ('CHROMIUM_TEST_TIMEOUT','CHROMIUM_GPU_STARTUP_OVERRIDE'):
        base.pop(key,None)
    def environment(name, **extra):
        var=root/name;var.mkdir(mode=0o700)
        (var/'browser-session').write_text('a'*32);(var/'browser-session').chmod(0o600)
        return var,dict(base,CHROMIUM_VAR_DIR=str(var),CHROMIUM_SESSION_ID='a'*32,**extra)
    # Removed import switches are rejected at the real supervisor URL gate,
    # including when forwarded by the parent-bound spawn helper.
    for index,option in enumerate(('--pen-import-wpe-db=/unused-legacy-database','--import-wpe-data')):
        var,env=environment('removed-import-'+str(index),CHROMIUM_TEST_TIMEOUT='15')
        for command in ([str(binary),option],[str(helper),str(os.getpid()),str(root),option]):
            done=subprocess.run(command,env=env,text=True,capture_output=True,timeout=5)
            assert done.returncode==2,(done.returncode,done.stderr)
            assert not (var/'count').exists() and not list(root.glob('ipc-*'))
    # A real 15s expiry must request an orderly stop, not masquerade as Home.
    var,env=environment('bounded',CHROMIUM_TEST_TIMEOUT='15',LIFETIME_RESTART='1')
    began=time.monotonic()
    done=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=25)
    assert done.returncode==124,(done.returncode,done.stderr)
    assert 14.5<=time.monotonic()-began<23
    receipt=json.loads((var/'browser-exit.json').read_text())
    assert receipt['reason']=='diagnostic_timeout' and receipt['shutdown']=='orderly',receipt
    assert (var/'count').read_text()=='3' and (var/'drained').read_text()=='1'
    assert not list(root.glob('ipc-*'))
    # Explicit zero and absent timeout both use a real parent-bound helper.
    for name,extra in (('zero',{'CHROMIUM_TEST_TIMEOUT':'0'}),('ordinary',{}),
                       ('flush-failure',{'LIFETIME_FLUSH_FAILURE':'1'}),
                       ('flush-before-ready',{'LIFETIME_FLUSH_FAILURE':'1','LIFETIME_PRESENTED':'0'})):
        var,env=environment(name,**extra)
        child=subprocess.Popen([str(helper),str(os.getpid()),str(root),'about:blank'],env=env,
            text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            deadline=time.monotonic()+5
            ready=extra.get('LIFETIME_PRESENTED','1')=='1'
            while (not (var/'holding').exists() or (ready and not (var/'browser-ready').exists())) and child.poll() is None and time.monotonic()<deadline:time.sleep(.02)
            assert child.poll() is None and (var/'holding').exists()
            child.terminate();_,error=child.communicate(timeout=10)
            expected=76 if extra.get('LIFETIME_FLUSH_FAILURE')=='1' else 143
            assert child.returncode==expected,(child.returncode,error)
            receipt=json.loads((var/'browser-exit.json').read_text())
            assert receipt['everReady'] is ready,receipt
            assert receipt['reason']==(('crash' if ready else 'start_failed') if expected==76 else 'host_stop'),receipt
            assert receipt['shutdown']==('exited_with_error' if expected==76 else 'orderly')
            assert not list(root.glob('ipc-*'))
        finally:
            if child.poll() is None:child.kill();child.communicate()
    var,env=environment('no-parent',CHROMIUM_TEST_TIMEOUT='0')
    done=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert done.returncode==2 and 'parent-death' in done.stderr,(done.returncode,done.stderr)
    assert not (var/'count').exists()
    # An untimed browser must also drain when its actual MiniApp-like parent dies.
    assert ctypes.CDLL(None).prctl(36,1,0,0,0)==0  # Adopt only this test's descendants.
    var,env=environment('parent-death',CHROMIUM_TEST_TIMEOUT='0')
    parent_source='''
import os,subprocess,sys,time
from pathlib import Path
root=Path(sys.argv[1]);var=Path(os.environ['CHROMIUM_VAR_DIR'])
with (var/'supervisor.log').open('w') as log:
    child=subprocess.Popen([str(root/'browser-spawn'),str(os.getpid()),str(root),'about:blank'],stdout=log,stderr=log)
    deadline=time.monotonic()+5
    while not (var/'holding').exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.02)
    assert (var/'holding').exists() and child.poll() is None
    print(child.pid,flush=True)
'''
    parent=subprocess.run([sys.executable,'-c',parent_source,str(root)],env=env,text=True,capture_output=True,check=True,timeout=8)
    adopted=int(parent.stdout.strip());status=None
    try:
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            waited,value=os.waitpid(adopted,os.WNOHANG)
            if waited:status=value;break
            time.sleep(.02)
        assert status is not None and os.waitstatus_to_exitcode(status)==143,status
        receipt=json.loads((var/'browser-exit.json').read_text())
        assert receipt['reason']=='host_stop' and receipt['shutdown']=='orderly',receipt
        assert (var/'drained').read_text()=='1' and not list(root.glob('ipc-*'))
        assert 'AddressSanitizer' not in (var/'supervisor.log').read_text()
    finally:
        if status is None:
            os.kill(adopted,15)
            os.waitpid(adopted,0)
    # Clean-up failure must not be relabeled as a successful diagnostic stop.
    var,env=environment('bad-cleanup',CHROMIUM_TEST_TIMEOUT='15',LIFETIME_UNKNOWN_IPC='1')
    done=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=25)
    assert done.returncode==93,(done.returncode,done.stderr)
    receipt=json.loads((var/'browser-exit.json').read_text())
    assert receipt['code']==93 and receipt['reason']!='diagnostic_timeout'
    assert list(root.glob('ipc-*/unknown')),'The native owner erased an unknown IPC entry'
print('Native session lifetime: expiry, 73/75 budget, real parent death, flush and cleanup failures passed')

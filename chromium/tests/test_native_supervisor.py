#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the real native supervisor; only its children are fixture programs."""
import json
import os
import re
from pathlib import Path
import subprocess
import sqlite3
import shutil
import sys
import tempfile
import time
import argparse
import ctypes
import hashlib
import signal
from supervisor_runtime_fixture import stage_runtime_boundary

PROJECT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', type=Path, default=PROJECT/'chromium/runtime/pen-supervisor.cc')
parser.add_argument('--startup-url-only', action='store_true')
parser.add_argument('--gpu-probe-only', action='store_true')
parser.add_argument('--native-gpu-owner-only', action='store_true')
parser.add_argument('--refresh-only', action='store_true')
parser.add_argument('--output', type=Path)
options = parser.parse_args()
assert sum((options.startup_url_only, options.gpu_probe_only, options.native_gpu_owner_only,
            options.refresh_only)) <= 1, 'Select one isolated supervisor trial'
supervisor_source_sha = hashlib.sha256(options.source.read_bytes()).hexdigest()
evidence_header = PROJECT/'chromium/shared/pen-run-evidence.h'
supervisor_inputs = {'supervisor': supervisor_source_sha,
    'chromium/shared/pen-run-evidence.h': hashlib.sha256(evidence_header.read_bytes()).hexdigest()}
platform_headers = [name for name in ('chromium/runtime/pen-platform-startup.h',
    'chromium/runtime/pen-firmware-mali.h') if (PROJECT/name).exists()]
for name in platform_headers:
    supervisor_inputs[name] = hashlib.sha256((PROJECT/name).read_bytes()).hexdigest()
def unchanged_sources():
    actual = {'supervisor': hashlib.sha256(options.source.read_bytes()).hexdigest(),
        'chromium/shared/pen-run-evidence.h': hashlib.sha256(evidence_header.read_bytes()).hexdigest()}
    for name in platform_headers:
        actual[name] = hashlib.sha256((PROJECT/name).read_bytes()).hexdigest()
    assert actual == supervisor_inputs, 'Supervisor/evidence helper changed during trial'
    return actual
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    var = root / 'var'
    var.mkdir(mode=0o700)
    (root / 'lib').mkdir()
    stage_runtime_boundary(root, gpu=True)
    def private(name, value):
        path = var / name
        path.write_text(value)
        path.chmod(0o600)
    def program(name, value):
        path = root / name
        path.write_text(value)
        path.chmod(0o755)
    session = 'a' * 32
    private('browser-session', session)
    program('run.sh', '#!/bin/sh\nexit 99\n')
    program('weston', '''#!/usr/bin/python3
import os, signal, socket, time
from pathlib import Path
import json
with (Path(os.environ['CHROMIUM_VAR_DIR'])/'weston-driver-search').open('a') as log:
    log.write(json.dumps({key:os.environ.get(key) for key in (
        'GBM_DRIVERS_PATH','LIBGL_DRIVERS_PATH','GBM_BACKENDS_PATH',
        '__EGL_VENDOR_LIBRARY_DIRS','__EGL_VENDOR_LIBRARY_FILENAMES')})+'\\n')
with (Path(os.environ['CHROMIUM_VAR_DIR'])/'weston-visibility').open('a') as log:
    log.write(os.environ.get('CHROMIUM_VISIBILITY_COPY_ROOT','direct')+'\\n')
with (Path(os.environ['CHROMIUM_VAR_DIR'])/'weston-reader').open('a') as log:
    log.write(os.environ.get('CHROMIUM_VISIBILITY_READER_ROOT','direct')+'\\n')
with (Path(os.environ['CHROMIUM_VAR_DIR'])/'weston-gpu-reader').open('a') as log:
    log.write(os.environ.get('CHROMIUM_VISIBILITY_GPU_ROOT','direct')+'\\n')
with (Path(os.environ['CHROMIUM_VAR_DIR'])/'weston-rga').open('a') as log:
    log.write(os.environ.get('CHROMIUM_RGA_OUTPUT_ROOT','direct')+'\\n')
with (Path(os.environ['CHROMIUM_VAR_DIR'])/'weston-preload').open('a') as log:
    log.write(os.environ.get('LD_PRELOAD','none')+'\\n')
path=Path(os.environ['XDG_RUNTIME_DIR'])/'pen-chromium'
display_rate=path.with_name('display-rate-millihz')
display_rate.write_text('59820')
display_rate.chmod(0o600)
display_capability=path.with_name('display-capability')
display_capability.write_text(os.environ['CHROMIUM_SESSION_ID']+' '+os.environ['CHROMIUM_PLATFORM_GENERATION']+' 75 54 0 0 0')
display_capability.chmod(0o600)
path.unlink(missing_ok=True)
server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
server.bind(str(path))
capture=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET)
capture.bind(os.environ['CHROMIUM_CAPTURE_SOCKET'])
def stop(*_):
    path.unlink(missing_ok=True)
    raise SystemExit(0)
signal.signal(signal.SIGTERM,stop)
while True: time.sleep(.02)
''')
    program('pen_browser', '''#!/usr/bin/python3
import json, os, signal, sys, time, sqlite3, subprocess
from pathlib import Path
var=Path(os.environ['CHROMIUM_VAR_DIR'])
assert sys.argv.count('--touch-slop-distance=8')==1
assert sys.argv.count('--pen-audio-library=firmware')==1
path=var/'trials'
n=int(path.read_text())+1 if path.exists() else 1
path.write_text(str(n))
if os.environ.get('NATIVE_EVIDENCE_FAILURE') == '1':
    receipt=' {"reason":"controlled_restart", "code":73, "original":"keep-bytes"}\\n'
    (var/'browser-exit.json').write_text(receipt)
    (var/'browser-exit.json').chmod(0o600)
    (var/'evidence-foreign').write_text('do not replace')
    (var/'evidence-foreign').chmod(0o600)
    (var/'.browser.previous-run.tmp').symlink_to(var/'evidence-foreign')
with (var/'observed').open('a') as log:
    log.write(json.dumps({'parent':os.getppid(),'args':sys.argv[1:],
        'mali':os.environ.get('LD_PRELOAD'),'scanout':os.environ.get('CHROMIUM_SCANOUT_WIDTH'),
        'prefer60':(Path(os.environ['XDG_RUNTIME_DIR'])/'prefer-60hz').read_text(),
        'visibility':os.environ.get('CHROMIUM_VISIBILITY_COPY_ROOT'),
        'reader':os.environ.get('CHROMIUM_VISIBILITY_READER_ROOT'),
        'gpu_reader':os.environ.get('CHROMIUM_VISIBILITY_GPU_ROOT'),
        'rga_output':os.environ.get('CHROMIUM_RGA_OUTPUT_ROOT'),
        'video_plugins':os.environ.get('LIBV4L2_PLUGIN_DIR')})+'\\n')
if os.environ.get('NATIVE_EVIDENCE_FAILURE') == '1':sys.exit(73)
with (var/'browser-driver-search').open('a') as log:
    log.write(json.dumps({key:os.environ.get(key) for key in (
        'GBM_DRIVERS_PATH','LIBGL_DRIVERS_PATH','GBM_BACKENDS_PATH',
        '__EGL_VENDOR_LIBRARY_DIRS','__EGL_VENDOR_LIBRARY_FILENAMES')})+'\\n')
if os.environ.get('NATIVE_STARTUP_URL_TEST')=='1':sys.exit(74)
if os.environ.get('NATIVE_OWNER_BROWSER_TEST')=='startup-failure':
    sys.exit(91 if '--pen-renderer-status=gpu' in sys.argv else 74)
if os.environ.get('NATIVE_OWNER_BROWSER_TEST')=='firmware-success':sys.exit(91 if n==1 else 74)
if os.environ.get('NATIVE_OWNER_BROWSER_TEST')=='restarts':sys.exit(75 if n<3 else 74)
ipc_test=os.environ.get('NATIVE_IPC_DIRECTORY_TEST')
if ipc_test:
    path=Path(os.environ['XDG_RUNTIME_DIR'])/'pulse'
    if ipc_test=='symlink':path.symlink_to(var/'foreign-ipc',target_is_directory=True)
    elif ipc_test=='file':path.write_text('not a runtime directory')
    elif ipc_test=='unknown':(path.parent/'unrecognized').mkdir(mode=0o700)
    else:
        path.mkdir(mode=0o700)
        if ipc_test=='nonempty':(path/'keep').write_text('do not erase')
        if ipc_test=='permissions':path.chmod(0o755)
    if ipc_test!='restarts':sys.exit(72)
if os.environ.get('NATIVE_STOP_TEST'):
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(0))
    if os.environ['NATIVE_STOP_TEST']=='1':
        service=subprocess.Popen([sys.executable,'-c',
            "import signal,time,sys;from pathlib import Path;root=Path(sys.argv[1]);signal.signal(signal.SIGTERM,lambda *_:(root.joinpath('premature-service').write_text('1') if not root.joinpath('stop-drained').exists() else None,sys.exit(0)));time.sleep(30)",str(var)])
        fd=int(next(arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--pen-control-fd=')))
        data=b''
        while len(data)<41:
            try:data+=os.read(fd,41-len(data))
            except BlockingIOError:time.sleep(.01)
        generation=int(next(arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--pen-control-generation=')))
        assert data==b'PEN\\x01\\x01'+os.environ['CHROMIUM_SESSION_ID'].encode()+generation.to_bytes(4,'little')
        time.sleep(.15)
        (var/'stop-drained').write_text('1')
        sys.exit(0)
    while True: time.sleep(.02)
if os.environ.get('NATIVE_GPU_TOGGLE_TEST') == '1':
    marker=var/'toggle-complete'
    if not marker.exists():
        with sqlite3.connect(var/'chromium/browser.sqlite3') as db:
            db.execute("UPDATE meta SET value='1' WHERE key='gpu_acceleration'")
        marker.write_text('1')
        sys.exit(73)
    sys.exit(74)
gpu_test=os.environ.get('NATIVE_GPU_TEST')
if gpu_test:
    gpu='--pen-renderer-status=gpu' in sys.argv
    def present(generation=None,pid=None):
        epoch=next(arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--pen-control-generation='))
        receipt=Path(os.environ['XDG_RUNTIME_DIR'])/'browser-ready'
        receipt.write_text('\\n'.join((os.environ['CHROMIUM_SESSION_ID'],generation or epoch,str(pid or os.getpid()))))
        receipt.chmod(0o600)
    if not gpu:
        if gpu_test in ('first-frame-timeout','stale-first-frame','wrong-first-frame-pid'): present()
        sys.exit(74)
    if gpu_test in ('presented-crash','presented-platform-error'):
        present()
        time.sleep(.1)
        sys.exit(42 if gpu_test == 'presented-crash' else 93)
    if gpu_test in ('stale-first-frame','wrong-first-frame-pid'):
        if gpu_test=='stale-first-frame': present(generation='99')
        else: present(pid=1)
        time.sleep(.1)
        assert not (var/'browser-ready').exists()
        sys.exit(91)
    if gpu_test == 'storage-error':sys.exit(76)
    if gpu_test == 'first-frame-timeout':
        signal.signal(signal.SIGTERM,lambda *_:sys.exit(0))
        while True: time.sleep(.02)
    sys.exit(91)
if n == 1:
    if os.environ.get('NATIVE_EVIDENCE_FIRST_GENERATION') == '1':
        assert json.loads((var/'browser.previous-run.json').read_text())['receipt']=='', 'First generation archived before starting'
    (var/'browser-exit.json').write_text(' {"reason":"controlled_restart", "code":73, "original":"first"}\\n')
    (var/'browser-exit.json').chmod(0o600)
    (var/'gpu-mode').write_text('off'); (var/'gpu-mode').chmod(0o600)
    sys.exit(73)
if n == 2:
    previous=json.loads((var/'browser.previous-run.json').read_text())
    assert bytes.fromhex(previous['receipt']).decode()==' {"reason":"controlled_restart", "code":73, "original":"first"}\\n'
    (var/'browser-exit.json').write_text(' {"reason":"controlled_restart", "code":75, "original":"second"}\\n')
    (var/'browser-exit.json').chmod(0o600)
    (var/'profile-mode').write_text('persistent'); (var/'profile-mode').chmod(0o600)
    sys.exit(75)
sys.exit(74)
''')
    binary = root / 'browser-supervisor'
    compile_command=['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-O1',
        '-DPEN_SUPERVISOR_HOST_TEST', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I' + str(PROJECT / 'chromium/embedder'), '-I' + str(PROJECT/'chromium/runtime'), str(options.source),
        str(PROJECT/'chromium/tests/capture_discovery_syscalls.cc'),
        '-Wl,--wrap=open,--wrap=close,--wrap=opendir,--wrap=ioctl',
        str(PROJECT / 'chromium/embedder/pen_exit.cc'), '-pthread', '-lsqlite3', '-o', str(binary)]
    subprocess.run(compile_command,check=True)
    env = dict(os.environ, CHROMIUM_VAR_DIR=str(var), CHROMIUM_SESSION_ID=session,
        CHROMIUM_GPU_MODE='off', CHROMIUM_MPP_MODE='off', CHROMIUM_DRM_DEVICE='/dev/dri/card2', CHROMIUM_OUTPUT_MODE='cooperative',
        CHROMIUM_PEN_GPU_LIBRARY_SCOPE='scoped', CHROMIUM_DIAGNOSTIC_NO_SANDBOX='1',
        CHROMIUM_PANEL_WIDTH='960', CHROMIUM_PANEL_HEIGHT='266', CHROMIUM_PANEL_ROTATION='270',
        CHROMIUM_SCANOUT_X='107', CHROMIUM_SCANOUT_Y='0', CHROMIUM_TEST_TIMEOUT='15',
        CHROMIUM_CAPTURE_SOCKET=str(var/'old-capture.sock'),
        CHROMIUM_VISIBILITY_COPY_ROOT='/unsealed-inherited-override',CHROMIUM_VISIBILITY_READER_ROOT='/unsealed-inherited-override',
        CHROMIUM_RGA_OUTPUT_ROOT='/unsealed-inherited-override',
        GBM_DRIVERS_PATH='/unsealed-inherited-driver',LIBGL_DRIVERS_PATH='/unsealed-inherited-driver',
        GBM_BACKENDS_PATH='/unsealed-inherited-driver',__EGL_VENDOR_LIBRARY_DIRS='/unsealed-inherited-driver',
        __EGL_VENDOR_LIBRARY_FILENAMES='/unsealed-inherited-driver.json',
        ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1')
    navigation = 'https://example.test/native-fixture'
    private('browser.previous-run.json', json.dumps(dict(schema=1, receipt_time=0, receipt='', app='', weston='')))
    env.pop('CHROMIUM_AUDIO_BUFFER_FRAMES',None)
    env.pop('CHROMIUM_AUDIO_MIXER',None)
    env.pop('CHROMIUM_GPU_STARTUP_OVERRIDE',None)
    result = subprocess.run([str(binary), navigation], env=dict(env, NATIVE_EVIDENCE_FIRST_GENERATION='1'), text=True, capture_output=True, timeout=20)
    assert result.returncode == 74, (result.returncode, result.stderr)
    observed = [json.loads(line) for line in (var / 'observed').read_text().splitlines()]
    assert len(observed) == 3 and len({item['parent'] for item in observed}) == 1
    assert (var/'display-generation').read_text()==session+':3'
    assert all(item['prefer60']=='1' for item in observed)
    prior = json.loads((var/'browser.previous-run.json').read_text())
    assert bytes.fromhex(prior['receipt']).decode() == ' {"reason":"controlled_restart", "code":75, "original":"second"}\n'
    generations=re.findall(r'^Pen generation completed: session=([0-9a-f]{32}) generation=(\d+) browser_code=(-?\d+) result=(-?\d+) presented=([01]) released=([01])$',result.stderr,re.M)
    assert generations==[(session,'1','73','73','0','1'),(session,'2','75','75','0','1'),
                         (session,'3','74','74','0','1')],generations
    if options.refresh_only:
        (var/'chromium').mkdir(mode=0o700)
        with sqlite3.connect(var/'chromium/browser.sqlite3') as db:
            db.executescript("PRAGMA user_version=1; CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);"
                             "INSERT INTO meta VALUES('prefer_60hz','0');")
        trial=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=10)
        assert trial.returncode==74 and 'released=1' in trial.stderr,trial.stderr
        assert len((var/'observed').read_text().splitlines())==4
        assert json.loads((var/'observed').read_text().splitlines()[-1])['prefer60']=='0'
        unchanged_sources()
        print('Refresh preference: default enabled across restarts, saved off respected, private files released.')
        sys.exit(0)
    assert all(item['mali'] is None and item['scanout'] == '266' for item in observed)
    blocked_search = dict.fromkeys(('GBM_DRIVERS_PATH','LIBGL_DRIVERS_PATH',
        'GBM_BACKENDS_PATH','__EGL_VENDOR_LIBRARY_DIRS'),'/dev/null')
    blocked_search['__EGL_VENDOR_LIBRARY_FILENAMES']=''
    for name in ('browser-driver-search','weston-driver-search'):
        searches=[json.loads(line) for line in (var/name).read_text().splitlines()]
        assert len(searches)==3 and all(row==blocked_search for row in searches),searches
    # This child only records argv and exits. No option-shaped payload is ever
    # interpreted/executed by the fixture as a launcher, path or native setting.
    assert navigation in observed[0]['args'] and all(navigation not in row['args'] for row in observed[1:]), \
        'Controlled GPU/Profile restart must not replay the original explicit URL'
    # An archival failure happens only after completed cleanup. It must neither
    # start generation two nor replace/delete the original controlled receipt.
    before_bundle = (var/'browser.previous-run.json').read_bytes()
    before_rows = len((var/'observed').read_text().splitlines())
    failed = subprocess.run([str(binary), 'about:blank'], env=dict(env, NATIVE_EVIDENCE_FAILURE='1'),
        text=True, capture_output=True, timeout=20)
    assert failed.returncode == 76 and 'refusing restart' in failed.stderr, failed.stderr
    assert len((var/'observed').read_text().splitlines()) == before_rows + 1
    assert (var/'browser.previous-run.json').read_bytes() == before_bundle
    assert (var/'browser-exit.json').read_text() == ' {"reason":"controlled_restart", "code":73, "original":"keep-bytes"}\n'
    assert (var/'evidence-foreign').read_text() == 'do not replace'
    assert not list(root.glob('ipc-*'))
    (var/'.browser.previous-run.tmp').unlink()  # Fixture-owned injected failure only.
    startup_rows=[]
    rejected_urls=('--pen-panel-width=63','--pen-workdir=/not-used-by-fixture',
        '--gpu-launcher=/not-executed-by-fixture','--single-process','--no-sandbox',
        '--pen-import-wpe-db=/unused-legacy-database',
        '--pen-session='+('b'*32),'-help','--','','data:text/html,fixture','intent://fixture','about:config')
    accepted_urls=('https://example.test/native-fixture','http://example.test/',
        'https://example.test/path?x=--single-process','file:///tmp/--fixture.html',
        'https://example.test/one argument?value=two words','file:///tmp/fixture with spaces.html',
        "https://example.test/quote'and\"double",'https://example.test/newline\n--pen-panel-width=63','about:blank')
    for payload in rejected_urls+accepted_urls:
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),payload],env=dict(env,NATIVE_STARTUP_URL_TEST='1',CHROMIUM_RESUME_SESSION='0'),
            text=True,capture_output=True,timeout=20)
        rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
        if payload in rejected_urls:
            assert result.returncode==2 and not rows and not list(root.glob('ipc-*')),(payload,result.returncode,rows)
            startup_rows.append(dict(payload=payload,exit=result.returncode,rejected_before_browser=True))
            continue
        assert result.returncode==74,(result.returncode,result.stderr)
        assert len(rows)==1 and not list(root.glob('ipc-*'))
        actual=rows[0]['args']
        prefix=actual if payload=='about:blank' else actual[:-1]
        protected=('--pen-panel-width=960' in prefix and '--pen-workdir='+str(var) in prefix
            and '--pen-session='+session in prefix)
        assert protected and ((payload=='about:blank' and payload not in actual) or
            (payload!='about:blank' and actual[-1]==payload and actual.count(payload)==1)),actual
        startup_rows.append(dict(payload=payload,args=actual,single_argument=True,protected_prefix=protected))
    report=dict(kind='actual_supervisor_startup_urls',source_sha256=supervisor_source_sha,source_inputs=unchanged_sources(),
        passed=True,rejected=len(rejected_urls),accepted=len(accepted_urls),cases=startup_rows,
        limits='Real supervisor under ASan/UBSan; argv-recorder children, not Chromium parsing or hardware. Existing scheme guard rejects option-shaped inputs; no production repair is established.')
    if options.output and not options.gpu_probe_only and not options.native_gpu_owner_only:
        with options.output.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
    print('Actual supervisor: 12 rejected URL/switch forms, 9 literal URL/placeholder cases and 73/75 restart omission passed')
    if options.startup_url_only:raise SystemExit(0)
    if options.native_gpu_owner_only:
        (root/'gpu-owner-protocol').write_text('native-v1\n')
        (root/'gpu-owner-protocol').chmod(0o644)
        (root/'libexec').mkdir()
        program('libexec/pen-gpu-owner', '''#!/usr/bin/python3
import os,signal,sys,time
from pathlib import Path
root,work,session,generation=sys.argv[1:]
work=Path(work)
case=os.environ['NATIVE_OWNER_CASE']
def write(name,value):
    path=work/name
    temporary=path.with_suffix('.tmp')
    temporary.write_text(value);temporary.chmod(0o600);temporary.replace(path)
def ack(name,value):write(name,session+'\\n'+generation+'\\n'+str(os.getpid())+'\\n'+value)
def forbidden(*_):write('owner-forbidden-signal','1')
signal.signal(signal.SIGTERM,forbidden)
signal.signal(signal.SIGHUP,forbidden)
write('owner-started',str(os.getpid()))
with (work/'owner-choices').open('a') as log:log.write(os.environ['CHROMIUM_GPU_USERLAND']+'\\n')
if case!='unready-stop':
    firmware_retry=os.environ['CHROMIUM_GPU_USERLAND']=='firmware'
    unavailable=firmware_retry and case=='startup-retry'
    write('gpu-profile','cpu-unavailable' if unavailable else 'gpu')
    ack('gpu-owner-route','borrowed' if case in ('normal','firmware','firmware-r25','firmware-stale') else 'owned')
    if case=='wrong-session':write('gpu-owner-ready','b'*32+'\\n'+generation+'\\n'+str(os.getpid())+'\\ngpu')
    elif case=='wrong-generation':write('gpu-owner-ready',session+'\\n999\\n'+str(os.getpid())+'\\ngpu')
    elif case=='wrong-pid':write('gpu-owner-ready',session+'\\n'+generation+'\\n1\\ngpu')
    elif case=='bad-profile':ack('gpu-owner-ready','cpu-fallback')
    elif case=='firmware-stale':write('gpu-owner-ready',session+'\\n999\\n'+str(os.getpid())+'\\ngpu-firmware-mali-g13')
    elif unavailable:ack('gpu-owner-ready','cpu-unavailable')
    elif case=='firmware-r25':ack('gpu-owner-ready','gpu-firmware-mali-r25')
    elif case in ('firmware','firmware-owned') or (firmware_retry and case in ('startup-firmware','startup-exhausted')):ack('gpu-owner-ready','gpu-firmware-mali-g13')
    else:ack('gpu-owner-ready','gpu')
command=sys.stdin.readline()
write('owner-command',command)
if command!='stop\\n':sys.exit(93)
if case=='delayed-release':time.sleep(9)
if case=='unready-stop':time.sleep(.25)
if case=='missing-release':sys.exit(0)
if case=='wrong-release':write('gpu-owner-exit',session+'\\n999\\n'+str(os.getpid())+'\\nreleased')
else:ack('gpu-owner-exit','released')
sys.exit(0)
''')
        cases=[]
        successful=('normal','ignored-sigchld','delayed-release','startup-retry','startup-firmware',
                    'startup-exhausted','restarts','firmware','firmware-owned','firmware-r25')
        for case in ('normal','firmware','firmware-owned','firmware-r25','firmware-stale','ignored-sigchld','wrong-session','wrong-generation','wrong-pid','bad-profile',
                     'missing-release','wrong-release','delayed-release','unready-stop',
                     'startup-retry','startup-firmware','startup-exhausted','startup-no-release','restarts'):
            mode='auto' if case.startswith('startup-') else 'required'
            private('gpu-mode',mode)
            # This fixture invokes the supervisor directly, bypassing the host
            # consume-before-start contract. Retire its preceding fixture receipt.
            (var/'browser-exit.json').unlink(missing_ok=True)
            private('trials','0')
            for name in ('owner-started','owner-command','owner-choices','owner-forbidden-signal','gpu-owner-ready','gpu-owner-exit'):
                (var/name).unlink(missing_ok=True)
            start=len((var/'observed').read_text().splitlines())
            child_env=dict(env,CHROMIUM_GPU_MODE=mode,NATIVE_OWNER_CASE='missing-release' if case=='startup-no-release' else case)
            if case.startswith('startup-'):child_env['NATIVE_OWNER_BROWSER_TEST']='firmware-success' if case=='startup-firmware' else 'startup-failure'
            elif case=='restarts':child_env['NATIVE_OWNER_BROWSER_TEST']='restarts'
            elif case!='restarts':child_env['NATIVE_STARTUP_URL_TEST']='1'
            command=[str(binary),navigation]
            # Host fixture only: emulate an embedding framework that ignores
            # SIGCHLD. Production never uses Python fork/preexec callbacks.
            preexec=(lambda:signal.signal(signal.SIGCHLD,signal.SIG_IGN)) if case=='ignored-sigchld' else None
            child=subprocess.Popen(command,env=child_env,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,preexec_fn=preexec)
            try:
                if case=='unready-stop':
                    deadline=time.monotonic()+5
                    while time.monotonic()<deadline and not (var/'owner-started').exists():
                        assert child.poll() is None, 'Native owner was not launched'
                        time.sleep(.01)
                    assert (var/'owner-started').exists(), 'Native owner was not launched'
                    child.terminate()
                began=time.monotonic()
                _,errors=child.communicate(timeout=30)
                rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
                expected=143 if case=='unready-stop' else 74 if case in successful else 93 if case in ('missing-release','wrong-release','startup-no-release') else 91
                assert child.returncode==expected,(case,child.returncode,errors)
                expected_rows=3 if case in ('restarts','startup-exhausted') else 2 if case in ('startup-retry','startup-firmware') else int(case in (
                    'normal','firmware','firmware-owned','firmware-r25','ignored-sigchld','delayed-release','missing-release','wrong-release','startup-no-release'))
                assert len(rows)==expected_rows,(case,rows)
                if case in ('firmware','firmware-owned','firmware-r25','normal'):
                    preload=(var/'weston-preload').read_text().splitlines()[-1]
                    launcher=next(arg for arg in rows[0]['args'] if arg.startswith('--gpu-launcher='))
                    assert ('/usr/lib/libmali_hook.so.1' in preload) == (case in ('firmware','firmware-owned'))
                    assert launcher.endswith(' --firmware-mali-g13') == (case in ('firmware','firmware-owned'))
                    assert launcher.endswith(' --firmware-mali-r25') == (case=='firmware-r25')
                    if case=='firmware-r25':
                        assert preload.endswith(':/usr/lib/libmali.so.1:/usr/lib/libgbm.so.1:/usr/lib/libEGL.so.1:/usr/lib/libGLESv2.so.2')
                    assert rows[0]['mali'] is None, 'Browser received a scoped Mali preload'
                assert errors.count('retrying CPU once')==int(case=='startup-exhausted'),(case,errors)
                if case.startswith('startup-') and case!='startup-no-release':
                    assert (var/'owner-choices').read_text().splitlines()==['packaged','firmware'],(case,errors)
                    assert 'retrying firmware userland' in errors,(case,errors)
                    assert '--pen-renderer-status=gpu' in rows[0]['args']
                    if case=='startup-firmware':assert rows[1]['args']!=rows[0]['args'] and '--pen-renderer-status=gpu' in rows[1]['args']
                    else:assert '--pen-renderer-status=cpu-' in ' '.join(rows[-1]['args'])
                if case in ('normal','ignored-sigchld'):
                    route=1 if case=='normal' else 2
                    assert f'profile=gpu route={route} weston=1' in errors,errors
                if case=='restarts':
                    assert re.findall(r'Pen generation completed:.*generation=(\d+).*released=(\d+)',errors)==[
                        ('1','1'),('2','1'),('3','1')],errors
                assert not (var/'owner-forbidden-signal').exists(),(case,'Owner received generic termination')
                assert (var/'owner-command').read_text()=='stop\n',(case,'Native owner not asked to release')
                assert not list(root.glob('ipc-*')),(case,'Private IPC retained')
                if case=='delayed-release':assert time.monotonic()-began>=9,errors
                cases.append(dict(case=case,exit=child.returncode,seconds=time.monotonic()-began))
            finally:
                if child.poll() is None:
                    child.terminate()
                    child.communicate(timeout=15)
        # A native-marked package cannot silently revert to the shell helper.
        (root/'gpu-owner-protocol').write_text('native-v2\n')
        result=subprocess.run([str(binary),navigation],env=env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and not list(root.glob('ipc-*')),(result.returncode,result.stderr)
        (root/'gpu-owner-protocol').unlink()
        result=subprocess.run([str(binary),navigation],env=env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and not list(root.glob('ipc-*')),(result.returncode,result.stderr)
        (root/'gpu-owner-protocol').write_text('native-v1\n');(root/'gpu-owner-protocol').chmod(0o644)
        (root/'libexec/pen-gpu-owner').unlink()
        result=subprocess.run([str(binary),navigation],env=env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and not list(root.glob('ipc-*')),(result.returncode,result.stderr)
        if options.output:
            with options.output.open('x') as f:json.dump(dict(kind='actual_supervisor_native_gpu_owner',passed=True,cases=cases,
                source_sha256=supervisor_source_sha,source_inputs=unchanged_sources(),limits='Actual supervisor under ASan/UBSan; fixture owner, no kernel syscalls or hardware.'),f,indent=2)
        print('Native GPU owner: generation/PID/profile ACKs, delayed release, missing release, host stop and mandatory executable passed')
        raise SystemExit(0)
    # Real deadlines/process groups, not a second implementation of the
    # supervisor's retry decision. Only the unready GPU owner is a fixture.
    (root/'runtime').mkdir()
    program('runtime/gpu-session.sh', '''#!/bin/sh
set -eu
umask 077
printf '%s\\n' "$$" > "$2/probe-owner"
if [ "${NATIVE_PROBE_TEST:-hang}" = invalid ]; then
    printf invalid > "$2/gpu-profile"
    IFS= read -r command
    [ "$command" = stop ]
    exit 0
fi
trap 'exit 143' TERM INT HUP
sleep 60 &
printf '%s\\n' "$!" > "$2/probe-child"
wait "$!"
''')
    probe_report=dict(kind='actual_supervisor_unready_gpu',source_sha256=supervisor_source_sha,source_inputs=unchanged_sources(),
        completed=False,cases=[],limits='Actual supervisor/deadlines/process groups under ASan/UBSan; fixture children, not real GPU hardware or browser acceptance.')
    previous_exit=(var/'browser-exit.json').read_text()
    def live(pid):
        path=Path('/proc')/str(pid)/'stat'
        if not path.exists():return False
        fields=path.read_text().rsplit(')',1)[1].split()
        return fields[0] not in ('Z','X')
    try:
        for mode,action in (('auto','timeout'),('required','timeout'),('auto','host-stop'),('auto','invalid')):
            private('gpu-mode',mode)
            for name in ('probe-owner','probe-child'):(var/name).unlink(missing_ok=True)
            start=len((var/'observed').read_text().splitlines())
            began=time.monotonic()
            child=subprocess.Popen([str(binary),navigation],env=dict(env,
                CHROMIUM_GPU_MODE=mode,CHROMIUM_TEST_TIMEOUT='60',NATIVE_STARTUP_URL_TEST='1',
                NATIVE_PROBE_TEST='invalid' if action=='invalid' else 'hang'),
                text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                deadline=time.monotonic()+5
                marker=var/('probe-owner' if action=='invalid' else 'probe-child')
                while time.monotonic()<deadline:
                    assert child.poll() is None,'Supervisor exited before owning its probe'
                    if marker.is_file() and marker.read_text().strip().isdecimal():break
                    time.sleep(.01)
                assert marker.is_file() and marker.read_text().strip().isdecimal(), 'Probe did not publish its process identity'
                stopped_at=None
                if action=='host-stop':
                    assert not (var/'gpu-profile').exists()
                    stopped_at=time.monotonic();child.terminate()
                _,errors=child.communicate(timeout=35)
                record=dict(mode=mode,action=action,exit=child.returncode,seconds=time.monotonic()-began,
                    stop_seconds=time.monotonic()-stopped_at if stopped_at else None,
                    stderr=errors,rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]],
                    status=json.loads((var/'browser-exit.json').read_text()))
                probe_report['cases'].append(record)
                expected=143 if action=='host-stop' else 74 if mode=='auto' and action=='timeout' else 91
                assert child.returncode==expected,record
                rows=record['rows'];retry=mode=='auto' and action=='timeout'
                assert len(rows)==int(retry),record
                if retry:
                    assert '--pen-renderer-status=cpu-fallback' in rows[0]['args'] and '--disable-gpu' in rows[0]['args'],record
                    assert navigation in rows[0]['args'] and errors.count('retrying CPU once')==1,record
                else:assert 'retrying CPU once' not in errors,record
                if action=='timeout':
                    assert 19.5<=record['seconds']<28 and 'GPU probe timed out' in errors,record
                if stopped_at:
                    assert record['stop_seconds']<5 and record['status']['reason']=='host_stop',record
                for name in ('probe-owner','probe-child'):
                    path=var/name
                    if path.exists():assert not live(int(path.read_text())), 'Owned probe process survived cleanup'
                assert not list(root.glob('ipc-*')),'Unready probe left an IPC namespace'
            finally:
                if child.poll() is None:child.terminate();child.communicate(timeout=15)
        probe_report['completed']=True
        print('Unready GPU probe: real 20s auto retry, required refusal, prompt host stop and invalid-profile refusal passed')
    finally:
        if options.gpu_probe_only and options.output:
            with options.output.open('x') as f:json.dump(probe_report,f,indent=2);f.write('\n')
        private('gpu-mode','off')
        if not options.gpu_probe_only:private('browser-exit.json',previous_exit)
        (root/'runtime/gpu-session.sh').unlink();(root/'runtime').rmdir()
    if options.gpu_probe_only:raise SystemExit(0)
    # Exercise real GBM/GLVND loaders, not only environment-string assertions.
    # A constructor is enough to detect an attempted vendor/plugin load;
    # it exports no graphics API and never opens a real DRM device.
    poison=root/'foreign-drivers';poison.mkdir()
    marker=poison/'loaded'
    sentinel=poison/'foreign_gbm.so'
    subprocess.run(['cc','-shared','-fPIC','-x','c','-o',str(sentinel),'-'],input=r'''
#include <fcntl.h>
#include <stdlib.h>
#include <unistd.h>
__attribute__((constructor)) static void observe(void) {
  const char* path=getenv("PEN_DRIVER_LOAD_MARKER");
  if(!path) _exit(90);
  int fd=open(path,O_WRONLY|O_CREAT|O_APPEND|O_CLOEXEC,0600);
  if(fd<0 || write(fd,"loaded\n",7)!=7) _exit(91);
  close(fd);
}
''',text=True,check=True,timeout=30)
    vendor=poison/'foreign.json'
    vendor.write_text(json.dumps({'file_format_version':'1.0.0','ICD':{'library_path':str(sentinel)}}))
    loader=r'''
import ctypes,os,sys
if sys.argv[1]=='gbm':
    library=ctypes.CDLL('libgbm.so.1')
    library.gbm_create_device.argtypes=[ctypes.c_int]
    library.gbm_create_device.restype=ctypes.c_void_p
    fd=os.open('/dev/null',os.O_RDWR)
    device=library.gbm_create_device(fd)
    if device:
        library.gbm_device_destroy.argtypes=[ctypes.c_void_p]
        library.gbm_device_destroy(device)
    os.close(fd)
else:
    library=ctypes.CDLL('libEGL.so.1')
    library.eglGetDisplay.argtypes=[ctypes.c_void_p]
    library.eglGetDisplay.restype=ctypes.c_void_p
    library.eglGetDisplay(None)
'''
    for mode in ('gbm','egl'):
        poisoned=dict(os.environ,GBM_BACKEND='foreign',GBM_BACKENDS_PATH=str(poison),
            GBM_DRIVERS_PATH=str(poison),LIBGL_DRIVERS_PATH=str(poison),
            __EGL_VENDOR_LIBRARY_FILENAMES=str(vendor),__EGL_VENDOR_LIBRARY_DIRS=str(poison),
            PEN_DRIVER_LOAD_MARKER=str(marker))
        subprocess.run([sys.executable,'-c',loader,mode],env=poisoned,check=True,capture_output=True,timeout=5)
        assert marker.is_file(),(mode,'Positive-control loader did not visit the sentinel')
        marker.unlink()
        # Selectors are removed by inherited(); fixed search values come from
        # actual browser/Weston children of the native supervisor above.
        for selector in ('GBM_BACKEND','MESA_LOADER_DRIVER_OVERRIDE','GALLIUM_DRIVER'):
            poisoned.pop(selector,None)
        for name in ('browser-driver-search','weston-driver-search'):
            actual=json.loads((var/name).read_text().splitlines()[0])
            subprocess.run([sys.executable,'-c',loader,mode],env=dict(poisoned,**actual),
                check=True,capture_output=True,timeout=5)
            assert not marker.exists(),(mode,name,'Neutral child searched an external driver')
    assert all(item['visibility'] is None for item in observed)
    assert all(item['rga_output'] is None for item in observed)
    assert set((var/'weston-rga').read_text().splitlines())=={'direct'}
    assert set((var/'weston-visibility').read_text().splitlines())=={'direct'}
    assert all('--audio-buffer-size=960' in item['args'] and '--alsa-output-device=default' in item['args'] for item in observed)
    assert all('--num-raster-threads=2' in item['args'] for item in observed)
    assert all('--enable-gpu-rasterization' not in item['args'] for item in observed)
    assert all('--double-buffer-compositing' not in item['args'] for item in observed)
    assert all('--pen-audio-mixer=single' in item['args'] for item in observed)
    assert all('--enable-features=WebRTCColorAccuracy' in item['args'] for item in observed)
    assert all('--disable-dev-shm-usage' not in item['args'] for item in observed)
    assert 'shared_memory=tmpfs path=/dev/shm' in result.stderr
    assert '--pen-resume-session' in observed[1]['args']
    assert '--pen-resume-session' not in observed[2]['args']
    assert navigation in observed[0]['args'] and navigation not in observed[1]['args']
    status = json.loads((var / 'browser-exit.json').read_text())
    assert status['reason'] == 'user_shutdown' and status['session'] == session
    assert (var / 'browser-exit.json').stat().st_mode & 0o777 == 0o600
    assert not list(root.glob('ipc-*')), 'Generation IPC namespaces remained'
    # Execute the real supervisor's consent-only admission. A leftover marker
    # in an ordinary/non-diagnostic session must not change capture policy.
    for marker,permissions,diagnostics,expected in ((None,0o600,'1',False),
        ('consent-only\n',0o600,'1',True),('consent-only\n',0o600,'0',False),
        ('consent-only',0o600,'1',False),('consent-only\n',0o644,'1',False)):
        probe=var/'capture-consent-probe';probe.unlink(missing_ok=True)
        if marker is not None:
            private('capture-consent-probe',marker);probe.chmod(permissions)
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_PEN_DIAGNOSTICS=diagnostics),
            text=True,capture_output=True,timeout=10)
        assert result.returncode==74,(marker,permissions,diagnostics,result.returncode,result.stderr)
        rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
        assert len(rows)==1 and ('--pen-capture-consent-probe' in rows[0]['args']) is expected
    (var/'capture-consent-probe').unlink(missing_ok=True)
    for value,diagnostics,expected in (('plughw:0,1\n','1',True),('plughw:0,1\n','0',False)):
        private('capture-audio-device',value)
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_PEN_DIAGNOSTICS=diagnostics),
            text=True,capture_output=True,timeout=10)
        assert result.returncode==74,(result.returncode,result.stderr)
        rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
        assert len(rows)==1 and ('--pen-capture-audio' in rows[0]['args']) is expected
        assert ('--alsa-input-device=plughw:0,1' in rows[0]['args']) is expected
    for invalid in ('plughw:16,0\n','plughw:0,1;sh\n','plughw:0,1','hw:0,1\n'):
        private('capture-audio-device',invalid)
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_PEN_DIAGNOSTICS='1'),
            text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and not list(root.glob('ipc-*')),(result.returncode,result.stderr)
    (var/'capture-audio-device').unlink()
    # A sealed ordinary policy uses queried hardware, never diagnostic sidecars.
    # The host has no RK3562 DT/ISP, so even plausible sidecars cannot grant it.
    capture_policy=root/'capture-policy';capture_policy.write_text('system-ask-v1\n');capture_policy.chmod(0o644)
    for diagnostics in ('0','1'):
        private('capture-camera-device','/dev/video30\n');private('capture-audio-device','plughw:0,1\n')
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_PEN_DIAGNOSTICS=diagnostics),
            text=True,capture_output=True,timeout=10)
        assert result.returncode==74,(result.returncode,result.stderr)
        rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
        assert len(rows)==1 and not any(value.startswith(('--pen-capture-source','--pen-capture-audio','--pen-camera-current-format')) for value in rows[0]['args'])
        assert 'Pen capture discovery: supported=0 audio=0 camera=0' in result.stderr
    topology=root/'fake-capture-topology';(topology/'video').mkdir(parents=True)
    (topology/'video/video42').touch()
    (topology/'compatible').write_bytes(b'fixture,board\0rockchip,rk3562\0')
    (topology/'pcm').write_text('01-00: ff830000.pdm-rk817-hifi rk817-hifi-0 : ff830000.pdm-rk817-hifi rk817-hifi-0 : capture 1\n')
    for diagnostics in ('0','1'):
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_PEN_DIAGNOSTICS=diagnostics,
            CAPTURE_DISCOVERY_FIXTURE=str(topology)),text=True,capture_output=True,timeout=10)
        assert result.returncode==74,(result.returncode,result.stderr)
        rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
        assert len(rows)==1
        actual=rows[0]['args']
        assert {'--pen-capture-source=system','--pen-camera-current-format=/dev/video42','--pen-capture-audio','--alsa-input-device=plughw:1,0'}<=set(actual),actual
        assert ('--pen-diagnostics' in actual)==(diagnostics=='1')
        assert ('--remote-debugging-port=9222' in actual)==(diagnostics=='1')
    capture_policy.unlink();(var/'capture-camera-device').unlink();(var/'capture-audio-device').unlink()
    for value,diagnostics,expected in (('/dev/video30\n','1',True),('/dev/video30\n','0',False)):
        private('capture-camera-device',value)
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_PEN_DIAGNOSTICS=diagnostics),
            text=True,capture_output=True,timeout=10)
        assert result.returncode==74,(result.returncode,result.stderr)
        rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
        assert len(rows)==1 and ('--pen-camera-current-format=/dev/video30' in rows[0]['args']) is expected
    for invalid in ('/dev/video256\n','/dev/video30;sh\n','/dev/video30','/dev/video030\n'):
        private('capture-camera-device',invalid)
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_PEN_DIAGNOSTICS='1'),
            text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and not list(root.glob('ipc-*')),(result.returncode,result.stderr)
    private('capture-camera-device','/dev/video30\n')
    private('capture-audio-device','plughw:0,1\n')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_PEN_DIAGNOSTICS='1'),
        text=True,capture_output=True,timeout=10)
    assert result.returncode==74 and not list(root.glob('ipc-*')),(result.returncode,result.stderr)
    rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
    assert len(rows)==1 and '--pen-camera-current-format=/dev/video30' in rows[0]['args']
    assert '--pen-capture-audio' in rows[0]['args'] and '--alsa-input-device=plughw:0,1' in rows[0]['args']
    private('capture-consent-probe','consent-only\n')
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_PEN_DIAGNOSTICS='1'),
        text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and not list(root.glob('ipc-*'))
    (var/'capture-consent-probe').unlink()
    (var/'capture-camera-device').unlink()
    (var/'capture-audio-device').unlink()
    # Native menus publish bare tokens; JSAPI's atomic writer adds exactly one LF.
    for mode in ('native','rotate90','rotate180','rotate270'):
        for suffix in ('','\n'):
            private('display-mode',mode+suffix)
            result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_BROWSER_MODE=mode),
                text=True,capture_output=True,timeout=10)
            assert result.returncode==74,(mode,suffix,result.returncode,result.stderr)
            status=json.loads((var/'browser-exit.json').read_text())
            assert status['browserMode']==mode,(mode,repr(suffix),status)
            assert status['reason']=='user_shutdown' and not list(root.glob('ipc-*'))
    for invalid in ('rotate45','rotate90\n\n','rotate270\x00suffix'):
        private('display-mode',invalid)
        result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=10)
        assert result.returncode==74,(invalid,result.returncode,result.stderr)
        assert json.loads((var/'browser-exit.json').read_text())['browserMode']=='native'
    private('display-mode','native')
    (var/'foreign-ipc').mkdir(mode=0o700)
    (var/'foreign-ipc/keep').write_text('foreign directory must survive')
    for mode in ('empty','symlink','nonempty','file','permissions','unknown'):
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_IPC_DIRECTORY_TEST=mode),
            text=True,capture_output=True,timeout=10)
        assert result.returncode==(72 if mode=='empty' else 93),(mode,result.returncode,result.stderr)
        assert json.loads((var/'browser-exit.json').read_text())['reason']==('rotation_change' if mode=='empty' else 'start_failed')
        namespaces=list(root.glob('ipc-*'))
        if mode=='empty':assert not namespaces
        else:
            assert len(namespaces)==1
            path=namespaces[0]/'pulse'
            if mode=='symlink':assert path.is_symlink()
            elif mode=='nonempty':assert (path/'keep').read_text()=='do not erase'
            elif mode=='file':assert path.read_text()=='not a runtime directory'
            elif mode=='permissions':assert path.stat().st_mode&0o777==0o755
            else:assert (namespaces[0]/'unrecognized').is_dir()
            shutil.rmtree(namespaces[0])  # Only this temporary test's retained fixture.
        assert (var/'foreign-ipc/keep').read_text()=='foreign directory must survive'
    private('trials','0')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_IPC_DIRECTORY_TEST='restarts'),
        text=True,capture_output=True,timeout=10)
    assert result.returncode==74,(result.returncode,result.stderr)
    restarts=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
    assert len(restarts)==3 and len({row['parent'] for row in restarts})==1
    assert not list(root.glob('ipc-*')),'73/75/74 left private audio IPC directories'
    package_root = root / 'pkg'
    isolated_var = package_root / '8001237796221269/data/browser/chromium'
    isolated_var.mkdir(parents=True, mode=0o700)
    (isolated_var/'browser-session').write_text(session)
    (isolated_var/'browser-session').chmod(0o600)
    old_database = package_root / '8001779591038449/data/browser/browser.sqlite3'
    old_database.parent.mkdir(parents=True)
    def database(path,value=None):
        with sqlite3.connect(path) as db:
            db.executescript('PRAGMA user_version=1;CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);')
            if value is not None:db.execute("INSERT INTO meta VALUES('gpu_acceleration',?)",(value,))
        path.chmod(0o600)
    database(old_database,'1')  # Must not supply GPU preferences to Chromium.
    for suffix in ('-wal','-shm'):
        Path(str(old_database)+suffix).write_bytes(b'preserve legacy sidecar')
    original = {path.name:path.read_bytes() for path in old_database.parent.iterdir()}
    isolated_env = dict(env, CHROMIUM_VAR_DIR=str(isolated_var), CHROMIUM_WPE_IMPORT_MODE='auto')
    # Detect opens/reads, not only writes. Watch the sibling directory as well
    # as its DB/WAL/SHM while launching and restarting the real supervisor.
    libc = ctypes.CDLL(None, use_errno=True)
    libc.inotify_init1.argtypes = [ctypes.c_int]
    libc.inotify_init1.restype = ctypes.c_int
    libc.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
    libc.inotify_add_watch.restype = ctypes.c_int
    watcher = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    assert watcher >= 0, ctypes.get_errno()
    try:
        for path in (old_database.parent, *old_database.parent.iterdir()):
            assert libc.inotify_add_watch(watcher, os.fsencode(path), 0x1 | 0x20) >= 0, ctypes.get_errno()
        # Discard the test's own directory enumeration before the launch.
        try:os.read(watcher,65536)
        except BlockingIOError:pass
        for own_database in (False, True):
            (isolated_var/'trials').write_text('0')
            if own_database:
                (isolated_var/'chromium').mkdir(mode=0o700)
                database(isolated_var/'chromium/browser.sqlite3','0')
            result = subprocess.run([str(binary),'about:blank'],env=isolated_env,
                text=True,capture_output=True,timeout=20)
            assert result.returncode==74,(result.returncode,result.stderr)
            rows=[json.loads(line)['args'] for line in (isolated_var/'observed').read_text().splitlines()]
            assert len(rows)==(6 if own_database else 3)
            assert all(not any(arg.startswith('--pen-import-wpe-db') for arg in row) for row in rows)
            assert all('--pen-renderer-status=cpu-off' in row for row in rows)
            assert ('source=chromium-db' in result.stderr)==own_database
        try:events=os.read(watcher,65536)
        except BlockingIOError:events=b''
        assert not events, 'Supervisor opened/read sibling WPE data'
    finally:
        os.close(watcher)
    assert {path.name:path.read_bytes() for path in old_database.parent.iterdir()}==original
    (isolated_var/'chromium/browser.sqlite3').unlink()
    old_database.unlink()
    # Even invalid or missing sibling state is irrelevant to a fresh launch.
    old_database.symlink_to(var/'observed')
    result=subprocess.run([str(binary),'about:blank'],env=isolated_env,text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    old_database.unlink()
    result=subprocess.run([str(binary),'about:blank'],env=isolated_env,text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    child = subprocess.Popen([str(binary), 'about:blank'], env=dict(env, NATIVE_STOP_TEST='1'),
        text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 5
        while int((var / 'trials').read_text()) < 4 and time.monotonic() < deadline: time.sleep(.02)
        assert int((var / 'trials').read_text()) == 4
        private('browser-stop.request', 'b' * 32)
        time.sleep(.2)
        assert child.poll() is None, 'Stale marker stopped a different session'
        private('browser-stop.request', session)
        _, stderr = child.communicate(timeout=10)
        assert child.returncode == 143, (child.returncode, stderr)
        assert json.loads((var / 'browser-exit.json').read_text())['reason'] == 'host_stop'
        assert json.loads((var / 'browser-exit.json').read_text())['shutdown'] == 'orderly'
        assert (var/'stop-drained').read_text()=='1' and not (var/'premature-service').exists()
        assert not list(root.glob('ipc-*')), 'Host stop retained an IPC namespace'
    finally:
        if child.poll() is None: child.kill(); child.communicate()
        (var/'browser-stop.request').unlink(missing_ok=True)
    count=int((var/'trials').read_text())
    child=subprocess.Popen([str(binary),'about:blank'],env=dict(env,NATIVE_STOP_TEST='ignore'),
        text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        deadline=time.monotonic()+5
        while int((var/'trials').read_text())==count and time.monotonic()<deadline:time.sleep(.02)
        began=time.monotonic();child.terminate();_,stderr=child.communicate(timeout=10)
        assert child.returncode==143 and time.monotonic()-began>=2.9,(child.returncode,stderr)
        assert json.loads((var/'browser-exit.json').read_text())['shutdown']=='timeout'
        assert 'graceful stop timed out' in stderr,stderr
        assert not list(root.glob('ipc-*'))
    finally:
        if child.poll() is None:child.kill();child.communicate()
    (root/'runtime').mkdir()
    program('runtime/gpu-session.sh', '''#!/bin/sh
set -eu
umask 077
printf gpu > "$2/gpu-profile"
printf called\\n >> "$2/gpu-invocations"
IFS= read -r command
[ "$command" = stop ] || exit 93
[ "${NATIVE_GPU_OWNER_FAIL:-0}" = 0 ] || exit 93
''')
    private('gpu-mode','off')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    placeholder=json.loads((var/'observed').read_text().splitlines()[start])
    assert 'about:blank' not in placeholder['args'], 'Restore placeholder must not override persisted tabs'
    # SQLite is authoritative; the obsolete file must not override it.
    guest_dir=var/'chromium';guest_dir.mkdir(mode=0o700)
    guest_db=guest_dir/'browser.sqlite3';database(guest_db)
    with sqlite3.connect(guest_db) as db:db.execute("INSERT INTO meta VALUES('session_profile_mode','guest')")
    private('profile-mode','persistent')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_RESUME_SESSION='1'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    restored=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--pen-resume-session' in restored['args'] and '--guest' in restored['args'],restored
    assert 'about:blank' not in restored['args']
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    ordinary=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--pen-resume-session' not in ordinary['args'] and '--guest' not in ordinary['args'],ordinary
    private('profile-mode','guest')
    for value in ('persistent','broken','',b'guest'):
        with sqlite3.connect(guest_db) as db:db.execute("UPDATE meta SET value=? WHERE key='session_profile_mode'",(value,))
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_RESUME_SESSION='1'),
            text=True,capture_output=True,timeout=20)
        if value=='persistent':
            assert result.returncode==74,(result.returncode,result.stderr)
            row=json.loads((var/'observed').read_text().splitlines()[start]);assert '--guest' not in row['args']
        else:
            assert result.returncode==2 and 'preference read failed' in result.stderr,(value,result.returncode,result.stderr)
            assert len((var/'observed').read_text().splitlines())==start,'Malformed DB mode fell back to a sidecar'
    guest_db.unlink();guest_dir.rmdir()
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_RESUME_SESSION='1'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74 and '--guest' not in json.loads((var/'observed').read_text().splitlines()[start])['args']
    for buffer in ('0','480','8192'):
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_AUDIO_BUFFER_FRAMES=buffer),
            text=True,capture_output=True,timeout=20)
        assert result.returncode==74,(buffer,result.returncode,result.stderr)
        row=json.loads((var/'observed').read_text().splitlines()[start])
        expected=[] if buffer=='0' else ['--audio-buffer-size='+buffer]
        assert [arg for arg in row['args'] if arg.startswith('--audio-buffer-size=')]==expected,row
        assert '--alsa-output-device=default' in row['args'],row
        assert '--pen-audio-library=firmware' in row['args'],row
    for mixer in ('single','upstream','invalid',''):
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_AUDIO_MIXER=mixer),
            text=True,capture_output=True,timeout=20)
        if mixer in ('single','upstream'):
            assert result.returncode==74,(mixer,result.returncode,result.stderr)
            row=json.loads((var/'observed').read_text().splitlines()[start])
            assert '--pen-audio-mixer='+mixer in row['args'] and '--alsa-output-device=default' in row['args']
        else:
            assert result.returncode==2 and len((var/'observed').read_text().splitlines())==start
    for buffer in ('','-1','8193','960oops'):
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_AUDIO_BUFFER_FRAMES=buffer),
            text=True,capture_output=True,timeout=20)
        assert result.returncode==2,(buffer,result.returncode,result.stderr)
        assert len((var/'observed').read_text().splitlines())==start,'Invalid audio configuration launched children'
    for mode, scenario, owner_failure, expected, attempts in (
            ('auto','early-crash','0',74,2),
            ('auto','first-frame-timeout','0',74,2),
            ('auto','stale-first-frame','0',74,2),
            ('auto','wrong-first-frame-pid','0',74,2),
            ('required','early-crash','0',91,1),
            ('auto','presented-crash','0',42,1),
            ('auto','presented-platform-error','0',93,1),
            ('auto','storage-error','0',76,1),
            ('auto','early-crash','1',93,1)):
        private('gpu-mode',mode)
        (var/'browser-exit.json').unlink(missing_ok=True)
        start=len((var/'observed').read_text().splitlines())
        began=time.monotonic()
        result=subprocess.run([str(binary),navigation],env=dict(env,
            CHROMIUM_GPU_MODE=mode,NATIVE_GPU_TEST=scenario,NATIVE_GPU_OWNER_FAIL=owner_failure),
            text=True,capture_output=True,timeout=20)
        assert result.returncode==expected,(mode,scenario,result.returncode,result.stderr)
        if scenario == 'presented-platform-error':
            assert json.loads((var/'browser-exit.json').read_text())['reason']=='crash',result.stderr
        rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
        assert len(rows)==attempts and len({item['parent'] for item in rows})==1,rows
        assert '--pen-renderer-status=gpu' in rows[0]['args'],rows
        assert [a for a in rows[0]['args'] if a.startswith('--render-node-override=')]==[
            '--render-node-override=/dev/dri/card2'],rows
        assert '--num-raster-threads=2' in rows[0]['args'],rows
        assert '--enable-gpu-rasterization' in rows[0]['args'],rows
        assert rows[0]['args'].count('--double-buffer-compositing')==1,rows
        assert '--enable-features=AcceleratedVideoDecoder,WebRTCColorAccuracy' in rows[0]['args'],rows
        assert sum(arg.startswith('--enable-features=') for arg in rows[0]['args'])==1,rows
        if attempts==2:
            previous = json.loads((var/'browser.previous-run.json').read_text())
            failure_receipt = json.loads(bytes.fromhex(previous['receipt']))
            assert failure_receipt['reason'] == 'start_failed' and failure_receipt['code'] == 91
            assert failure_receipt['session'] == session and failure_receipt['generation'] == 1
            assert failure_receipt['everReady'] is False
            assert '--pen-renderer-status=cpu-fallback' in rows[1]['args'],rows
            assert '--num-raster-threads=2' in rows[1]['args'],rows
            assert '--enable-gpu-rasterization' not in rows[1]['args'],rows
            assert '--double-buffer-compositing' not in rows[1]['args'],rows
            assert navigation in rows[1]['args'], 'Startup retry lost original navigation'
            assert result.stderr.count('retrying CPU once')==1,result.stderr
            if scenario in ('first-frame-timeout','stale-first-frame','wrong-first-frame-pid'):
                assert (var/'browser-ready').read_text()==session,result.stderr
        else:
            assert 'retrying CPU once' not in result.stderr,result.stderr
        if scenario=='first-frame-timeout':assert time.monotonic()-began>=9.5
        assert not list(root.glob('ipc-*')), 'Failed startup retained an IPC namespace'
    copy_marker=root/'visibility-transfer';copy_marker.write_text('worker-v1\n');copy_marker.chmod(0o644)
    private('gpu-mode','auto');start=len((var/'observed').read_text().splitlines())
    previous=len((var/'weston-visibility').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='early-crash'),text=True,capture_output=True,timeout=10)
    assert result.returncode==74,(result.returncode,result.stderr)
    assert (var/'weston-visibility').read_text().splitlines()[previous:]==[str(root),'direct']
    assert all(json.loads(line)['visibility'] is None for line in (var/'observed').read_text().splitlines()[start:])
    for text,permissions in (('worker-v0\n',0o644),('worker-v1',0o644),('worker-v1\n',0o666)):
        copy_marker.write_text(text);copy_marker.chmod(permissions)
        result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and 'visibility transfer' in result.stderr
    copy_marker.unlink()
    reader_marker=root/'visibility-reader';reader_helper=root/'libexec/pen-alpha-reader'
    reader_helper.parent.mkdir(exist_ok=True)
    reader_marker.write_text('alpha-v2\n');reader_marker.chmod(0o644)
    reader_helper.write_text('declared helper bytes');reader_helper.chmod(0o644)
    previous=len((var/'weston-reader').read_text().splitlines());start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='early-crash'),text=True,capture_output=True,timeout=10)
    assert result.returncode==74,(result.returncode,result.stderr)
    assert (var/'weston-reader').read_text().splitlines()[previous:]==[str(root),'direct']
    assert all(json.loads(line)['reader'] is None for line in (var/'observed').read_text().splitlines()[start:])
    assert reader_helper.stat().st_mode&0o777==0o755 and reader_helper.read_text()=='declared helper bytes'
    for text,permissions in (('alpha-v1\n',0o644),('alpha-v2',0o644),('alpha-v2\n',0o666)):
        reader_marker.write_text(text);reader_marker.chmod(permissions)
        result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and 'visibility reader' in result.stderr
    reader_marker.write_text('alpha-v2\n');reader_marker.chmod(0o644)
    copy_marker.write_text('worker-v1\n');copy_marker.chmod(0o644)
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'visibility reader' in result.stderr
    copy_marker.unlink();reader_marker.unlink()
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'unmarked visibility reader' in result.stderr
    reader_helper.unlink()
    gpu_marker=root/'visibility-gpu';gpu_module=root/'libexec/pen-gpu-reader.so'
    gpu_marker.write_text('gpu-v1\n');gpu_marker.chmod(0o644);gpu_module.write_bytes(b'declared opaque library');gpu_module.chmod(0o644)
    previous=len((var/'weston-gpu-reader').read_text().splitlines());start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='early-crash'),text=True,capture_output=True,timeout=10)
    assert result.returncode==74,(result.returncode,result.stderr)
    assert (var/'weston-gpu-reader').read_text().splitlines()[previous:]==[str(root),'direct']
    assert all(json.loads(line)['gpu_reader'] is None for line in (var/'observed').read_text().splitlines()[start:])
    for text,mode in (('gpu-v0\n',0o644),('gpu-v1',0o644),('gpu-v1\n',0o666)):
        gpu_marker.write_text(text);gpu_marker.chmod(mode)
        result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and 'GPU visibility' in result.stderr
    gpu_marker.write_text('gpu-v1\n');gpu_marker.chmod(0o644)
    copy_marker.write_text('worker-v1\n');copy_marker.chmod(0o644)
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'GPU visibility' in result.stderr
    copy_marker.unlink();gpu_marker.unlink()
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'unmarked GPU visibility' in result.stderr
    gpu_module.unlink()
    # Real SQLite reads, fake GPU/browser children: DB wins over stale mirror.
    database_dir=var/'chromium';database_dir.mkdir(mode=0o700)
    browser_db=database_dir/'browser.sqlite3';database(browser_db,'0')
    def preference(value):
        with sqlite3.connect(browser_db) as db:db.execute("UPDATE meta SET value=? WHERE key='gpu_acceleration'",(value,))
    for stored,mirror,scenario,expected,attempts in (
            ('0','auto','placeholder',74,1),('1','off','early-crash',74,2)):
        preference(stored);private('gpu-mode',mirror)
        with sqlite3.connect(browser_db) as db:
            db.execute("INSERT OR REPLACE INTO meta VALUES('prefer_60hz',?)",(stored,))
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_GPU_MODE='auto',NATIVE_GPU_TEST=scenario),
            text=True,capture_output=True,timeout=20)
        assert result.returncode==expected,(stored,result.returncode,result.stderr)
        rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
        assert len(rows)==attempts and ('--pen-renderer-status=gpu' in rows[0]['args'])==(stored=='1'),rows
        assert all(row['prefer60']==stored for row in rows),rows
        assert (var/'gpu-mode').read_text()==('auto' if stored=='1' else 'off')
        assert (var/'gpu-mode').stat().st_mode&0o777==0o600
        assert 'source=chromium-db' in result.stderr,result.stderr
    preference('1');private('gpu-mode','off')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',
        CHROMIUM_PEN_DIAGNOSTICS='1',CHROMIUM_GPU_STARTUP_OVERRIDE='off'),text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
    assert len(rows)==1 and '--pen-renderer-status=cpu-off' in rows[0]['args']
    assert (var/'gpu-mode').read_text()=='auto','Diagnostic override must not rewrite the saved preference'
    with sqlite3.connect(browser_db) as db:assert db.execute("SELECT value FROM meta WHERE key='gpu_acceleration'").fetchone()==('1',)
    preference('0');private('gpu-mode','auto')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TOGGLE_TEST='1',
        CHROMIUM_PEN_DIAGNOSTICS='1',CHROMIUM_GPU_STARTUP_OVERRIDE='off'),text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[start:]]
    assert len(rows)==2 and len({row['parent'] for row in rows})==1,rows
    assert '--pen-renderer-status=cpu-off' in rows[0]['args'] and '--pen-renderer-status=gpu' in rows[1]['args'],rows
    for bad_env in (dict(env,CHROMIUM_GPU_STARTUP_OVERRIDE='off'),
                    dict(env,CHROMIUM_PEN_DIAGNOSTICS='1',CHROMIUM_GPU_STARTUP_OVERRIDE='invalid')):
        result=subprocess.run([str(binary),'about:blank'],env=bad_env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2,(result.returncode,result.stderr)
    preference('invalid');private('gpu-mode','off')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'preference read failed' in result.stderr,(result.returncode,result.stderr)
    assert len((var/'observed').read_text().splitlines())==start,'Invalid DB preference fell back to stale sidecar'
    # A clean CPU distribution is a package capability, not a stale GPU setting.
    capability=root/'runtime-capabilities'
    capability.write_text('cpu-clean\n');capability.chmod(0o644)
    preference('1');private('gpu-mode','auto')
    invocations=(var/'gpu-invocations').read_text()
    start=len((var/'observed').read_text().splitlines())
    clean_env=dict(env,NATIVE_GPU_TEST='crash',CHROMIUM_GPU_MODE='auto',CHROMIUM_MPP_MODE='auto')
    result=subprocess.run([str(binary),'about:blank'],env=clean_env,text=True,capture_output=True,timeout=10)
    assert result.returncode==74,(result.returncode,result.stderr)
    clean=json.loads((var/'observed').read_text().splitlines()[-1])
    assert '--pen-renderer-status=cpu-unavailable' in clean['args'] and '--disable-gpu' in clean['args']
    assert '--disable-accelerated-video-decode' in clean['args'] and clean['mali'] is None
    assert Path(clean['video_plugins'])==var/'disabled-video-plugins' and not list(Path(clean['video_plugins']).iterdir())
    assert (var/'gpu-invocations').read_text()==invocations,'CPU distribution invoked the GPU owner'
    assert len((var/'observed').read_text().splitlines())==start+1
    result=subprocess.run([str(binary),'about:blank'],env=dict(clean_env,CHROMIUM_GPU_MODE='required'),
        text=True,capture_output=True,timeout=5)
    assert result.returncode==91 and 'not packaged' in result.stderr,(result.returncode,result.stderr)
    assert len((var/'observed').read_text().splitlines())==start+1
    for value in ('unknown\n','cpu-clean\njunk','gpu-private'):
        capability.write_text(value)
        result=subprocess.run([str(binary),'about:blank'],env=clean_env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and 'capability file' in result.stderr,result.stderr
    capability.unlink();capability.symlink_to(var/'gpu-mode')
    result=subprocess.run([str(binary),'about:blank'],env=clean_env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2,result.stderr
    capability.unlink();os.mkfifo(capability,0o600)
    result=subprocess.run([str(binary),'about:blank'],env=clean_env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2,result.stderr
    capability.unlink()
    # Direct MPP never opens the legacy /dev/video-dec0 marker or a plugin path.
    backend=root/'mpp-backend';backend.write_text('direct\n');backend.chmod(0o644)
    preference('1')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_MPP_MODE='auto'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    direct=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--pen-direct-mpp='+str(root/'lib/libpen_mpp.so.1') in direct['args']
    assert Path(direct['video_plugins'])==var/'disabled-video-plugins'
    preference('0')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_MPP_MODE='auto'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    cpu=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--disable-accelerated-video-decode' in cpu['args']
    assert not any(value.startswith('--pen-direct-mpp=') for value in cpu['args'])
    cpu_output=root/'mpp-cpu-output';cpu_output.write_text('shm\n');cpu_output.chmod(0o644)
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_MPP_MODE='auto'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    vpu=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--disable-gpu' in vpu['args'] and '--pen-mpp-output=shm' in vpu['args']
    assert '--pen-direct-mpp='+str(root/'lib/libpen_mpp.so.1') in vpu['args']
    assert '--disable-accelerated-video-decode' not in vpu['args']
    assert '--pen-mpp-hevc' not in vpu['args']
    preference('1')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='early-crash',CHROMIUM_MPP_MODE='auto'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,result.stderr
    render,retry=[json.loads(row)['args'] for row in (var/'observed').read_text().splitlines()[start:]]
    assert '--pen-renderer-status=gpu' in render and '--pen-mpp-output=shm' not in render
    assert '--pen-renderer-status=cpu-fallback' in retry and '--pen-mpp-output=shm' in retry
    assert '--pen-direct-mpp='+str(root/'lib/libpen_mpp.so.1') in retry
    assert '--disable-accelerated-video-decode' not in retry
    preference('0')
    encoder_marker=root/'mpp-encoder';encoder_marker.write_text('h264\n');encoder_marker.chmod(0o644)
    encoder_library=root/'lib/libpen_mpp_encoder.so.2'
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'encoder ABI 2 library' in result.stderr,result.stderr
    old_encoder=root/'lib/libpen_mpp_encoder.so.1';old_encoder.touch()
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'encoder ABI 2 library' in result.stderr,result.stderr
    encoder_library.touch();encoder_library.chmod(0o644)
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'mixed MPP encoder ABIs' in result.stderr,result.stderr
    old_encoder.unlink();start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_MPP_MODE='auto'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    encoder=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--pen-mpp-output=shm' in encoder['args']
    assert not any(arg.startswith('--pen-direct-mpp-encoder=') for arg in encoder['args'])
    preference('1')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_MPP_MODE='auto'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,result.stderr
    encoder=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--pen-direct-mpp-encoder='+str(encoder_library) in encoder['args']
    assert not any('libpen_mpp_encoder.so.1' in arg for arg in encoder['args'])
    preference('0')
    encoder_marker.unlink();encoder_library.unlink()
    hevc_marker=root/'mpp-hevc';hevc_marker.write_text('main8\n');hevc_marker.chmod(0o644)
    cached_output=root/'mpp-cpu-cacheable';cached_output.write_text('cached\n');cached_output.chmod(0o644)
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_MPP_MODE='auto'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    cached=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--pen-mpp-cpu-cacheable' in cached['args'] and '--pen-mpp-output=shm' in cached['args']
    assert '--pen-mpp-hevc' in cached['args']
    preference('1');start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_MPP_MODE='auto'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    gpu=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--pen-mpp-cpu-cacheable' not in gpu['args'] and '--pen-mpp-output=shm' not in gpu['args']
    assert '--pen-mpp-hevc' in gpu['args']
    preference('0')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_MPP_MODE='off'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    disabled=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--pen-mpp-output=shm' not in disabled['args'] and '--disable-accelerated-video-decode' in disabled['args']
    assert '--pen-mpp-cpu-cacheable' not in disabled['args']
    assert '--pen-mpp-hevc' not in disabled['args']
    hevc_marker.write_text('main10\n')
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'HEVC decoder capability' in result.stderr,result.stderr
    hevc_marker.unlink()
    cached_output.write_text('invalid\n')
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'CPU cache capability' in result.stderr,result.stderr
    cached_output.unlink()
    capability.write_text('cpu-clean\n');capability.chmod(0o644)
    cached_output.write_text('cached\n');cached_output.chmod(0o644);preference('1')
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_MPP_MODE='auto'),
        text=True,capture_output=True,timeout=20)
    assert result.returncode==74,(result.returncode,result.stderr)
    clean_vpu=json.loads((var/'observed').read_text().splitlines()[start])
    assert '--disable-gpu' in clean_vpu['args'] and '--pen-renderer-status=cpu-unavailable' in clean_vpu['args']
    assert '--pen-mpp-output=shm' in clean_vpu['args'] and '--pen-mpp-cpu-cacheable' in clean_vpu['args']
    assert '--disable-accelerated-video-decode' not in clean_vpu['args']
    assert not any(value.startswith('--gpu-launcher=') for value in clean_vpu['args'])
    assert clean_vpu['mali'] is None
    assert 'variant=cpu-clean hardware_video=direct-mpp-candidate' in result.stderr
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_GPU_MODE='required'),
        text=True,capture_output=True,timeout=5)
    assert result.returncode==91 and 'not packaged' in result.stderr,(result.returncode,result.stderr)
    capability.unlink();cached_output.unlink();preference('0')
    for value in ('shm','unknown\n','shm\njunk'):
        cpu_output.write_text(value)
        result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and 'MPP CPU output' in result.stderr,result.stderr
    cpu_output.unlink()
    for value in ('legacy\n','direct','direct\njunk'):
        backend.write_text(value)
        result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and 'MPP backend' in result.stderr,result.stderr
    backend.unlink()
    experiment=root/'browser-supervisor-sync-file'
    command=compile_command.copy();command[-1]=str(experiment)
    command.insert(1,'-DPEN_WAYLAND_SYNC_FILE_EXPERIMENT')
    subprocess.run(command,check=True)
    for enabled,accelerated in ((False,True),(True,True),(True,False)):
        preference('1' if accelerated else '0')
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(experiment if enabled else binary),'about:blank'],
            env=dict(env,NATIVE_GPU_TEST='placeholder'),text=True,capture_output=True,timeout=20)
        assert result.returncode==74,(result.returncode,result.stderr)
        seen=json.loads((var/'observed').read_text().splitlines()[start])
        assert seen['args'].count('--pen-wayland-sync-file')==int(enabled and accelerated)
    rga_marker=root/'rga-output';rga_marker.write_text('rga-copy-v1\n');rga_marker.chmod(0o644)
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'explicit acquire/release' in result.stderr,result.stderr
    for accelerated in (True,False):
        preference('1' if accelerated else '0')
        before=len((var/'observed').read_text().splitlines())
        before_weston=len((var/'weston-rga').read_text().splitlines())
        result=subprocess.run([str(experiment),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder'),
            text=True,capture_output=True,timeout=20)
        assert result.returncode==74,(result.returncode,result.stderr)
        rows=[json.loads(line) for line in (var/'observed').read_text().splitlines()[before:]]
        assert rows and all(row['rga_output'] is None for row in rows)
        roots=(var/'weston-rga').read_text().splitlines()[before_weston:]
        assert roots==[str(root) if '--pen-renderer-status=gpu' in row['args'] else 'direct' for row in rows],(roots,rows)
    rga_marker.unlink()
    clock_trial=root/'browser-supervisor-monotonic-clock'
    command=compile_command.copy();command[-1]=str(clock_trial)
    command.insert(1,'-DPEN_MONOTONIC_WAYLAND_CLOCK_TRIAL')
    subprocess.run(command,check=True)
    for enabled,accelerated,diagnostics in ((False,True,'1'),(True,True,'1'),(True,True,'0'),(True,False,'1')):
        preference('1' if accelerated else '0')
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(clock_trial if enabled else binary),'about:blank'],
            env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_PEN_DIAGNOSTICS=diagnostics),
            text=True,capture_output=True,timeout=20)
        assert result.returncode==74,(result.returncode,result.stderr)
        seen=json.loads((var/'observed').read_text().splitlines()[start])
        flags=[arg for arg in seen['args'] if arg.startswith('--enable-features=')]
        assert len(flags)==1
        assert ('WaylandExternalBeginFrameSource' in flags[0])==bool(enabled and accelerated and diagnostics=='1')
        assert 'WebRTCColorAccuracy' in flags[0]
        assert ('AcceleratedVideoDecoder' in flags[0])==accelerated
        assert '--pen-wayland-sync-file' not in seen['args']
    tile_marker=root/'tile-raster-policy'
    preference('1')
    for contents,mode in (('unknown\n',0o644),('cpu-tiles-v1',0o644),('cpu-tiles-v1\n',0o666)):
        tile_marker.write_text(contents);tile_marker.chmod(mode)
        result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and 'tile raster capability' in result.stderr,result.stderr
    tile_marker.unlink();tile_marker.symlink_to(var/'gpu-mode')
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'tile raster capability' in result.stderr,result.stderr
    tile_marker.unlink();tile_marker.write_text('cpu-tiles-v1\n');tile_marker.chmod(0o644)
    for diagnostics,lease in (('0','15'),('1','0')):
        start=len((var/'observed').read_text().splitlines())
        result=subprocess.run([str(binary),'about:blank'],env=dict(env,CHROMIUM_PEN_DIAGNOSTICS=diagnostics,CHROMIUM_TEST_TIMEOUT=lease),text=True,capture_output=True,timeout=5)
        assert result.returncode==2 and 'bounded Mali diagnostics' in result.stderr,result.stderr
        assert len((var/'observed').read_text().splitlines())==start
    start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_PEN_DIAGNOSTICS='1'),text=True,capture_output=True,timeout=10)
    assert result.returncode==91 and 'retrying CPU once' not in result.stderr,result.stderr
    seen=json.loads((var/'observed').read_text().splitlines()[start])
    assert seen['args'].count('--disable-gpu-rasterization')==1 and '--enable-gpu-rasterization' not in seen['args']
    assert '--pen-renderer-status=gpu' in seen['args'] and '--disable-gpu' not in seen['args']
    assert '--double-buffer-compositing' in seen['args'] and any(arg.startswith('--gpu-launcher=') for arg in seen['args'])
    assert 'Pen tile raster trial: mode=cpu-tiles compositor=gpu' in result.stderr
    preference('0');start=len((var/'observed').read_text().splitlines())
    result=subprocess.run([str(binary),'about:blank'],env=dict(env,NATIVE_GPU_TEST='placeholder',CHROMIUM_PEN_DIAGNOSTICS='1'),text=True,capture_output=True,timeout=10)
    assert result.returncode==91 and 'requires live GPU composition' in result.stderr,result.stderr
    assert len((var/'observed').read_text().splitlines())==start
    capability.write_text('cpu-clean\n');capability.chmod(0o644)
    result=subprocess.run([str(binary),'about:blank'],env=env,text=True,capture_output=True,timeout=5)
    assert result.returncode==2 and 'tile raster capability' in result.stderr,result.stderr
    capability.unlink();tile_marker.unlink()
    print('Native tile raster ASan/UBSan: exact marker, bounded Mali-only launch, real argv and no silent CPU fallback passed')
    preference('0')
    if not Path('/dev/mali0').is_char_device():
        # Compose the actual supervisor, auxiliary probe script and native
        # atomic writer. Only browser/compositor children remain fixtures.
        subprocess.run(['c++','-std=c++20','-O1','-g','-fsanitize=address,undefined',
            '-fno-pie','-no-pie','-I'+str(PROJECT/'chromium/embedder'),
            str(PROJECT/'chromium/embedder/pen_exit.cc'),str(PROJECT/'chromium/embedder/pen_state_main.cc'),
            '-o',str(root/'pen_state')],check=True)
        shutil.copy2(PROJECT/'chromium/runtime/gpu-session.sh',root/'runtime/gpu-session.sh')
        program('runtime/gpu-runtime.sh','printf forbidden > "$CHROMIUM_VAR_DIR/module-operation"\nexit 98\n')
        (root/'bin').mkdir()
        for name in ('insmod','rmmod','modprobe'):
            program('bin/'+name,'#!/bin/sh\nprintf forbidden > "$CHROMIUM_VAR_DIR/module-operation"\nexit 98\n')
        preference('1')
        for mode,expected in (('auto',74),('required',91)):
            start=len((var/'observed').read_text().splitlines())
            result=subprocess.run([str(binary),'about:blank'],env=dict(env,
                PATH=str(root/'bin')+':'+os.environ['PATH'],CHROMIUM_GPU_MODE=mode,NATIVE_GPU_TEST='placeholder'),
                text=True,capture_output=True,timeout=20)
            assert result.returncode==expected,(mode,result.returncode,result.stdout,result.stderr)
            assert 'reason=module_autoload_unvalidated' in result.stdout
            assert not (var/'module-operation').exists()
            assert (var/'gpu-profile').read_bytes()==b'cpu-unavailable'
            assert (var/'gpu-profile').stat().st_mode&0o777==0o600
            rows=[json.loads(value) for value in (var/'observed').read_text().splitlines()[start:]]
            assert len(rows)==int(mode=='auto'),rows
            if rows:
                assert '--pen-renderer-status=cpu-unavailable' in rows[0]['args'] and '--disable-gpu' in rows[0]['args']
                assert rows[0]['mali'] is None and not any(value.startswith('--gpu-launcher=') for value in rows[0]['args'])
            assert 'retrying CPU once' not in result.stderr
            assert not list(root.glob('ipc-*'))
        preference('0')
        print('Existing-device GPU policy: real supervisor/probe script/state writer, auto CPU fallback and required refusal passed')
print('Native supervisor ASan/UBSan: no run.sh, 73/75 identity, 74 cleanup, host stop and neutral browser environment passed')
unchanged_sources()
print('GPU startup ASan/UBSan: one CPU retry before presentation only; required, presented failure and owner cleanup failure never fall back')
print('CPU distribution ASan/UBSan: package capability overrides GPU preference, no GPU owner, isolated empty decoder plugins and required/invalid fail closed')

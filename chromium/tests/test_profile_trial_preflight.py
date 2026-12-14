#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run the actual collector with a fake read-only ADB boundary, never a device."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from launch_archive_fixture import seal_launch_fixture

project=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as temporary:
    root=Path(temporary);commands=root/'commands.jsonl'
    archive=root/'fixture.amr';archive.write_bytes(b'preflight fixture only')
    (root/'package-receipt.json').write_text(json.dumps({'appid':'8001237796221269',
        'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
        'gpu_mode':'off','diagnostic_capture':True,'touch_trial':True,'diagnostics':True,
        'test_url':'http://192.168.100.110:49153/data-seat.html?marker=base'}))
    seal_launch_fixture(archive,json.loads((root/'package-receipt.json').read_text()))
    adb=root/'adb'
    adb.write_text('''#!/usr/bin/python3
import atexit,json,os,sys
sys.path.insert(0,__TEST_SUPPORT__)
from remote_shell_fixture import decode_shell_frame
command,marker=decode_shell_frame(sys.argv[-1])
request=list(sys.argv[1:]);request[-1]=command
with open(os.environ['PREFLIGHT_COMMANDS'],'a') as log:log.write(json.dumps(request)+'\\n')
if marker:atexit.register(lambda:sys.stdout.write(marker+'0\\n'))
if command=='uname -m':print('aarch64')
elif command=='hostname':print('YoudaoDictionaryPen-fixture')
elif 'pidof pen_browser' in command:pass
elif command.startswith('test -e /userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269 -o -L '):print('occupied')
elif 'package' in command or '/a' in command and '/b' in command:print('free')
elif '/chromium' in command:print('fresh' if os.environ.get('CASE') in ('auto-workdir','chrome-workdir') and '/chromium/chromium' in command else 'existing')
elif os.environ.get('CASE')=='chrome-workdir' and '/data' in command:print('existing')
else:raise SystemExit('Unexpected non-read-only operation: '+command)
'''.replace('__TEST_SUPPORT__',repr(str(project/'chromium/tests'))))
    adb.chmod(0o755)
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'output'),
        '--profile-actions','--privacy-actions','--require-orderly-stop','--touch-actions','--rounds','2'],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert all(command[2]=='shell' for command in observed),observed
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ')) for command in observed),observed
    profile_receipt=json.loads((root/'package-receipt.json').read_text())
    for mode,gpu in (('released',False),('held',False),('renderer-crash',False),('renderer-crash',True)):
        (root/'package-receipt.json').write_text(json.dumps({**profile_receipt,
            'gpu_mode':'auto' if gpu else 'off',
            'test_url':profile_receipt['test_url']+('&gpu=1' if gpu else '')}))
        commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('profile-home-'+mode+('-gpu' if gpu else ''))),
            '--profile-transition-actions',*(['--profile-renderer-crash-actions'] if mode=='renderer-crash' else ['--profile-home-actions',mode]),'--touch-actions','--rounds','1',
            '--require-orderly-stop','--media-fixture-directory',str(root),*(['--gpu-actions'] if gpu else [])],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed)
    (root/'package-receipt.json').write_text(json.dumps(profile_receipt))
    protected_receipt=json.loads((root/'package-receipt.json').read_text())
    for rounds in (1,2,3):
        (root/'package-receipt.json').write_text(json.dumps({**protected_receipt,
            'gpu_mode':'auto','test_url':'http://192.168.100.110:49153/touch-latency.html'}))
        commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('gpu-latency-'+str(rounds))),
            '--latency-actions','--gpu-actions','--touch-actions','--rounds',str(rounds),
            '--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if rounds==2:
            assert not observed,'Invalid repeat count must fail before device access'
        else:
            assert 'preserve existing data' in result.stderr,result.stderr
            assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed)
    (root/'package-receipt.json').write_text(json.dumps(protected_receipt))
    protected_receipt.update(keyboard_backend='auto',gpu_mode='off',test_url='http://192.168.100.110:49153/ime-controls.html')
    for rounds in (1,2):
        (root/'package-receipt.json').write_text(json.dumps(protected_receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('auto-workdir-output-'+str(rounds))),
            '--ime-controls-actions','--ime-backend','auto','--touch-actions','--rounds',str(rounds),
            '--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands),CASE='auto-workdir'))
        assert result.returncode!=0 and 'entirely fresh workdir' in result.stderr,result.stderr
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed)
    protected_receipt['keyboard_backend']='global'
    protected_receipt['test_url']='http://192.168.100.110:49153/ime-controls.html'
    for gpu,abort in ((False,False),(True,False),(False,True),(True,True)):
        protected_receipt.update(gpu_mode='auto' if gpu else 'off',test_url='http://192.168.100.110:49153/ime-controls.html?crash=1'+('&gpu=1' if gpu else ''))
        (root/'package-receipt.json').write_text(json.dumps(protected_receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/(('renderer-crash-gpu' if gpu else 'renderer-crash-cpu')+('-abort' if abort else ''))),
            '--ime-controls-actions','--renderer-crash-actions','--touch-actions','--rounds','1',
            '--media-fixture-directory',str(root),*(['--gpu-actions'] if gpu else []),
            *(['--renderer-abort-actions'] if abort else [])],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed)
    for gpu in (False,True):
        protected_receipt.update(gpu_mode='auto' if gpu else 'off',
            test_url='http://127.0.0.1:49153/ime-controls.html?childcrash=1'+('&gpu=1' if gpu else ''))
        (root/'package-receipt.json').write_text(json.dumps(protected_receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('child-crash-gpu' if gpu else 'child-crash-cpu')),
            '--ime-controls-actions','--ime-child-crash-actions','--touch-actions','--rounds','1',
            '--require-orderly-stop','--media-fixture-directory',str(root),*(['--gpu-actions'] if gpu else [])],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed)
    for gpu,physical in ((False,False),(True,False),(False,True),(True,True)):
        protected_receipt.update(gpu_mode='auto' if gpu else 'off',
            test_url='http://192.168.100.110:49153/ime-controls.html'+('?gpu=1' if gpu else ''))
        (root/'package-receipt.json').write_text(json.dumps(protected_receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/(('ime-home-gpu' if gpu else 'ime-home-cpu')+('-physical' if physical else ''))),
            '--ime-controls-actions','--ime-home-actions','--touch-actions','--rounds','2',
            '--require-orderly-stop','--media-fixture-directory',str(root),*(['--gpu-actions'] if gpu else []),
            *(['--ime-home-key'] if physical else [])],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed)
    protected_receipt.update(gpu_mode='off',test_url='http://192.168.100.110:49153/ime-controls.html')
    for backend in ('global','textarea'):
        protected_receipt['keyboard_backend']=backend
        (root/'package-receipt.json').write_text(json.dumps(protected_receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('textarea-discovery-'+backend)),
            '--ime-controls-actions','--ime-backend','textarea','--touch-actions','--rounds','1',
            '--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        if backend=='global':
            assert 'explicit backend override' in result.stderr and not commands.read_text()
        else:
            assert 'preserve existing data' in result.stderr,result.stderr
            observed=[json.loads(line) for line in commands.read_text().splitlines()]
            assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed)
    protected_receipt['keyboard_backend']='global'
    protected_receipt['test_url']='http://127.0.0.1:49153/ime-controls.html?limits=1&frame=1'
    (root/'package-receipt.json').write_text(json.dumps(protected_receipt));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'ime-limits-frame-output'),
        '--ime-controls-actions','--ime-limits-actions','--ime-limits-iframe-actions','--touch-actions',
        '--rounds','1','--require-orderly-stop','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for gpu in (False,True):
        protected_receipt.update(gpu_mode='auto' if gpu else 'off',
            test_url='http://192.168.100.110:49153/ime-controls.html?focus=1'+('&gpu=1' if gpu else ''))
        (root/'package-receipt.json').write_text(json.dumps(protected_receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('ime-focus-gpu' if gpu else 'ime-focus-cpu')),
            '--ime-controls-actions','--ime-focus-actions','--touch-actions','--rounds','1',
            '--require-orderly-stop','--media-fixture-directory',str(root),*(['--gpu-actions'] if gpu else [])],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed),observed
    protected_receipt.update(gpu_mode='auto',test_url='http://127.0.0.1:49153/ime-controls.html?limits=1&frame=1&gpu=1')
    (root/'package-receipt.json').write_text(json.dumps(protected_receipt));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'gpu-ime-limits-frame-output'),
        '--ime-controls-actions','--ime-limits-actions','--ime-limits-iframe-actions','--gpu-actions','--touch-actions',
        '--rounds','1','--require-orderly-stop','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed),observed
    protected_receipt['gpu_mode']='off'
    protected_receipt['test_url']='http://127.0.0.1:49153/data-seat.html?marker=base&extended=1'
    (root/'package-receipt.json').write_text(json.dumps(protected_receipt))
    commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'extended-privacy-output'),
        '--profile-actions','--privacy-actions','--privacy-cache-actions','--touch-actions','--rounds','2',
        '--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    storage_receipt=json.loads((root/'package-receipt.json').read_text())
    storage_receipt['test_url']='http://127.0.0.1:49153/data-seat.html?marker=base&extended=1&capture=1'
    (root/'package-receipt.json').write_text(json.dumps(storage_receipt));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'capture-output'),
        '--capture-denial-actions','--touch-actions','--rounds','1','--require-orderly-stop',
        '--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    storage_receipt.update(test_url='http://192.168.100.110:49153/data-seat.html?marker=writea')
    (root/'package-receipt.json').write_text(json.dumps(storage_receipt))
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'storage-output'),
        '--storage-actions','--host-resource-actions','--touch-actions','--rounds','10','--require-orderly-stop','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ')) for command in observed),observed
    receipt=json.loads((root/'package-receipt.json').read_text())
    receipt['test_url']='http://192.168.100.110:49153/settings-seat.html'
    (root/'package-receipt.json').write_text(json.dumps(receipt))
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'settings-output'),
        '--settings-actions','--web-settings-actions','--require-orderly-stop','--touch-actions','--rounds','2','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ')) for command in observed),observed
    receipt=json.loads((root/'package-receipt.json').read_text());receipt['test_url']='';receipt['keyboard_backend']='global'
    (root/'package-receipt.json').write_text(json.dumps(receipt))
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'startup-output'),
        '--startup-actions','--startup-fixture-url','http://192.168.100.110:49153/settings-seat.html',
        '--touch-actions','--rounds','2','--require-orderly-stop','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ')) for command in observed),observed
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'library-output'),
        '--library-actions','--library-fixture-url','http://192.168.100.110:49153/library-seat.html',
        '--touch-actions','--rounds','2','--require-orderly-stop','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ')) for command in observed),observed
    receipt=json.loads((root/'package-receipt.json').read_text());receipt['test_url']='http://192.168.100.110:49153/compare-scroll.html?native=1'
    (root/'package-receipt.json').write_text(json.dumps(receipt))
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'performance-output'),
        '--performance-actions','--touch-actions','--rounds','3','--require-orderly-stop','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ')) for command in observed),observed
    for gpu in (False,True):
        for count in (6,3):
            paired=dict(receipt,gpu_mode='auto' if gpu else 'off',
                test_url='http://192.168.100.110:49153/compare-scroll.html?native=1&manual=1')
            (root/'package-receipt.json').write_text(json.dumps(paired));commands.write_text('')
            result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
                '--serial','fixture','--archive',str(archive),'--output',str(root/('performance-pairs-'+str(gpu)+'-'+str(count))),
                '--performance-actions','--performance-sampling','paired','--touch-actions','--rounds',str(count),
                '--require-orderly-stop','--media-fixture-directory',str(root),*(['--gpu-actions'] if gpu else [])],
                text=True,capture_output=True,timeout=10,
                env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
            assert result.returncode!=0
            observed=[json.loads(line) for line in commands.read_text().splitlines()]
            if count==6:assert 'preserve existing data' in result.stderr,result.stderr
            else:assert not observed,observed
            assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','insmod ','rmmod ')) for command in observed),observed
    for gpu in (False,True):
        for policy in ('edges','full'):
            traced=dict(receipt,gpu_mode='auto' if gpu else 'off',
                test_url='http://192.168.100.110:49153/compare-scroll.html?native=1&manual=1')
            (root/'package-receipt.json').write_text(json.dumps(traced));commands.write_text('')
            result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
                '--serial','fixture','--archive',str(archive),'--output',str(root/('performance-trace-'+str(gpu)+'-'+policy)),
                '--performance-actions','--performance-sampling',policy,'--performance-trace','--touch-actions','--rounds','3',
                '--require-orderly-stop','--media-fixture-directory',str(root),*(['--gpu-actions'] if gpu else [])],
                text=True,capture_output=True,timeout=10,
                env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
            assert result.returncode!=0
            observed=[json.loads(line) for line in commands.read_text().splitlines()]
            if policy=='edges':assert 'preserve existing data' in result.stderr,result.stderr
            else:assert not observed,observed
            assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','insmod ','rmmod ')) for command in observed),observed
    invalid_edges=dict(receipt,gpu_mode='off',test_url='http://192.168.100.110:49153/compare-scroll.html?native=1')
    (root/'package-receipt.json').write_text(json.dumps(invalid_edges));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'performance-edges-without-gate'),
        '--performance-actions','--performance-sampling','edges','--touch-actions','--rounds','3',
        '--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and not commands.read_text(),result.stderr
    receipt['test_url']='http://192.168.100.110:49153/touch-latency.html'
    (root/'package-receipt.json').write_text(json.dumps(receipt))
    commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'latency-output'),
        '--latency-actions','--touch-actions','--rounds','3','--require-orderly-stop','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ')) for command in observed),observed
    receipt['test_url']='http://192.168.100.110:49153/ime-controls.html'
    receipt['keyboard_backend']='global'
    (root/'package-receipt.json').write_text(json.dumps(receipt))
    commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'ime-controls-output'),
        '--ime-controls-actions','--touch-actions','--rounds','1','--require-orderly-stop','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ')) for command in observed),observed
    receipt['test_url']='http://192.168.100.110:49153/compare-scroll.html?native=1'
    receipt['gpu_mode']='auto'
    (root/'package-receipt.json').write_text(json.dumps(receipt))
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'gpu-performance-output'),
        '--performance-actions','--gpu-actions','--touch-actions','--rounds','1','--require-orderly-stop','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','insmod ','rmmod ')) for command in observed),observed
    receipt=json.loads((root/'package-receipt.json').read_text());receipt['gpu_mode']='off'
    receipt['gpu_startup_override']='off'
    for gpu in (False,True):
        for backend in ('direct','legacy'):
            media_receipt=dict(receipt,gpu_mode='auto' if gpu else 'off',
                test_url='http://192.168.100.110:49153/rotation-seat.html',
                mpp_backend=backend,mpp_cpu_output=True,mpp_cpu_cacheable=True,
                distribution_variant='gpu-private' if gpu else 'cpu-clean')
            (root/'package-receipt.json').write_text(json.dumps(media_receipt));commands.write_text('')
            result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
                '--serial','fixture','--archive',str(archive),
                '--output',str(root/('rotation-media-'+str(gpu)+'-'+backend)),
                '--media-actions','--fixture-directory',str(root),*(['--gpu-actions'] if gpu else [])],
                text=True,capture_output=True,timeout=10,
                env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
            assert result.returncode!=0
            observed=[json.loads(line) for line in commands.read_text().splitlines()]
            if backend=='direct':assert 'preserve existing data' in result.stderr,result.stderr
            else:assert not observed,observed
            assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed),observed
    receipt['test_url']='http://192.168.100.110:49153/data-seat.html?marker=base'
    (root/'package-receipt.json').write_text(json.dumps(receipt))
    commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'migration-output'),
        '--migration-actions','--touch-actions','--rounds','2','--require-orderly-stop','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode==2 and 'unrecognized arguments: --migration-actions' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not observed,'Removed migration trial reached device access'
    chrome_receipt=dict(receipt,gpu_mode='off',test_url='http://192.168.100.110:49153/rotation-seat.html')
    (root/'package-receipt.json').write_text(json.dumps(chrome_receipt));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'portrait-chrome'),
        '--chrome-actions','--fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed)
    commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'invalid-gpu-raster-trace'),
        '--performance-gpu-raster-trace'],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'GPU command tracing requires' in result.stderr,result.stderr
    assert not commands.read_text()
    commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'invalid-chromium-trace'),
        '--performance-chromium-trace'],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'requires native timing trace' in result.stderr,result.stderr
    assert not commands.read_text()
    for flags in (['--performance-trace'],['--performance-actions','--performance-trace'],
            ['--performance-actions','--performance-trace','--performance-sampling','edges','--performance-duration','60']):
        commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/'invalid-trace'),*flags],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0 and '20-second edges-only' in result.stderr,result.stderr
        assert not commands.read_text(),'Invalid tracing must fail before any device access'
    (root/'package-receipt.json').write_text(json.dumps(chrome_receipt));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'portrait-non-browser-data'),
        '--chrome-actions','--fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands),CASE='chrome-workdir'))
    assert result.returncode!=0 and 'unoccupied app/data path' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed)
    for seconds in (20,60):
        performance_receipt=dict(chrome_receipt,
            test_url='http://192.168.100.110:49153/rotation-seat.html?performance=1&duration=20000&heavy=1')
        (root/'package-receipt.json').write_text(json.dumps(performance_receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('dense-'+str(seconds))),
            '--performance-actions','--performance-heavy','--performance-duration',str(seconds),
            '--fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if seconds!=20:assert not observed
        else:assert 'preserve existing data' in result.stderr,result.stderr
        assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed)
    receipt.update(gpu_mode='off',keyboard_backend='global',
        test_url='http://192.168.100.110:49153/rotation-seat.html?ime=1')
    (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'rotation-ime-output'),
        '--ime-actions','--fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed),observed
    receipt['test_url']='http://192.168.100.110:49153/data-seat.html?marker=base'
    (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'profile-transition-output'),
        '--profile-transition-actions','--touch-actions','--rounds','1','--require-orderly-stop',
        '--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'profile-mode-failure-output'),
        '--profile-transition-actions','--profile-mode-failure-actions','--touch-actions','--rounds','1',
        '--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    receipt.update(gpu_mode='auto',test_url='http://192.168.100.110:49153/input-seat.html?gpu=1')
    (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'gpu-restart-output'),
        '--gpu-actions','--gpu-restart-actions','--gesture-actions','--touch-actions','--rounds','1',
        '--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed),observed
    for backend,query in (('direct','mode=local&transitions=1'),('legacy','mode=local&transitions=1'),('direct','mode=local')):
        receipt.update(gpu_mode='auto',mpp_backend=backend,test_url='http://192.168.100.110:49153/media-seat.html?'+query)
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('media-transition-'+backend+str(len(query)))),
            '--media-actions','local','--mpp-actions','--media-transition-actions','--gpu-actions','--touch-actions',
            '--rounds','1','--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if backend=='direct' and query.endswith('transitions=1'):
            assert 'preserve existing data' in result.stderr,result.stderr
        else:assert not observed,observed
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for backend,query,cycles in (('direct','mse=1',1),('legacy','mse=1',1),('direct','mse=0',1),
            ('direct','mse=1&cycles=10',10),('direct','mse=1&cycles=10',1),('direct','mse=1',10)):
        receipt.update(gpu_mode='auto',mpp_backend=backend,test_url='http://192.168.100.110:49153/mse-seat.html?'+query)
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('mse-'+backend+str(cycles)+query[-1])),
            '--media-actions','local','--mpp-actions','--mse-actions','--gpu-actions','--touch-actions',
            '--mse-cycles',str(cycles),
            '--rounds','1','--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if backend=='direct' and query==('mse=1' if cycles==1 else 'mse=1&cycles=10'):
            assert 'preserve existing data' in result.stderr,result.stderr
        else:assert not observed,observed
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for enabled,backend in ((True,'direct'),(False,'direct'),(True,'legacy')):
        receipt.update(gpu_mode='off',mpp_backend=backend,mpp_cpu_output=enabled,
            test_url='http://192.168.100.110:49153/media-seat.html?mode=local&color=1')
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('cpu-vpu-'+backend+str(enabled))),
            '--media-actions','local','--mpp-actions','--cpu-vpu-actions','--media-color-actions','--touch-actions',
            '--rounds','1','--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if enabled and backend=='direct':assert 'preserve existing data' in result.stderr,result.stderr
        else:assert not observed,observed
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for backing in ('tmpfs','legacy'):
        receipt.update(gpu_mode='off',mpp_backend='direct',mpp_cpu_output=True,shared_memory_backend=backing,
            test_url='http://192.168.100.110:49153/media-seat.html?mode=local&color=1')
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('cpu-vpu-shm-'+backing)),
            '--media-actions','local','--mpp-actions','--cpu-vpu-actions','--cpu-vpu-timing','--cpu-vpu-ram-shm',
            '--media-color-actions','--touch-actions','--rounds','1','--require-orderly-stop','--media-fixture-directory',str(root)],
            text=True,capture_output=True,timeout=10,env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if backing=='tmpfs':assert 'preserve existing data' in result.stderr,result.stderr
        else:assert not observed,observed
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for cached,expected in ((True,'on'),(False,'off'),(False,'on'),(True,'off')):
        receipt.update(gpu_mode='off',mpp_backend='direct',mpp_cpu_output=True,shared_memory_backend='tmpfs',mpp_cpu_cacheable=cached,
            test_url='http://192.168.100.110:49153/media-seat.html?mode=local&color=1')
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('cpu-vpu-cache-'+str(cached)+expected)),
            '--media-actions','local','--mpp-actions','--cpu-vpu-actions','--cpu-vpu-timing','--cpu-vpu-ram-shm',
            '--cpu-vpu-cacheable',expected,'--media-color-actions','--touch-actions','--rounds','1','--require-orderly-stop',
            '--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if cached==(expected=='on'):assert 'preserve existing data' in result.stderr,result.stderr
        else:assert not observed,observed
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for variant,mode in (('cpu-clean','auto'),('cpu-clean','off'),('gpu-private','auto'),('gpu-private','off')):
        receipt.update(distribution_variant=variant,gpu_mode=mode,mpp_backend='direct',mpp_cpu_output=True,
            shared_memory_backend='tmpfs',mpp_cpu_cacheable=True,
            test_url='http://192.168.100.110:49153/media-seat.html?mode=local&color=1')
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('clean-vpu-'+variant+mode)),
            '--media-actions','local','--mpp-actions','--cpu-vpu-actions','--cpu-vpu-clean','--cpu-vpu-timing','--cpu-vpu-ram-shm',
            '--cpu-vpu-cacheable','on','--media-color-actions','--touch-actions','--rounds','1','--require-orderly-stop',
            '--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if variant=='cpu-clean':assert 'preserve existing data' in result.stderr,result.stderr
        else:assert not observed,observed
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for variant,backend,output in (('cpu-clean','direct',True),('cpu-clean','direct',False),
            ('gpu-private','direct',True),('cpu-clean','legacy',True)):
        receipt.update(distribution_variant=variant,gpu_mode='auto',mpp_backend=backend,mpp_cpu_output=output,
            test_url='http://192.168.100.110:49153/media-seat.html?mode=webrtc&color=1')
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('cpu-vpu-rtc-'+variant+backend+str(output))),
            '--media-actions','webrtc','--mpp-actions','--cpu-vpu-rtc-actions','--media-color-actions','--touch-actions',
            '--rounds','1','--require-orderly-stop','--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if variant=='cpu-clean' and backend=='direct' and output:
            assert 'preserve existing data' in result.stderr,result.stderr
        else:assert not observed,observed
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for mixer in ('single','upstream',None):
        receipt.update(distribution_variant='cpu-clean',gpu_mode='auto',mpp_backend='direct',mpp_cpu_output=True,
            test_url='http://192.168.100.110:49153/media-seat.html?mode=webrtc&color=1&audio=mix')
        if mixer:receipt['audio_mixer_policy']=mixer
        else:receipt.pop('audio_mixer_policy',None)
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('audio-mixer-'+str(mixer))),
            '--media-actions','webrtc','--mpp-actions','--cpu-vpu-rtc-actions','--media-color-actions','--touch-actions',
            '--audio-mixer-actions','--volume-actions','--rounds','1','--require-orderly-stop',
            '--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if mixer=='single':assert 'preserve existing data' in result.stderr,result.stderr
        else:assert not observed,observed
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for variant,backend,shared,cycles in (('cpu-clean','direct',True,1),('cpu-clean','direct',True,10),
            ('gpu-private','direct',True,1),('cpu-clean','legacy',True,1),('cpu-clean','direct',False,1)):
        query='mse=1'+('&cycles=10' if cycles==10 else '')
        receipt.update(distribution_variant=variant,gpu_mode='auto',mpp_backend=backend,mpp_cpu_output=shared,
            test_url='http://192.168.100.110:49153/mse-seat.html?'+query)
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('cpu-mse-'+variant+backend+str(shared)+str(cycles))),
            '--media-actions','local','--mpp-actions','--mse-actions','--cpu-vpu-mse-actions','--touch-actions',
            '--mse-cycles',str(cycles),'--rounds','1','--require-orderly-stop','--media-fixture-directory',str(root)],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if variant=='cpu-clean' and backend=='direct' and shared:
            assert 'preserve existing data' in result.stderr,result.stderr
        else:assert not observed,observed
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for mixer in ('single','upstream'):
        receipt.update(distribution_variant='gpu-private',gpu_mode='auto',mpp_backend='direct',audio_mixer_policy=mixer,
            test_url='http://192.168.100.110:49153/media-seat.html?mode=webrtc&color=1&audio=mix')
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('gpu-audio-'+mixer)),
            '--media-actions','webrtc','--mpp-actions','--gpu-actions','--media-color-actions','--touch-actions',
            '--audio-mixer-actions','--volume-actions','--rounds','1','--require-orderly-stop',
            '--media-fixture-directory',str(root)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        if mixer=='single':assert 'preserve existing data' in result.stderr,result.stderr
        else:assert not observed,observed
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for script,flags in (
        ('miniapp_rotation_trial.py',['--performance-webgl']),
        ('miniapp_rotation_trial.py',['--performance-actions','--performance-webgl']),
        ('miniapp_rotation_trial.py',['--performance-actions','--performance-webgl','--gpu-actions','--performance-heavy']),
        ('miniapp_session_trial.py',['--ime-preview-cancel-actions','--ime-controls-actions','--touch-actions','--rounds','1','--media-fixture-directory',str(root)]),
        ('miniapp_session_trial.py',['--ime-preview-cancel-expect','keep'])):
        commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests'/script),
            '--serial','fixture','--archive',str(archive),'--output',str(root/'invalid-new-mode'),*flags],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0 and not commands.read_text(),result.stderr
    receipt.update(gpu_mode='off',keyboard_backend='global',test_url='http://192.168.100.110:49153/ime-controls.html?preview=1')
    (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'preview-occupied'),
        '--ime-preview-cancel-actions','--ime-preview-cancel-expect','keep','--ime-controls-actions',
        '--touch-actions','--rounds','1','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed),observed
    for flags in (
        ['--performance-rounds','15'],
        ['--performance-actions','--performance-rounds','15','--performance-heavy'],
        ['--performance-actions','--performance-rounds','15','--performance-heavy','--performance-duration','60'],
        ['--performance-actions','--performance-rounds','15','--performance-heavy','--performance-duration','60',
         '--performance-layout','native','--performance-sampling','edges']):
        commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/'invalid-soak'),*flags],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0 and not commands.read_text(),result.stderr
    for budget in (600,1800):
        receipt.update(gpu_mode='auto',diagnostic_timeout_seconds=budget,
            test_url='http://192.168.100.110:49153/rotation-seat.html?performance=1&duration=60000&webgl=1&gpu=1')
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('soak-'+str(budget))),
            '--performance-actions','--gpu-actions','--performance-webgl','--performance-rounds','15',
            '--performance-duration','60','--performance-layout','native','--fixture-directory',str(root)],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0
        if budget==600:assert '1800-second' in result.stderr and not commands.read_text(),result.stderr
        else:
            assert 'preserve existing data' in result.stderr,result.stderr
            observed=[json.loads(line) for line in commands.read_text().splitlines()]
            assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed)
    receipt.update(gpu_mode='off',keyboard_backend='global',
        test_url='http://192.168.100.110:49153/dialog-seat.html')
    (root/'package-receipt.json').write_text(json.dumps(receipt))
    for flags in (
        ['--dialog-actions'],
        ['--dialog-actions','--touch-actions','--rounds','2','--media-fixture-directory',str(root)],
        ['--dialog-actions','--touch-actions','--rounds','1','--media-fixture-directory',str(root),'--gpu-actions'],
        ['--dialog-actions','--touch-actions','--rounds','1','--media-fixture-directory',str(root),'--require-orderly-stop']):
        commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/'dialog-protected'),*flags],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0,result.stderr
        if '--require-orderly-stop' in flags:
            assert 'preserve existing data' in result.stderr,result.stderr
            observed=[json.loads(line) for line in commands.read_text().splitlines()]
            assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed)
        else:
            assert not commands.read_text(),result.stderr
    for loopback in (False,True):
        receipt['test_url']='http://'+('127.0.0.1' if loopback else '192.168.100.110')+':49153/dialog-seat.html'
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/'extended-dialog-protected'),
            '--dialog-actions','--dialog-extended-actions','--touch-actions','--rounds','1',
            '--media-fixture-directory',str(root),'--require-orderly-stop'],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0,result.stderr
        if loopback:
            assert 'preserve existing data' in result.stderr,result.stderr
            observed=[json.loads(line) for line in commands.read_text().splitlines()]
            assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed)
        else:
            assert not commands.read_text(),result.stderr
    for gpu in (False,True):
        receipt.update(gpu_mode='auto' if gpu else 'off',keyboard_backend='global',
            test_url='http://192.168.100.110:49153/rotation-seat.html?dialog=1'+('&gpu=1' if gpu else ''))
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('rotated-dialog-'+str(gpu))),
            '--dialog-actions','--fixture-directory',str(root),*(['--gpu-actions'] if gpu else [])],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
        observed=[json.loads(line) for line in commands.read_text().splitlines()]
        assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push','insmod ','rmmod ')) for command in observed)
    commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'invalid-rotated-dialog'),
        '--dialog-actions','--ime-actions','--fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and not commands.read_text(),result.stderr
    receipt.update(gpu_mode='off',keyboard_backend='global',
        test_url='http://192.168.100.110:49153/dialog-seat.html?leave=1')
    (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'tab-departure-occupied'),
        '--dialog-actions','--tab-departure-actions','--touch-actions','--rounds','1',
        '--media-fixture-directory',str(root),'--require-orderly-stop'],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and 'preserve existing data' in result.stderr,result.stderr
    observed=[json.loads(line) for line in commands.read_text().splitlines()]
    assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed)
    commands.write_text('')
    result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_session_trial.py'),
        '--serial','fixture','--archive',str(archive),'--output',str(root/'invalid-tab-departure'),
        '--tab-departure-actions','--touch-actions','--rounds','1','--media-fixture-directory',str(root)],
        text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
    assert result.returncode!=0 and not commands.read_text(),result.stderr
    for gpu,valid in ((False,True),(True,True),(False,False)):
        receipt.update(gpu_mode='auto' if gpu else 'off',keyboard_backend='global',
            test_url='http://192.168.100.110:49153/rotation-seat.html?performance=1&duration=10000&heavy=1&physical=1'+('&gpu=1' if gpu else ''))
        (root/'package-receipt.json').write_text(json.dumps(receipt));commands.write_text('')
        result=subprocess.run([sys.executable,str(project/'chromium/tests/miniapp_rotation_trial.py'),
            '--serial','fixture','--archive',str(archive),'--output',str(root/('physical-scroll-'+str(gpu)+str(valid))),
            '--performance-actions','--performance-heavy','--physical-scroll-trace','--performance-layout','native',
            '--performance-duration','10','--performance-rounds','1','--performance-sampling','edges',
            '--performance-trace',*(['--performance-chromium-trace'] if valid else []),
            '--fixture-directory',str(root),*(['--gpu-actions'] if gpu else [])],
            text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],PREFLIGHT_COMMANDS=str(commands)))
        assert result.returncode!=0,result.stderr
        if valid:
            assert 'preserve existing data' in result.stderr,result.stderr
            observed=[json.loads(line) for line in commands.read_text().splitlines()]
            assert not any(any(op in command[-1] for op in ('install ','start ','rm ','kill ','mkdir ','push')) for command in observed)
        else:assert not commands.read_text(),result.stderr
print('Actual trials reject existing data before install/start/cleanup')

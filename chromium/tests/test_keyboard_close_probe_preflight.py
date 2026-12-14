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
"""Run the real API probe preflight against occupied/foreign fake devices."""
import hashlib
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

runner = Path(__file__).with_name('keyboard_close_probe_trial.py')
tree = ast.parse(runner.read_text())
function = next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='returned_after_open')
namespace = {}
exec(compile(ast.Module(body=[function],type_ignores=[]),str(runner),'exec'),namespace)
returned = namespace['returned_after_open']
initial = {'phase':'show','visible':True,'uuid':''}
opened = {'phase':'open','visible':True,'uuid':'owner'}
assert not returned([initial,opened]),'Initial onShow is not proof of input-app return'
assert returned([initial,opened,initial])
assert not returned([initial,opened,initial,opened]),'A previous return cannot cover a newer request'
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    archive = root/'test.amr';archive.write_bytes(b'preflight only')
    (root/'package-receipt.json').write_text(json.dumps({'kind':'isolated_keyboard_close_probe',
        'appid':'8001237796221269','mode':'uuid','tag':'123',
        'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest()}))
    adb = root/'adb'
    adb.write_text('''#!/usr/bin/python3
import json,os,sys
with open(os.environ['COMMANDS'],'a') as log:log.write(json.dumps(sys.argv[1:])+'\\n')
command=sys.argv[-1]
if command=='uname -m':print('armv7l' if os.environ['CASE']=='foreign' else 'aarch64')
elif command=='hostname':print('YoudaoDictionaryPen-fixture')
elif command.startswith('pidof pen_browser'):pass
elif command.startswith('test -e '):print('free' if os.environ['CASE']=='reused' else 'occupied')
elif command=='cat /etc/miniapp/resources/cfg.json':print(json.dumps({'screen':{'width':960,'height':266,'direction':270,'tp_direction':270,'tp_xoffset':113,'tp_yoffset':0},'device':{'tp':'/dev/input/by-path/hyn_ts'}}))
elif command=='pidof miniapp':print('1234')
elif '/proc/1234/stat' in command:print('99')
elif command.startswith('grep -E '):print('IME_CLOSE_PROBE {"t":"123","p":"mounted","v":true,"u":""}')
else:raise SystemExit('Unexpected mutation: '+command)
''');adb.chmod(0o755)
    for case in ('foreign','occupied','reused'):
        commands = root/(case+'.jsonl')
        result = subprocess.run([sys.executable,str(runner),'--serial','fixture','--archive',str(archive),
            '--output',str(root/(case+'-result'))],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],COMMANDS=str(commands),CASE=case))
        assert result.returncode != 0,result.stdout
        if case == 'occupied':assert 'Do not touch existing test app/data' in result.stderr,result.stderr
        if case == 'reused':assert 'Probe tag already used' in result.stderr,result.stderr
        observed = [json.loads(line) for line in commands.read_text().splitlines()]
        assert all(command[2]=='shell' for command in observed)
        assert not any(any(operation in command[-1] for operation in ('install ','start ','rm ','kill ','mkdir ')) for command in observed)
    commands=root/'cursor-invalid.jsonl'
    result=subprocess.run([sys.executable,str(runner),'--serial','fixture','--archive',str(archive),
        '--output',str(root/'cursor-result'),'--cursor-confirm'],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],COMMANDS=str(commands),CASE='occupied'))
    assert result.returncode!=0 and not commands.exists(),'Unicode confirmation requires an explicit cursor-observation archive before ADB'
    metadata=json.loads((root/'package-receipt.json').read_text())
    metadata.update(mode='observe',cursor_layout=True,component_cursor=True)
    (root/'package-receipt.json').write_text(json.dumps(metadata))
    commands=root/'component-invalid.jsonl'
    result=subprocess.run([sys.executable,str(runner),'--serial','fixture','--archive',str(archive),
        '--output',str(root/'component-result')],text=True,capture_output=True,timeout=10,
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],COMMANDS=str(commands),CASE='occupied'))
    assert result.returncode!=0 and not commands.exists(),'Component observation cannot silently skip its required global-confirm action'
print('IME API probe refuses non-ARM64, occupied app/data and reused lifecycle tags before mutation')

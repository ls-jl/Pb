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
import ast
import copy
import json
import mmap
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from native_map_snapshot import snapshot_paths,validate_snapshot
from native_process_sample import stat_identity


class MapSnapshotTests(unittest.TestCase):
    def sample(self):
        return dict(version=1,pid=42,birth='99',complete=True,atomic=False,
            consistent_passes=2,retries=0,duration_ns=1000000,mappings=[dict(
                start='0000000000001000',end='0000000000002000',path_hex=b'/lib/libmali.so.1'.hex())])

    def test_strict_snapshot_contract_and_binary_safe_paths(self):
        good=self.sample()
        for raw in (b'/lib/libmali.so.1',b'/tmp/line]\nnext\r\xff (deleted)'):
            value=copy.deepcopy(good);value['mappings'][0]['path_hex']=raw.hex()
            paths,meta=validate_snapshot(value,'42','99')
            self.assertEqual(paths[0].encode('utf-8','surrogateescape'),raw)
            self.assertEqual(meta['mapping_count'],1);self.assertNotIn('mappings',meta)
        for update in (dict(version=True),dict(pid=43),dict(birth='100'),dict(complete=False),dict(atomic=True),
            dict(consistent_passes=1),dict(retries=3),dict(duration_ns=0),dict(duration_ns=250000000),
            dict(mappings=[]),dict(mappings=True)):
            with self.subTest(update=update),self.assertRaises(AssertionError):validate_snapshot(dict(good,**update),'42','99')
        for update in (dict(start='-1'),dict(end='0000000000001000'),dict(path_hex='00'),dict(path_hex='ff0'),
            dict(path_hex='FF'),dict(path_hex=''),dict(path_hex='aa'*4096),dict(extra=True)):
            value=copy.deepcopy(good);value['mappings'][0].update(update)
            with self.subTest(update=update),self.assertRaises(AssertionError):validate_snapshot(value,42,99)
        value=copy.deepcopy(good);value['mappings']*=2
        with self.assertRaises(AssertionError):validate_snapshot(value,42,99)

    def test_adapter_does_not_retry_or_replace_incomplete_or_wrong_identity(self):
        probe='/userdisk/pen-owned/proc-maps';exe='/userdisk/owned/pen_browser';good=self.sample();commands=[]
        def shell(command):commands.append(command);return json.dumps(good)
        self.assertEqual(snapshot_paths(shell,probe,'42','99',exe)[0],['/lib/libmali.so.1'])
        self.assertEqual(commands,['/bin/timeout -s KILL 3 '+probe+' 42 99 '+exe])
        with self.assertRaises(AssertionError):
            snapshot_paths(lambda cmd:json.dumps(good)[:-1]+',"pid":42}',probe,42,99,exe)
        for bad in ('/tmp/probe','/userdisk/pen-owned/../proc-maps','/userdisk/other/proc-maps'):
            with self.assertRaises(AssertionError):snapshot_paths(shell,bad,42,99,exe)
        def failed(command):raise subprocess.CalledProcessError(1,['probe'])
        with self.assertRaises(subprocess.CalledProcessError):snapshot_paths(failed,probe,42,99,exe)

    def test_gpu_or_driver_actor_builds_native_observer_and_wires_both_scope_calls(self):
        source=Path(__file__).with_name('miniapp_rotation_trial.py');tree=ast.parse(source.read_text())
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        block=next(n for n in main.body if isinstance(n,ast.If)
            and any(isinstance(child,ast.ImportFrom) and child.module=='native_map_snapshot' for child in n.body))
        for gpu in (False,True):
            for driver in (False,True):
                enabled=gpu or driver
                scope=dict(args=SimpleNamespace(gpu_actions=gpu,driver_search_actions=driver,output=Path('/unused')),evidence={},
                    PROJECT=source.resolve().parents[2],shell=lambda cmd:'supported',map_probe=None)
                with patch('native_map_snapshot.build_probe',return_value=(Path('/unused/proc-maps'),{'binary_sha256':'a'*64})) as build:
                    exec(compile(ast.Module(body=[block],type_ignores=[]),str(source),'exec'),scope)
                    self.assertEqual(build.call_count,int(enabled))
                    self.assertEqual(scope['map_probe'],Path('/unused/proc-maps') if enabled else None)
        call=next(n for n in ast.walk(main) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='run_performance_checks')
        field=next(k.value for k in call.keywords if k.arg=='mapping_probe')
        self.assertEqual(eval(compile(ast.Expression(body=field),str(source),'eval'),dict(
            remote='/userdisk/pen-owned',map_probe=True,evidence={'map_probe':{'binary_sha256':'a'*64}})),
            ('/userdisk/pen-owned/proc-maps','a'*64))
        scope_call=next(n for n in ast.walk(main) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
            and n.func.attr=='check_output' and 'scope-observation.json' in ast.unparse(n))
        self.assertIn("'--map-probe-sha256'",ast.unparse(scope_call))

    def test_actual_cli_and_fault_paths_under_sanitizers(self):
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix='proc-map-tests-') as temporary:
            root=Path(temporary);probe=root/'probe';tests=root/'tests'
            common=['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fno-pie','-no-pie']
            subprocess.run([*common,str(project/'tools/diagnostics/pen_proc_map_snapshot.c'),'-o',str(probe)],check=True)
            subprocess.run([*common,'-fsanitize=address,undefined','-fno-omit-frame-pointer',
                str(Path(__file__).with_name('proc_map_snapshot_test.c')),'-o',str(tests)],check=True)
            env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
            subprocess.run([str(tests)],check=True,env=env,timeout=20)
            pid=os.getpid();birth=stat_identity(Path(f'/proc/{pid}/stat').read_text())['birth']
            exe=str(Path(f'/proc/{pid}/exe').resolve(strict=True))
            path=os.fsencode(root)+b'/line]\nnext\r\xff'
            fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_EXCL,0o600)
            try:
                os.ftruncate(fd,4096)
                with mmap.mmap(fd,4096) as mapping:
                    mapping[0]=1
                    value=json.loads(subprocess.check_output([str(probe),str(pid),birth,exe],text=True,timeout=3))
                    paths,meta=validate_snapshot(value,pid,birth)
                    self.assertIn(path,[p.encode('utf-8','surrogateescape') for p in paths])
                    self.assertEqual(meta['consistent_passes'],2)
            finally:os.close(fd)
            for args in (['1',birth,exe],[str(pid),str(int(birth)+1),exe],[str(pid),birth,'/wrong/exe'],['bad',birth,exe]):
                result=subprocess.run([str(probe),*args],text=True,capture_output=True,timeout=3)
                self.assertNotEqual(result.returncode,0);self.assertEqual(result.stdout,'')


if __name__=='__main__':unittest.main()

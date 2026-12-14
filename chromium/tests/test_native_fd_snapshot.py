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
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from native_fd_snapshot import snapshot_fds,snapshot_dma_objects,validate_dma_snapshot,dma_object_summary
from native_process_sample import stat_identity
from types import SimpleNamespace
from unittest.mock import Mock,patch


class ProcFDTests(unittest.TestCase):
    def test_native_error_metadata_is_preserved_without_accepting_an_incomplete_scan(self):
        detail=dict(kind='proc-fd-snapshot-error',version=1,pid=42,birth='99',complete=False,
                    errno=2,phase='scan',attempts=3,owner_checked=True)
        for change in ({},{'birth':'100'},{'complete':True},{'phase':'/private/path'},{'attempts':True}):
            failed=subprocess.CalledProcessError(75,['redacted'],output=json.dumps({**detail,**change},separators=(',',':')))
            def shell(command):raise failed
            with self.assertRaises(subprocess.CalledProcessError) as caught:
                snapshot_fds(shell,'/userdisk/pen-owned/proc-fds','42','99','/userdisk/owned/pen_browser')
            record=caught.exception.pen_fd_observation
            self.assertTrue(record['all_entries_required'])
            self.assertEqual(record['native_detail'],detail if not change else None)
            self.assertNotIn('/private',json.dumps(record))

    def test_detailed_snapshot_deduplicates_only_matching_objects_and_refuses_partial_data(self):
        value=dict(version=2,pid=42,birth='99',complete=True,atomic=False,fd_count=80,named_dma_buf_fds=3,
            mpp_fds=2,retries=0,duration_ns=1000,consistent_passes=2,dma_objects=[
                dict(fd=5,device='7',inode='100',bytes=8192),dict(fd=6,device='7',inode='100',bytes=8192),
                dict(fd=8,device='7',inode='101',bytes=12288)])
        commands=[]
        def shell(command):commands.append(command);return json.dumps(value)
        self.assertEqual(snapshot_dma_objects(shell,'/userdisk/pen-owned/proc-fds','42','99','/userdisk/owned/pen_browser'),value)
        self.assertTrue(commands[0].endswith(' --dma-objects'))
        result=dma_object_summary(value)
        self.assertEqual((result['named_descriptors'],result['unique_objects'],result['descriptor_aliases'],result['unique_logical_bytes']),
            (3,2,1,20480))
        for kind in ('version','count','passes','duplicate','size','inode','device','fd','extra'):
            bad=json.loads(json.dumps(value))
            if kind=='version':bad['version']=1
            elif kind=='count':bad['named_dma_buf_fds']=2
            elif kind=='passes':bad['consistent_passes']=1
            elif kind=='duplicate':bad['dma_objects'][1]['fd']=5
            elif kind=='size':bad['dma_objects'][1]['bytes']=4096
            elif kind=='inode':bad['dma_objects'][0]['inode']='0'
            elif kind=='device':bad['dma_objects'][0]['device']='07'
            elif kind=='fd':bad['dma_objects'][0]['fd']=True
            else:bad['dma_objects'][0]['path']='must-not-record'
            with self.subTest(kind=kind),self.assertRaises(AssertionError):validate_dma_snapshot(bad,'42','99')

    def test_actual_rotated_media_sampling_uses_native_complete_census_not_shell_links(self):
        source=Path(__file__).with_name('native_rotated_media_checks.py')
        tree=ast.parse(source.read_text())
        outer=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_rotated_media_checks')
        sample=next(n for n in outer.body if isinstance(n,ast.FunctionDef) and n.name=='sample')
        runtime='/userdisk/owned/a/assets/browser-runtime'
        fields=['S']+['0']*20;fields[19]='99'
        commands={'cat /proc/123/maps':'1000-2000 r-xp 00000000 00:00 0 '+runtime+'/lib/libpen_mpp.so.1',
            'cat /proc/123/stat':'123 (gpu) '+' '.join(fields),
            'cat /proc/asound/card*/pcm*p/sub*/status 2>/dev/null || true':'closed'}
        snapshot=dict(version=1,pid=123,birth='99',complete=True,atomic=False,
            fd_count=100,named_dma_buf_fds=8,mpp_fds=1,retries=0,duration_ns=1000000)
        reader=Mock(return_value=snapshot)
        def resource(shell,path,fd_reader):
            self.assertEqual(path,runtime)
            row=fd_reader('123','99',runtime+'/pen_browser')
            return {'gpu':dict(pid='123',birth='99',mpp_fds=row['mpp_fds'],descriptor_census='complete')}
        scope=dict(shell=commands.__getitem__,runtime=runtime,device_probe='/userdisk/pen-owned/proc-fds',
            snapshot_fds=reader,sample_media_resources=resource,stat_identity=stat_identity,
            checked_mappings=lambda raw:raw.splitlines())
        exec(compile(ast.Module(body=[sample],type_ignores=[]),str(source),'exec'),scope)
        result=scope['sample']()
        self.assertEqual(result['gpu_decode'][0]['nodes'],['/dev/mpp_service'])
        self.assertEqual(result['resources']['gpu']['descriptor_census'],'complete')
        reader.assert_called_once_with(commands.__getitem__,'/userdisk/pen-owned/proc-fds','123','99',runtime+'/pen_browser')
        reader.side_effect=subprocess.CalledProcessError(75,['redacted'])
        with self.assertRaises(subprocess.CalledProcessError):scope['sample']()

    def test_soak_actor_builds_probe_and_passes_it_to_the_actual_resource_call(self):
        source=Path(__file__).with_name('miniapp_rotation_trial.py')
        tree=ast.parse(source.read_text())
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        block=next(n for n in main.body if isinstance(n,ast.If) and isinstance(n.test,ast.Name) and n.test.id=='soak')
        project=source.resolve().parents[2]
        for enabled in (False,True):
            scope=dict(soak=enabled,shell=lambda c:'supported',PROJECT=project,Path=Path,hashlib=hashlib,__file__=str(source),
                args=SimpleNamespace(output=Path('/unused')),evidence={},fd_probe=None)
            with patch('native_fd_snapshot.build_probe',return_value=(Path('/unused/proc-fds'),{})) as build:
                exec(compile(ast.Module(body=[block],type_ignores=[]),str(source),'exec'),scope)
                if enabled:build.assert_called_once_with(project,Path('/unused'))
                else:build.assert_not_called()
        with patch('native_fd_snapshot.build_probe') as build,self.assertRaises(AssertionError):
            exec(compile(ast.Module(body=[block],type_ignores=[]),str(source),'exec'),dict(scope,shell=lambda c:''))
        build.assert_not_called()
        call=next(n for n in ast.walk(main) if isinstance(n,ast.Call)
            and isinstance(n.func,ast.Name) and n.func.id=='sample_stability_resources')
        probe=Mock(return_value={'complete':True})
        def sample(shell,runtime,reader):
            self.assertEqual(runtime,'/userdisk/owned')
            return reader('42','99',runtime+'/weston')
        scope=dict(sample_stability_resources=sample,shell=Mock(),RUNTIME='/userdisk/owned',
            snapshot_fds=probe,remote='/userdisk/pen-owned')
        self.assertEqual(eval(compile(ast.Expression(body=call),str(source),'eval'),scope),{'complete':True})
        probe.assert_called_once_with(scope['shell'],'/userdisk/pen-owned/proc-fds','42','99','/userdisk/owned/weston')

    def test_actual_media_node_checks_use_the_same_native_observer_in_resource_trials(self):
        source=Path(__file__).with_name('miniapp_session_trial.py')
        fn=next(node for node in ast.parse(source.read_text()).body
            if isinstance(node,ast.FunctionDef) and node.name=='media_native_sample')
        root='/userdisk/owned/a/assets/browser-runtime';fields=['S']+['0']*20;fields[19]='99'
        commands={'cat /proc/asound/card*/pcm*p/sub*/status 2>/dev/null || true':'closed',
            "awk '/^MemAvailable:/ {print $2}' /proc/meminfo":'500000',
            'pidof pen_browser || true':'123','readlink /proc/123/exe':root+'/pen_browser',
            "tr '\\000' ' ' < /proc/123/cmdline":'pen_browser --type=gpu-process',
            'cat /proc/123/stat':'123 (gpu) '+' '.join(fields),
            'cat /proc/123/maps':'1000-2000 r-xp 00000000 00:00 0 '+root+'/lib/libpen_mpp.so.1'}
        names={node.attr for node in ast.walk(fn) if isinstance(node,ast.Attribute)
            and isinstance(node.value,ast.Name) and node.value.id=='args'}
        flags={name:False for name in names};flags['gpu_actions']=True
        snapshot=dict(version=1,pid=123,birth='99',complete=True,atomic=False,
            fd_count=100,named_dma_buf_fds=10,mpp_fds=1,retries=0,duration_ns=1000000)
        reader=Mock(return_value=snapshot)
        def legacy(*args):self.fail('Do not mix shell link probes into the native resource trial')
        scope=dict(args=SimpleNamespace(**flags),PKG='/userdisk/owned',remote='/userdisk/pen-owned',
            fd_probe=Path('/owned/host-probe'),snapshot_fds=reader,shell=commands.__getitem__,
            stat_identity=stat_identity,device_fd_present=legacy,media_cpu_samples=0)
        exec(compile(ast.Module(body=[fn],type_ignores=[]),str(source),'exec'),scope)
        result=scope['media_native_sample']();self.assertEqual(result['gpu_decode'][0]['nodes'],['/dev/mpp_service'])
        reader.assert_called_once_with(commands.__getitem__,'/userdisk/pen-owned/proc-fds','123','99',root+'/pen_browser')
        self.assertEqual(result['gpu_decode'][0]['fd_snapshot'],snapshot)
        reader.side_effect=subprocess.CalledProcessError(75,['redacted'])
        with self.assertRaises(subprocess.CalledProcessError):scope['media_native_sample']()

    def test_actual_actor_preflight_builds_only_for_ten_cycles_or_explicit_capture_soak(self):
        source=Path(__file__).with_name('miniapp_session_trial.py')
        tree=ast.parse(source.read_text())
        project=next(node for node in tree.body if isinstance(node,ast.Assign) and
            any(isinstance(target,ast.Name) and target.id=='PROJECT' for target in node.targets))
        block=next(node for node in tree.body if isinstance(node,ast.If) and any(
            isinstance(call,ast.Call) and isinstance(call.func,ast.Name) and call.func.id=='build_probe'
            for call in ast.walk(node)))
        code=compile(ast.Module(body=[project,block],type_ignores=[]),str(source),'exec')
        for cycles,soak in ((1,0),(10,0),(1,60),(1,900)):
            scope=dict(Path=Path,__file__=str(source),args=SimpleNamespace(mse_cycles=cycles,capture_rtc_soak_seconds=soak,output=Path('/unused')),
                evidence={},fd_probe=None,shell=lambda cmd:'supported\n')
            with patch('native_fd_snapshot.build_probe',return_value=(Path('/unused/probe'),{'sha256':'fixture'})) as build:
                exec(code,scope)
                if cycles==10 or soak:
                    build.assert_called_once_with(source.resolve().parents[2],Path('/unused'))
                    self.assertEqual(scope['fd_probe'],Path('/unused/probe'))
                else:build.assert_not_called();self.assertIsNone(scope['fd_probe'])
        scope.update(args=SimpleNamespace(mse_cycles=10,capture_rtc_soak_seconds=0,output=Path('/unused')),shell=lambda cmd:'')
        with patch('native_fd_snapshot.build_probe') as build,self.assertRaises(AssertionError):exec(code,scope)
        build.assert_not_called()

    def test_parser_refuses_partial_wrong_owner_invalid_or_ambiguous_snapshots(self):
        good = dict(version=1,pid=42,birth='99',complete=True,atomic=False,
            fd_count=100,named_dma_buf_fds=8,mpp_fds=1,retries=0,duration_ns=1000000)
        def query(value):
            return snapshot_fds(lambda cmd:json.dumps(value),'/userdisk/pen-owned/proc-fds','42','99','/userdisk/owned/pen_browser')
        self.assertEqual(query(good),good)
        for update in (dict(complete=False),dict(atomic=True),dict(pid=43),dict(birth='100'),dict(version=True),
                dict(fd_count=0),dict(fd_count=True),dict(named_dma_buf_fds=101),dict(mpp_fds=-1),
                dict(retries=3),dict(duration_ns=250000000),dict(duration_ns=0)):
            with self.subTest(update=update), self.assertRaises(AssertionError):query(dict(good,**update))
        with self.assertRaises(AssertionError):
            snapshot_fds(lambda cmd:json.dumps(good)[:-1]+',"pid":42}',
                '/userdisk/pen-owned/proc-fds','42','99','/userdisk/owned/pen_browser')
        def unavailable(cmd):raise subprocess.CalledProcessError(75,['redacted'])
        with self.assertRaises(subprocess.CalledProcessError):
            snapshot_fds(unavailable,'/userdisk/pen-owned/proc-fds','42','99','/userdisk/owned/pen_browser')

    def test_real_cli_and_native_fault_paths_under_sanitizers(self):
        project=Path(__file__).resolve().parents[2]
        source=project/'tools/diagnostics/pen_proc_fd_snapshot.c'
        unit=Path(__file__).with_name('proc_fd_snapshot_test.c')
        with tempfile.TemporaryDirectory(prefix='proc-fd-tests-') as temporary:
            root=Path(temporary);probe=root/'probe';tests=root/'tests'
            common=['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fno-pie','-no-pie']
            subprocess.run([*common,str(source),'-o',str(probe)],check=True)
            subprocess.run([*common,'-fsanitize=address,undefined','-fno-omit-frame-pointer',str(unit),'-o',str(tests)],check=True)
            env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
            subprocess.run([str(tests)],check=True,env=env,timeout=15)
            pid=os.getpid();birth=stat_identity(Path(f'/proc/{pid}/stat').read_text())['birth']
            executable=str(Path(f'/proc/{pid}/exe').resolve(strict=True))
            value=json.loads(subprocess.check_output([str(probe),str(pid),birth,executable],text=True))
            self.assertTrue(value['complete']);self.assertFalse(value['atomic'])
            self.assertEqual(value['birth'],birth);self.assertGreater(value['fd_count'],0)
            for args in (['1',birth,executable],[str(pid),str(int(birth)+1),executable],
                         [str(pid),birth,'/wrong/executable'],['bad',birth,executable]):
                result=subprocess.run([str(probe),*args],text=True,capture_output=True)
                self.assertNotEqual(result.returncode,0)
                if result.returncode==2:
                    self.assertEqual(result.stdout,'');continue
                failure=json.loads(result.stdout)
            self.assertEqual(failure['kind'],'proc-fd-snapshot-error')
            self.assertIs(failure['complete'],False)
            self.assertEqual(failure['phase'],'identity_before')
            self.assertIs(failure['owner_checked'],False)
            self.assertNotIn('fd_count',failure)


if __name__ == '__main__':unittest.main()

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
import copy
import ast
import hashlib
import json
from pathlib import Path
import tempfile
import subprocess
import shlex
import unittest
from unittest.mock import patch
import zipfile

from native_shader_cache_checks import cache_histograms,snapshot,verify_archive,ready_marker,FAMILIES,validate_shader_restart
from analyze_pipeline_trace import diagnostic_mode

PROJECT=Path(__file__).resolve().parents[2]


class ShaderCacheChecksTests(unittest.TestCase):
    def test_actual_restart_orchestration_never_restarts_before_orderly_stop_or_accepts_stale_identity(self):
        tree=ast.parse((PROJECT/'chromium/tests/miniapp_rotation_trial.py').read_text())
        blocks=[node for node in ast.walk(tree) if isinstance(node,ast.If) and
            ast.unparse(node.test)=='args.performance_shader_restart' and any(
                isinstance(s,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='initial' for t in s.targets)
                for s in node.body)]
        self.assertEqual(len(blocks),1)
        code=compile(ast.Module(body=blocks[0].body,type_ignores=[]),'actual_shader_restart','exec')
        for fault in ('none','stop-timeout','shutdown-timeout','stale-ready','reused-identity'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as temporary:
                fixture=self.restart_fixture();initial=fixture['modes'][0];warm=fixture['shader_restart']['warm']
                home=fixture['shader_restart']['home_exit']
                if fault=='shutdown-timeout':home['shutdown']='timeout'
                if fault=='reused-identity':warm['gpu_evidence']['scope']=initial['gpu_evidence']['scope']
                log='browser database barrier and storage callbacks completed\nPen exit receipt: '+json.dumps(home)+'\n'
                commands=[];calls=[]
                def shell(command):
                    commands.append(command)
                    return log if command=='cat /owned/chromium.log' else ''
                def ready(mode,old):
                    self.assertEqual((mode,old),('native',initial['session']))
                    if fault=='stale-ready':raise AssertionError('stale readiness')
                    return .2
                def check(mode,seconds,phase):
                    calls.append((mode,seconds,phase));evidence['shader_restart']['warm']=warm
                from types import SimpleNamespace
                evidence={'modes':[initial]}
                clock=iter((0,1,20))
                namespace=dict(evidence=evidence,home='home',APP='8001237796221269',WORK='/owned',q=shlex.quote,
                    args=SimpleNamespace(output=Path(temporary)),shell=shell,
                    stopped=lambda:fault!='stop-timeout',wait_ready=ready,check=check,
                    time=SimpleNamespace(monotonic=lambda:next(clock),sleep=lambda _:None))
                if fault=='none':
                    exec(code,namespace)
                    self.assertTrue(evidence['shader_restart']['verified'])
                    self.assertEqual(calls,[('native',.2,'warm-restart')])
                    self.assertEqual(commands,['miniapp_cli start home index','cat /owned/chromium.log',
                        'miniapp_cli start 8001237796221269 browser','miniapp_cli start 8001237796221269 frame'])
                else:
                    with self.assertRaises(AssertionError):exec(code,namespace)
                    self.assertNotIn('verified',evidence['shader_restart'])
                    if fault in ('stop-timeout','shutdown-timeout'):
                        self.assertFalse(any(command.endswith('8001237796221269 frame') for command in commands))
                    if fault=='stale-ready':self.assertFalse(calls)

    def restart_fixture(self):
        def row(letter,pid):
            session=letter*32
            cache=dict(profile=1,session=session,root='/owned/chromium/profiles/p1/gpu-cache',
                directories={'':'1:2:700:0'},files=['GPUPersistentCache/data'],
                browser_endpoint='ws://127.0.0.1:19381/devtools/browser/'+letter*8+'-'+letter*4+'-'+letter*4+'-'+letter*4+'-'+letter*12,
                counters=dict(load_samples=4,disk_hits=1))
            return dict(mode='native',panel=[568,1210],toolbar_height=80,output_rotation=180,
                session=session,supervisor_pid=pid,page={'url':'http://127.0.0.1:49153/rotation-seat.html'},
                shader_cache_before=cache,shader_cache_after=copy.deepcopy(cache),
                gpu_evidence=dict(information=dict(featureStatus={'gpu_compositing':'enabled'},auxAttributes={'glRenderer':'Mali-G52'}),
                    scope={'processes':[dict(role='gpu',pid=pid+1,birth=str(pid+2))]}),
                performance_checks=[dict(round=0,workload=dict(kind='dense-touch',durationMs=10000),
                    chromium_pipeline_trace=dict(shader_timing_category=True,shader_category_registered=True,
                        shader_category_name='disabled-by-default-skia.shaders',data_loss=False))])
        initial,warm=row('a',10),row('b',20);warm['phase']='warm-restart'
        return dict(modes=[initial],shader_restart=dict(requested=True,verified=True,stopped_before_restart=True,warm=warm,
            home_exit=dict(session=initial['session'],reason='host_stop',code=143,shutdown='orderly')))

    def test_restart_identity_requires_new_processes_same_private_inode_and_real_disk_hits(self):
        receipt=self.restart_fixture();record=receipt['shader_restart']
        self.assertIs(diagnostic_mode(receipt),receipt['modes'][0])
        self.assertIs(diagnostic_mode(receipt,'warm-restart'),record['warm'])
        result=validate_shader_restart(receipt['modes'][0],record['warm'],record['home_exit'])
        self.assertFalse(result['program_key_identity_proven'])
        for fault in ('not-verified','not-stopped','missing-warm','phase','same-session','same-owner','same-gpu',
                'same-browser','different-inode','different-url','different-geometry','cache-lost','no-disk-hit',
                'empty-metrics','cpu','wrong-profile','stale-cache','wrong-category','lost-data','forced-stop','bool-code'):
            value=copy.deepcopy(receipt);initial=value['modes'][0];r=value['shader_restart'];w=r['warm']
            if fault=='not-verified':r['verified']=False
            elif fault=='not-stopped':r['stopped_before_restart']=False
            elif fault=='missing-warm':del r['warm']
            elif fault=='phase':w['phase']='initial'
            elif fault=='same-session':w['session']=initial['session']
            elif fault=='same-owner':w['supervisor_pid']=initial['supervisor_pid']
            elif fault=='same-gpu':w['gpu_evidence']['scope']=initial['gpu_evidence']['scope']
            elif fault=='same-browser':
                for k in ('shader_cache_before','shader_cache_after'):w[k]['browser_endpoint']=initial[k]['browser_endpoint']
            elif fault=='different-inode':w['shader_cache_before']['directories']['']='1:3:700:0'
            elif fault=='different-url':w['page']['url']='about:blank'
            elif fault=='different-geometry':w['panel']=[1210,568]
            elif fault=='cache-lost':w['shader_cache_after']['files']=[]
            elif fault=='no-disk-hit':w['shader_cache_before']['counters']['disk_hits']=0
            elif fault=='empty-metrics':w['shader_cache_before']['counters']['load_samples']=0
            elif fault=='cpu':w['gpu_evidence']['information']['featureStatus']['gpu_compositing']='disabled_software'
            elif fault=='wrong-profile':w['shader_cache_before']['profile']=2
            elif fault=='stale-cache':w['shader_cache_after']['session']=initial['session']
            elif fault=='wrong-category':w['performance_checks'][0]['chromium_pipeline_trace']['shader_category_name']='skia.shaders'
            elif fault=='lost-data':w['performance_checks'][0]['chromium_pipeline_trace']['data_loss']=True
            elif fault=='forced-stop':r['home_exit']['shutdown']='timeout'
            else:r['home_exit']['code']=True
            with self.subTest(fault=fault),self.assertRaises((AssertionError,KeyError)):
                diagnostic_mode(value,'warm-restart')
        with self.assertRaisesRegex(AssertionError,'Unknown diagnostic phase'):diagnostic_mode(receipt,'guess')

    def histogram(self,buckets,name='GPU.PersistentCache.Ganesh.LoadResult'):
        return dict(name=name,count=sum(v[2] for v in buckets),
            buckets=[dict(low=low,high=high,count=count) for low,high,count in buckets])

    def test_source_enums_distinguish_disk_reuse_from_memory_hits_and_availability(self):
        values=[self.histogram([(1,2,3),(10,11,4),(11,12,5)]),
            self.histogram([(0,1,2),(1,2,7)],'GPU.PersistentCache.Ganesh.Load.CacheAvailable')]
        result=cache_histograms(values)
        self.assertEqual([result[k] for k in ('disk_hits','memory_hits','no_disk','available','unavailable')],[5,4,3,7,2])
        self.assertEqual(cache_histograms([])['disk_hits'],0)
        for change in ('duplicate','unknown','overlap','count','negative','boolean'):
            invalid=copy.deepcopy(values)
            if change=='duplicate':invalid.append(invalid[0])
            elif change=='unknown':invalid[0]['buckets'][0].update(low=4,high=5)
            elif change=='overlap':invalid[0]['buckets'].append(dict(low=10,high=11,count=1))
            elif change=='count':invalid[0]['count']+=1
            elif change=='negative':invalid[0]['buckets'][0]['count']=-1
            else:invalid[0]['buckets'][0]['low']=True
            with self.subTest(change=change),self.assertRaises(AssertionError):cache_histograms(invalid)

    def test_archive_requires_current_cache_code_and_completed_engine_binding(self):
        files={f'pen_browser/{name}':hashlib.sha256((PROJECT/'chromium/embedder'/name).read_bytes()).hexdigest()
            for name in ('pen_shader_cache.h','pen_browser_client.h','pen_browser_client.cc',
                'pen_browser_main_parts.h','pen_browser_main_parts.cc')}
        manifest=dict(engine='pen_browser',embedder_inputs=files,unstripped_content_sha256='engine',
            engine_build=dict(kind='completed_engine_build_v1',outputs={'pen_browser':'engine'},
                inputs={'embedder_inputs':hashlib.sha256((json.dumps(files,indent=2,sort_keys=True)+'\n').encode()).hexdigest()}))
        with tempfile.TemporaryDirectory() as temporary:
            archive=Path(temporary)/'test.amr'
            for mutation in ('none','old','missing','engine','unproven','output','binding','receipt'):
                value=copy.deepcopy(manifest)
                if mutation=='old':value['embedder_inputs']['pen_browser/pen_shader_cache.h']='old'
                elif mutation=='missing':del value['embedder_inputs']['pen_browser/pen_shader_cache.h']
                elif mutation=='engine':value['engine']='content_shell'
                elif mutation=='unproven':value['engine_build']['kind']='unproven'
                elif mutation=='output':value['unstripped_content_sha256']='old'
                elif mutation=='binding':value['engine_build']['inputs']['embedder_inputs']='old'
                raw=json.dumps(value).encode()
                with zipfile.ZipFile(archive,'w') as package:package.writestr('assets/browser-runtime/runtime-manifest.json',raw)
                receipt=dict(runtime_manifest_sha256=hashlib.sha256(raw).hexdigest())
                if mutation=='receipt':receipt['runtime_manifest_sha256']='wrong'
                if mutation=='none':verify_archive(archive,receipt,PROJECT)
                else:
                    with self.subTest(mutation=mutation),self.assertRaises((AssertionError,KeyError)):
                        verify_archive(archive,receipt,PROJECT)

    def test_snapshot_is_read_only_and_guest_cannot_use_persistent_programs(self):
        root='/owned/chromium/profiles/p1/gpu-cache';commands=[]
        def shell(command):
            commands.append(command)
            if command in ('cat /owned/browser-session','cat /owned/browser-ready'):return 'a'*32
            if command=='cat /owned/input-enabled':return '1'
            if command=='cat /owned/gpu-profile':return 'gpu'
            if command=='cat /owned/chromium.log':return 'Pen shader cache ready profile=1 guest=0 persistent=1'
            if 'echo present' in command:return 'absent'
            if command=='stat -c %u /owned/chromium':return '0'
            if command.startswith('test -d '):return ''
            if command.startswith('stat -c '):return '1:2:700:0'
            if '-type l' in command:return ''
            if '-type f' in command:return root+'/GPUPersistentCache/data'
            raise AssertionError(command)
        class Browser:
            def call(self,method,params):
                self_method='Browser.getHistograms'
                assert method==self_method and params==dict(query='GPU.PersistentCache.',delta=False)
                return dict(histograms=[ShaderCacheChecksTests().histogram([(11,12,1)])])
            def close(self):pass
        with patch('native_shader_cache_checks.get_json',return_value={'webSocketDebuggerUrl':'ws://owned'}), \
                patch('native_shader_cache_checks.Client',return_value=Browser()):
            value=snapshot(shell,'/owned','a'*32,1)
            self.assertEqual(value['counters']['disk_hits'],1)
            self.assertEqual(value['files'],['GPUPersistentCache/data'])
            self.assertEqual(set(value['directories']),{'',*FAMILIES})
            def guest(command):
                if command=='cat /owned/chromium.log':return 'Pen shader cache ready profile=0 guest=1 persistent=0'
                return shell(command)
            with self.assertRaisesRegex(AssertionError,'Guest reused'):snapshot(guest,'/owned','a'*32,0)
            browser=Browser();browser.call=lambda *_:dict(histograms=[])
            with patch('native_shader_cache_checks.Client',return_value=browser), \
                    self.assertRaisesRegex(AssertionError,'samples unavailable'):
                snapshot(guest,'/owned','a'*32,0)
        self.assertTrue(all(c.startswith(('cat ','stat ','test ','find ')) for c in commands))

    def test_real_ready_file_absence_retries_but_bad_types_and_io_errors_do_not(self):
        def shell(command):return subprocess.check_output(['sh','-c',command],text=True).strip()
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)/'owned space';root.mkdir(mode=0o700)
            path=root/'browser-ready'
            self.assertEqual(ready_marker(shell,str(path)),'')
            path.write_text('a'*32)
            self.assertEqual(ready_marker(shell,str(path)),'a'*32)
            path.unlink();path.symlink_to(root/'absent')
            with self.assertRaises(subprocess.CalledProcessError):ready_marker(shell,str(path))
            path.unlink();path.mkdir()
            with self.assertRaises(subprocess.CalledProcessError):ready_marker(shell,str(path))
            with self.assertRaises(subprocess.CalledProcessError):ready_marker(shell,str(root/'missing-parent/file'))
            with self.assertRaises(subprocess.CalledProcessError):
                ready_marker(lambda _:subprocess.check_output(['sh','-c','exit 5'],text=True),str(path))


if __name__=='__main__':unittest.main()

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
"""Real collector preflight/cleanup and post-exit data/accounting contracts."""
import copy
import ast
import inspect
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from launch_archive_fixture import update_launch_fixture, snapshot_project
import package_launch
from unittest.mock import patch
from types import SimpleNamespace

import ordinary_lifecycle_trial as trial


class StartReplyTests(unittest.TestCase):
    def test_native_observation_needs_session_evidence_before_artifact_or_device_io(self):
        argv=['trial','--serial','unused','--device-profile','x7-landscape','--archive','unread.amr',
              '--output','uncreated','--native-proc-observation']
        with patch.object(sys,'argv',argv),patch.object(trial,'verify_ordinary_archive') as artifact,\
                patch.object(trial.subprocess,'check_output') as device:
            with self.assertRaisesRegex(AssertionError,'requires renderer/session evidence'):trial.main()
            artifact.assert_not_called();device.assert_not_called()

    def test_measured_backlights_do_not_reuse_the_other_sku_path(self):
        from ordinary_y07_ui_trial import display_state
        for profile,name in (('y07','dcs-backlight'),('x7-landscape','backlight'),('y02','backlight')):
            calls=[]
            def shell(command):
                calls.append(command)
                return '0' if command.endswith('/bl_power') else '95'
            self.assertEqual(display_state(shell,True,profile),dict(power=0,actual_brightness=95))
            self.assertEqual(calls,['cat /sys/class/backlight/'+name+'/'+leaf for leaf in ('bl_power','actual_brightness')])
        with self.assertRaisesRegex(AssertionError,'Unknown measured'):
            display_state(lambda _:self.fail('Unknown profile must not read a guessed node'),True,'phone')

    def test_y02_requires_its_recorded_serial_before_artifact_or_device_access(self):
        for serial in ('MEB0400008900794','7G12000010905426','phone'):
            argv=['trial','--serial',serial,'--device-profile','y02','--archive','unread.amr',
                  '--output','uncreated']
            with self.subTest(serial=serial),patch.object(sys,'argv',argv),\
                    patch.object(trial,'verify_ordinary_archive') as artifact,\
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(AssertionError,'recorded Y02 serial'):trial.main()
                artifact.assert_not_called();device.assert_not_called()

    def test_y02_preflight_binds_measured_screen_and_configured_touch(self):
        screen=dict(width=936,height=280,direction=270,tp_direction=270,tp_xoffset=0,tp_yoffset=0)
        config=dict(screen=screen,device=dict(tp='/dev/input/by-path/sitronix_ts_spi'))
        tree=ast.parse(inspect.getsource(trial.main))
        geometry=next(i for i,node in enumerate(tree.body[0].body) if isinstance(node,ast.Expr) and
            isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and
            node.value.func.id=='rotation_profile')
        body=tree.body[0].body[geometry:geometry+2]
        self.assertEqual(ast.unparse(body[1].test),"args.device_profile == 'y02'")
        code=compile(ast.Module(body=body,type_ignores=[]),'<actual Y02 preflight>','exec')
        for fault in (None,'width','height','direction','tp_direction','tp_xoffset','tp_yoffset','touch','missing-touch'):
            value=copy.deepcopy(config)
            if fault in screen:value['screen'][fault]+=1
            elif fault=='touch':value['device']['tp']='/dev/input/by-path/hyn_ts'
            elif fault=='missing-touch':value.pop('device')
            context=dict(vars(trial),args=SimpleNamespace(device_profile='y02'),cfg=value)
            with self.subTest(fault=fault):
                if fault:
                    with self.assertRaises(AssertionError):exec(code,context)
                else:exec(code,context)

    def test_wake_refuses_other_sku_or_serial_before_artifact_and_device_io(self):
        for serial,profile in (('MEB0400008900794','x7-landscape'),('phone','y07'),('MEA2300009007113','y02')):
            argv=['trial','--serial',serial,'--device-profile',profile,'--archive','/unread.amr',
                  '--output','/uncreated','--wake-display']
            with patch.object(sys,'argv',argv),patch.object(trial,'verify_ordinary_archive') as artifact,\
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(AssertionError,'Wake is an explicit measured-Y07'):trial.main()
                artifact.assert_not_called();device.assert_not_called()

    def test_stock_prefix_and_bare_json_are_both_structured(self):
        for raw in ('{"ret":0}','start:\n{"ret": 0}',' start:\n{\n"ret":0\n}\n'):
            self.assertEqual(trial.parse_start_reply(raw),{'ret':0})
        self.assertEqual(trial.parse_start_reply('start:\n{"ret":-1}')['ret'],-1)

    def test_do_not_guess_success_from_transport_or_substrings(self):
        for raw in ('','start:\n','other:\n{"ret":0}','{"ret":true}','{"ret":"0"}',
                    'start:\n{"ret":0,"ret":1}','{"ret":0}\ntrailer','[0]','{}'):
            with self.subTest(raw=raw),self.assertRaises((AssertionError,ValueError)):
                trial.parse_start_reply(raw)
from test_ordinary_package_trial import write_preflight_archive
from remote_shell_fixture import legacy_transport


def seed():
    return {'tabs':[{'logical_id':i,'position':i-1,'url':'about:blank#lifecycle-'+str(i),'active':int(i==4)} for i in range(1,9)],
        'navigation':[{'logical_id':i,'kind':kind,'position':position,
            'url':'about:blank#'+('back' if kind==0 else 'forward')+'-'+str(i)+'-'+str(position)}
            for i in range(1,9) for kind in (0,1) for position in (0,1)],
        'profiles':[{'id':1,'name':'DEFAULT','is_default':1},{'id':2,'name':'Lifecycle spare','is_default':0}],
        'settings':[{'profile_id':1,'key':key,'value':value} for key,value in
            (('home_url','about:blank'),('language','zh-CN'),('restore_tabs','1'))],
        'bookmarks':[{'profile_id':1,'url':'https://lifecycle.invalid/bookmark','title':'Lifecycle bookmark'}],
        'visits':[{'profile_id':1,'url':'https://lifecycle.invalid/history','title':'Lifecycle history'}]}


class LifecycleTests(unittest.TestCase):
    def test_native_observer_build_block_binds_both_helpers_and_their_hashes(self):
        tree=ast.parse(inspect.getsource(trial.main))
        block=next(node for node in ast.walk(tree) if isinstance(node,ast.If) and
            ast.unparse(node.test)=='args.native_proc_observation')
        code=compile(ast.Module(body=[block],type_ignores=[]),'<actual observer build>','exec')
        for enabled in (False,True):
            output=Path('/unused');remote='/userdisk/pen-owned'
            context=dict(vars(trial),args=SimpleNamespace(native_proc_observation=enabled,output=output),
                remote=remote,evidence={},scope_arguments=[],resource_probe=None,native_probes={})
            maps=dict(binary_sha256='a'*64);resources=dict(binary_sha256='b'*64)
            with patch('native_map_snapshot.build_probe',return_value=(output/'proc-maps',maps)) as map_build,\
                    patch('native_resource_snapshot.build_probe',return_value=(output/'proc-resources',resources)) as resource_build:
                exec(code,context)
            self.assertEqual((map_build.call_count,resource_build.call_count),(int(enabled),int(enabled)))
            self.assertEqual(context['resource_probe'],remote+'/proc-resources' if enabled else None)
            self.assertEqual(context['scope_arguments'],['--map-probe',remote+'/proc-maps',
                '--map-probe-sha256','a'*64] if enabled else [])
            self.assertEqual(set(context['native_probes']),{'proc-maps','proc-resources'} if enabled else set())
            if enabled:
                self.assertEqual(context['evidence']['native_process_observers'],{'proc-maps':maps,'proc-resources':resources})

    def test_real_scope_call_retains_per_round_evidence_on_success_and_failure(self):
        tree=ast.parse(inspect.getsource(trial.main))
        loop=next(node for node in ast.walk(tree) if isinstance(node,ast.For) and
            isinstance(node.target,ast.Name) and node.target.id=='index')
        start=next(i for i,node in enumerate(loop.body) if isinstance(node,ast.Assign) and
            any(isinstance(target,ast.Name) and target.id=='scope_observation' for target in node.targets))
        code=compile(ast.Module(body=loop.body[start:start+3],type_ignores=[]),'<actual scope collection>','exec')
        with tempfile.TemporaryDirectory() as directory:
            for gpu,native,failed in product((False,True),repeat=3):
                evidence={};args=SimpleNamespace(output=Path(directory),serial='owned',gpu=gpu)
                arguments=['--map-probe','/userdisk/pen-owned/proc-maps','--map-probe-sha256','a'*64] if native else []
                context=dict(vars(trial),args=args,index=2,evidence=evidence,scope_arguments=arguments)
                error=subprocess.CalledProcessError(1,['collector'])
                with patch.object(trial.subprocess,'check_output',side_effect=error if failed else None,
                        return_value='{"processes":[]}') as collect:
                    if failed:
                        with self.assertRaises(subprocess.CalledProcessError):exec(code,context)
                    else:
                        exec(code,context);self.assertEqual(context['scope'],{'processes':[]})
                command=collect.call_args.args[0]
                self.assertEqual(command[command.index('--scope')+1],'scoped' if gpu else 'cpu')
                self.assertEqual(command[command.index('--observation-file')+1],str(Path(directory)/'scope-observation-2.json'))
                self.assertEqual(command[command.index('--map-probe'):] if native else [],arguments)
                self.assertEqual(evidence['scope_observations'],['scope-observation-2.json'])

    def test_retained_modules_require_explicit_orange_gpu_mode_before_device_access(self):
        cases=(('7G12000010905426','y07',[]),('7G12000010905426','y07',['--gpu-unavailable']),
            ('7G12000010905426','y07',['--gpu']),('MEB0400008900794','x7-landscape',[]),
            ('MEB0400008900794','x7-landscape',['--gpu-unavailable']),('MEB0400008900794','y07',['--gpu']))
        for serial,profile,mode in cases:
            argv=['trial','--serial',serial,'--archive','absent.amr','--output','unused',
                '--device-profile',profile,'--retained-gpu-ownership','owner.json',*mode]
            with self.subTest(serial=serial,profile=profile,mode=mode),patch.object(sys,'argv',argv),\
                    patch.object(trial,'verify_ordinary_archive') as verify,\
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(AssertionError,'measured Orange GPU'):trial.main()
                verify.assert_not_called();device.assert_not_called()

    def test_retained_mode_refuses_autoload_package_before_device_access(self):
        for extra in (['--gpu','--retained-gpu-ownership','owner.json'],['--gpu'],['--gpu-unavailable']):
            with self.subTest(extra=extra),tempfile.TemporaryDirectory() as directory, \
                    patch.object(package_launch, 'PROJECT', snapshot_project(Path(directory)/'project')):
                root=Path(directory);archive=write_preflight_archive(root,gpu=True)
                update_launch_fixture(archive,runtime_changes={'gpu_kernel_policy':'legacy-diagnostic-autoload'})
                argv=['trial','--serial','MEB0400008900794','--archive',str(archive),'--output',str(root/'unused'),
                    '--device-profile','x7-landscape',*extra]
                with patch.object(sys,'argv',argv),patch.object(trial.subprocess,'check_output') as device:
                    with self.assertRaisesRegex(AssertionError,'must not own module'):trial.main()
                    device.assert_not_called()

    def test_retained_mode_refuses_a_packaged_module_before_device_access(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(package_launch, 'PROJECT', snapshot_project(Path(directory)/'project')):
            root=Path(directory);archive=write_preflight_archive(root,gpu=True)
            with zipfile.ZipFile(archive,'a') as package:
                package.writestr('assets/browser-runtime/gpu/modules/foreign.ko',b'never installed')
            update_launch_fixture(archive)
            argv=['trial','--serial','MEB0400008900794','--archive',str(archive),'--output',str(root/'out'),
                '--device-profile','x7-landscape','--gpu','--retained-gpu-ownership','owner.json']
            with patch.object(sys,'argv',argv),\
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(AssertionError,'must not package a KO'):trial.main()
                device.assert_not_called()

    def test_actual_headroom_guard_records_low_value_and_refuses_unknown_data(self):
        observation={}
        self.assertEqual(trial.record_headroom('MemAvailable: 200000 kB\n',observation,192*1024),200000)
        with self.assertRaisesRegex(AssertionError,'Protective stop: MemAvailable=81919KiB'):
            trial.record_headroom('MemAvailable: 81919 kB\n',observation,80*1024)
        self.assertEqual(observation,dict(samples=2,min_available_kib=81919))
        for raw in ('','MemAvailable: -1 kB','MemAvailable: 1 MB','MemAvailable: 8.5 kB',
                    'MemAvailable: 200000 kB\nMemAvailable: 400000 kB\n'):
            with self.subTest(raw=raw),self.assertRaises(AssertionError):trial.record_headroom(raw,{},80*1024)

    def test_preflight_refuses_a_live_copy_worker_before_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root);calls=[]
            @legacy_transport
            def adb(command,**unused):
                text=command[4];calls.append(text)
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                if text.startswith('pidof '):
                    self.assertIn('pen-vis-copy',text)
                    return '88'
                self.fail('Unexpected device operation: '+text)
            argv=['trial','--serial','fixture','--archive',str(archive),'--output',str(root/'output'),
                  '--device-profile','y07']
            with patch.object(sys,'argv',argv),patch.object(trial.subprocess,'check_output',side_effect=adb),\
                    patch.object(trial.subprocess,'run') as mutation:
                with self.assertRaises(AssertionError):trial.main()
                mutation.assert_not_called()
            self.assertEqual(len(calls),3)
            self.assertFalse((root/'output').exists())

    def test_gpu_and_missing_node_fallback_modes_are_mutually_exclusive(self):
        argv=['trial','--serial','unused','--archive','absent.amr','--output','unused',
              '--device-profile','x7-landscape','--gpu','--gpu-unavailable']
        with patch.object(sys,'argv',argv),patch.object(trial,'verify_ordinary_archive') as verify,\
                patch.object(trial.subprocess,'check_output') as device:
            with self.assertRaises(SystemExit) as failure:trial.main()
            self.assertEqual(failure.exception.code,2)
            verify.assert_not_called();device.assert_not_called()

    def test_missing_node_fallback_refuses_present_device_before_any_mutation(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(package_launch, 'PROJECT', snapshot_project(Path(directory)/'project')):
            root=Path(directory);archive=write_preflight_archive(root,gpu=True);calls=[]
            @legacy_transport
            def adb(command,**unused):
                self.assertEqual(command[:4],['adb','-s','fixture','shell'])
                text=command[4];calls.append(text)
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                if text=='test -e /dev/mali0 -o -L /dev/mali0 && echo present || echo absent':return 'present'
                self.fail('Unexpected device operation: '+text)
            argv=['trial','--serial','fixture','--archive',str(archive),'--output',str(root/'output'),
                  '--device-profile','x7-landscape','--gpu-unavailable']
            with patch.object(sys,'argv',argv),patch.object(trial.subprocess,'check_output',side_effect=adb),\
                    patch.object(trial.subprocess,'run') as mutation:
                with self.assertRaisesRegex(AssertionError,'requires no Mali node'):trial.main()
                mutation.assert_not_called()
            self.assertEqual(len(calls),3)
            self.assertFalse((root/'output').exists())

    def test_actual_audit_rejects_lost_tabs_stacks_profile_and_metadata(self):
        trial.validate_seed(seed())
        for key in seed():
            broken=seed();broken[key].pop()
            with self.subTest(key=key),self.assertRaises(AssertionError):trial.validate_seed(broken)
        broken=seed();broken['tabs'][3]['active']=0
        with self.assertRaises(AssertionError):trial.validate_seed(broken)

    def test_real_summary_requires_unique_orderly_exits_and_bounded_post_warmup_growth(self):
        rounds=[{'index':i,'session':str(i).zfill(32),'status':{'session':str(i).zfill(32),
            'reason':'host_stop','shutdown':'orderly'}} for i in range(10)]
        row={'bridge_objects':{'owned':{}},'named_bridge_pss_kb':800,'host_memory_kb':{'Pss':200000,'SwapPss':0},'fd_count':100}
        snapshots=[copy.deepcopy(row) for _ in range(13)]
        self.assertEqual(trial.summarize(rounds,snapshots)['host_fd_growth'],0)
        for fault in ('few-rounds','same-session','not-orderly','bridge-growth','fds','swap'):
            r,s=copy.deepcopy(rounds),copy.deepcopy(snapshots)
            if fault=='few-rounds':r.pop()
            if fault=='same-session':r[-1]['session']=r[0]['session']
            if fault=='not-orderly':r[-1]['status']['shutdown']='not_requested'
            if fault=='bridge-growth':s[-1]['bridge_objects']['late']={}
            if fault=='fds':s[-1]['fd_count']+=9
            if fault=='swap':s[-1]['host_memory_kb']['SwapPss']=32769
            with self.subTest(fault=fault),self.assertRaises(AssertionError):trial.summarize(r,s)

    def test_install_timeout_owns_cleanup_but_never_certifies_a_late_install(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root);calls=[]
            cfg={'screen':dict(width=568,height=1210,direction=180,tp_direction=180,tp_xoffset=0,tp_yoffset=0)}
            @legacy_transport
            def adb(command,**kwargs):
                calls.append(command)
                if command[3]=='push':return ''
                self.assertEqual(command[3],'shell');text=command[4]
                if text.startswith('miniapp_cli install '):
                    self.assertEqual(kwargs['timeout'],180)
                    raise subprocess.TimeoutExpired(command,180)
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                if text=='pidof miniapp':return '42'
                if text.startswith('pidof ') or text.startswith('grep -E '):return ''
                if text.endswith('echo free'):return 'free'
                if text.endswith('echo absent'):return 'absent'
                if text=='cat /etc/miniapp/resources/cfg.json':return json.dumps(cfg)
                if text=='cat /etc/miniapp/resources/local_packages.json':return json.dumps({'PackageList':[{'Category':'HOME','SystemApp':True,'id':'8080222437664451'}]})
                if text=='cat /proc/net/tcp':return ' sl local_address rem_address st\n'
                if 'else echo ABSENT' in text:return 'ABSENT'
                if text=='cat /proc/42/stat':
                    fields=['S']+['0']*19;fields[19]='99';return '42 (miniapp) '+' '.join(fields)
                if text=='cat /sys/class/backlight/dcs-backlight/bl_power':return '0'
                if text=='cat /sys/class/backlight/dcs-backlight/actual_brightness':return '80'
                if text.startswith('cat ') and '/browser.pid' in text:return ''
                if text.startswith(('mkdir -m 700 /userdisk/pen-ordinary-lifecycle-','rm -rf /userdisk/pen-ordinary-lifecycle-')):return ''
                if text in ('miniapp_cli start 8080222437664451 index','miniapp_cli uninstall 8001237796221269'):return '{"ret": 0}'
                if text=='cat /proc/sys/kernel/tainted':return '0'
                self.fail('Unexpected device operation: '+text)
            def run(command,**kwargs):
                if command[0]=='clang++-18':Path(command[-1]).write_bytes(b'host fixture, never installed')
                return subprocess.CompletedProcess(command,0)
            argv=['ordinary_lifecycle_trial.py','--serial','fixture','--archive',str(archive),
                '--output',str(root/'output'),'--device-profile','y07']
            with patch.object(sys,'argv',argv),patch.object(trial.subprocess,'check_output',side_effect=adb),\
                    patch.object(trial.subprocess,'run',side_effect=run),patch.object(trial,'sample_host',return_value={}):
                with self.assertRaisesRegex(AssertionError,'Cleanup incomplete'):trial.main()
            result=json.loads((root/'output/receipt.json').read_text())
            self.assertEqual(result['outcome'],'failed');self.assertIn('timed out',result['error'])
            self.assertFalse(result['restored']);self.assertTrue(result['test_app_absent'])
            self.assertEqual(sum(c[-1]=='miniapp_cli uninstall 8001237796221269' for c in calls),1)
            self.assertFalse(any(c[3] in ('forward','reverse') or 'capture' in c[-1] for c in calls))


if __name__=='__main__':unittest.main()

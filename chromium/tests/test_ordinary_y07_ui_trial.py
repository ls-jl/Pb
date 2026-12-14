# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import ordinary_y07_ui_trial as trial
from capture_trial_profile import capture_trial_profile
from remote_shell_fixture import legacy_transport
from test_ordinary_package_trial import write_preflight_archive
from launch_archive_fixture import update_launch_fixture, snapshot_project
import package_launch


class Y07PreflightTests(unittest.TestCase):
    def test_control_center_requires_explicit_gpu_cross_origin_scope_before_access(self):
        for extra in ([],['--capture-frame-actions'],['--gpu-actions'],
                      ['--gpu-actions','--capture-frame-actions','--visibility-copy-probe','unused'],
                      ['--gpu-actions','--capture-frame-actions','--compositor-loss-actions'],
                      ['--gpu-actions','--capture-frame-actions','--serial','phone']):
            argv=['trial','--serial','7G12000010905426','--archive','absent.amr','--output','unused',
                '--capture-control-center-actions','--fixture-directory','unused',*extra]
            with self.subTest(extra=extra),patch.object(sys,'argv',argv),\
                    patch.object(trial,'verify_ordinary_archive') as archive,\
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(AssertionError,'Control-center capture requires'):trial.main()
                archive.assert_not_called();device.assert_not_called()

    def test_long_ime_reference_is_checked_before_device_access(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(package_launch, 'PROJECT', snapshot_project(Path(directory)/'project')):
            root=Path(directory);archive=write_preflight_archive(root,gpu=True)
            argv=['trial','--serial','7G12000010905426','--archive',str(archive),'--output',str(root/'output'),
                '--gpu-actions','--ime-long-text-actions','--fixture-directory',str(root),
                '--keyboard-reference',str(root)]
            with patch.object(sys,'argv',argv), \
                    patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}), \
                    patch('native_y07_chinese_keyboard.validate_reference',side_effect=AssertionError('bad reference')) as reference, \
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(AssertionError,'bad reference'):trial.main()
                reference.assert_called_once_with(root.resolve());device.assert_not_called()
            self.assertFalse((root/'output').exists())

    def test_long_ime_is_explicit_isolated_and_requires_a_measured_keyboard(self):
        for extra in ([],['--gpu-actions','--capture-frame-actions'],
                      ['--gpu-actions','--compositor-loss-actions'],
                      ['--gpu-actions','--browser-mode','rotate90'],
                      ['--gpu-actions','--serial','phone']):
            argv=['trial','--serial','7G12000010905426','--archive','absent.amr','--output','unused',
                '--ime-long-text-actions','--fixture-directory','unused','--keyboard-reference','unused',*extra]
            with self.subTest(extra=extra),patch.object(sys,'argv',argv), \
                    patch.object(trial,'verify_ordinary_archive') as archive, \
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(AssertionError,'Long-field IME requires'):
                    trial.main()
                archive.assert_not_called();device.assert_not_called()

    def test_compositor_loss_is_an_explicit_isolated_gpu_trial(self):
        for extra in ([],['--gpu-actions','--capture-frame-actions'],['--gpu-actions','--visibility-copy-probe','unused']):
            argv=['trial','--serial','7G12000010905426','--archive','absent.amr','--output','unused',
                '--compositor-loss-actions',*extra]
            with self.subTest(extra=extra),patch.object(sys,'argv',argv), \
                    patch.object(trial,'verify_ordinary_archive') as archive, \
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(AssertionError,'Compositor loss requires'):
                    trial.main()
                archive.assert_not_called();device.assert_not_called()

    def test_display_precondition_is_read_only_and_rejects_sleep_or_unknown(self):
        calls=[]
        def shell(command):
            calls.append(command)
            return '0' if command.endswith('bl_power') else '255'
        self.assertEqual(trial.display_state(shell),dict(power=0,actual_brightness=255))
        self.assertEqual(calls,['cat /sys/class/backlight/dcs-backlight/bl_power',
                                'cat /sys/class/backlight/dcs-backlight/actual_brightness'])
        for power,brightness in (('4','0'),('0','0'),('1','255'),('','255'),('0','nan'),('0','-1')):
            with self.subTest(power=power,brightness=brightness),self.assertRaises(AssertionError):
                trial.display_state(lambda command:power if command.endswith('bl_power') else brightness)

    def test_explicit_wake_requires_the_real_helper_response_and_normal_display_state(self):
        for value in (dict(already_awake=True,key_events=0),
                      dict(already_awake=False,key_events=2,released=True,awake=True)):
            calls=[]
            def shell(command):
                calls.append(command)
                return json.dumps(value) if command.startswith('/owned/wake ') else '0' if command.endswith('bl_power') else '255'
            self.assertEqual(trial.wake_for_launcher(shell,'/owned'),value)
            self.assertEqual(calls.count('/owned/wake /dev/input/by-path/rk805-pwrkey /sys/class/backlight/dcs-backlight/bl_power'),1)
            self.assertTrue(all(c.startswith(('/owned/wake ','cat ')) for c in calls))
        for value in (dict(already_awake=True,key_events=2),dict(already_awake=False,key_events=2),
                      dict(already_awake=1,key_events=0),dict(already_awake=True,key_events=False)):
            with self.subTest(value=value),self.assertRaises(AssertionError):
                trial.wake_for_launcher(lambda command:json.dumps(value),'/owned')
        with self.assertRaises(AssertionError):
            trial.wake_for_launcher(lambda c:json.dumps(dict(already_awake=False,key_events=2,released=True,awake=True))
                if c.startswith('/owned/wake ') else '4' if c.endswith('bl_power') else '0','/owned')

    def test_actual_tap_uses_touch_crop_not_the_drm_envelope(self):
        tree=ast.parse(Path(trial.__file__).read_text())
        main=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='main')
        scope=dict(capture_trial_profile=capture_trial_profile,rotation_profile=trial.rotation_profile,
            s=dict(width=568,height=1210,direction=180,tp_direction=180,tp_xoffset=0,tp_yoffset=0))
        for variable in ('profile','modes','crop'):
            assignment=next(node for node in main.body if isinstance(node,ast.Assign) and any(
                (isinstance(target,ast.Name) and target.id==variable) or
                (isinstance(target,ast.Tuple) and any(isinstance(n,ast.Name) and n.id==variable for n in target.elts))
                for target in node.targets))
            exec(compile(ast.Module(body=[assignment],type_ignores=[]),str(trial.__file__),'exec'),scope)
        self.assertEqual(scope['crop'],(0,568,0,1210))
        function=next(node for node in main.body if isinstance(node,ast.FunctionDef) and node.name=='physical_tap')
        commands=[]
        def shell(command):
            commands.append(command)
            return '{"active_contacts":0}\nINPUT_STATUS:0' if ' info;' in command else 'INPUT_STATUS:0'
        scope.update(raw_point=trial.raw_point,q=lambda value:value,remote='/owned',touch='/dev/input/by-path/hyn_ts',
            verify_host=lambda:None,shell=shell,time=SimpleNamespace(sleep=lambda _:None),json=json)
        exec(compile(ast.Module(body=[function],type_ignores=[]),str(trial.__file__),'exec'),scope)
        expected=dict(native=(568,1210),rotate90=(0,1210),rotate180=(0,0),rotate270=(568,0))
        for mode,point in expected.items():
            scope['physical_tap'](0,0,scope['modes'][mode])
            self.assertIn(' tap '+str(point[0])+' '+str(point[1])+';',commands[-1])

    def test_uncertain_capture_install_stops_fixture_and_checks_source_owners(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(package_launch, 'PROJECT', snapshot_project(Path(directory)/'project')):
            root=Path(directory);commands=[];events=[]
            archive=write_preflight_archive(root,gpu=True)
            (root/'capture-frame.html').write_text('owned fixture')
            @legacy_transport
            def device(command,**kwargs):
                self.assertEqual(command[:4],['adb','-s','7G12000010905426','shell'] if command[3]=='shell' else ['adb','-s','7G12000010905426','push'])
                if command[3]=='push':return ''
                text=command[4];commands.append(text)
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-426'
                if text=='pidof miniapp':return '42'
                if text.startswith(('pidof ','grep -E ')):return ''
                if text.endswith('echo fresh'):return 'fresh'
                if text.endswith('echo absent'):return 'absent'
                if text.startswith('cat /etc/miniapp/resources/cfg.json'):
                    return json.dumps(dict(screen=dict(width=568,height=1210,direction=180,
                        tp_direction=180,tp_xoffset=0,tp_yoffset=0),device=dict(tp='/dev/input/by-path/hyn_ts')))
                if text=='cat /sys/class/backlight/dcs-backlight/bl_power':return '0'
                if text=='cat /sys/class/backlight/dcs-backlight/actual_brightness':return '255'
                if text=='timeout 5 v4l2-ctl -d /dev/video30 --get-fmt-video':
                    return "Width/Height : 3264/2448\nPixel Format : 'NV12'\nNumber of planes : 1\nBytes per Line : 3264\nSize Image : 11985408"
                if text.startswith('cat /etc/miniapp/resources/local_packages.json'):
                    return json.dumps(dict(PackageList=[dict(Category='HOME',SystemApp=True,id='8080222437664451')]))
                if text.startswith('cat /proc/net/tcp'):return 'sl local_address rem_address st'
                if text=="awk '{print $22}' /proc/42/stat":return '99'
                if text.startswith('test -d /tmp -a -x /tmp'):return 'PEN_CRASH_COUNTER_ABSENT'
                if text.startswith('cat /proc/sys/kernel/tainted'):return '0'
                if text.startswith('cat /sys/kernel/debug/dri/0/clients'):return 'command pid dev master a uid magic\n miniapp 42 0 y y 0 0'
                if text.startswith('cat /sys/kernel/debug/dri/0/state'):return 'plane[75]: Esmart1\n\tcrtc=(null)\n\tfb=0'
                if text.startswith('mkdir -m 700 /userdisk/pen-ordinary-y07-'):return ''
                if text.startswith('sha256sum /userdisk/pen-ordinary-y07-'):return receipt['archive_sha256']+'  test.amr'
                if text.startswith('miniapp_cli install '):raise subprocess.TimeoutExpired(command,kwargs['timeout'])
                if text in ('miniapp_cli start 8080222437664451 index','miniapp_cli uninstall 8001237796221269'):return '{"ret": 0}'
                if text.startswith('rm -rf /userdisk/pen-ordinary-y07-'):return ''
                self.fail('Unexpected device operation: '+text)
            def build(command,**kwargs):
                if '-o' in command:Path(command[command.index('-o')+1]).write_bytes(b'fixture executable')
                return subprocess.CompletedProcess(command,0)
            def owner(name):return SimpleNamespace(__enter__=lambda:events.append(name+'-enter'),
                __exit__=lambda *args:events.append(name+'-exit'))
            fixture=SimpleNamespace(start=lambda:dict(pid='77',birth='88'),close=lambda:events.append('fixture-close'))
            metadata=dict(capture_policy='system-ask',embedder_inputs={'pen_browser/pen_web_dialog_state.h':
                hashlib.sha256((trial.PROJECT/'chromium/embedder/pen_web_dialog_state.h').read_bytes()).hexdigest()})
            receipt,metadata=update_launch_fixture(archive,runtime_changes=metadata)
            argv=['trial','--serial','7G12000010905426','--archive',str(archive),'--output',str(root/'out'),
                '--capture-frame-actions','--gpu-actions','--fixture-directory',str(root),'--browser-mode','rotate90']
            with patch.object(sys,'argv',argv),patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}),\
                    patch.object(trial.subprocess,'check_output',side_effect=device),patch.object(trial.subprocess,'run',side_effect=build),\
                    patch('native_capture_audio_checks.owned_mic_route',return_value=owner('mic')),\
                    patch('native_capture_camera_checks.owned_camera_format',return_value=owner('camera')),\
                    patch('device_privacy_fixture.DevicePrivacyFixture',return_value=fixture):
                with self.assertRaises(subprocess.TimeoutExpired):trial.main()
            value=json.loads((root/'out/receipt.json').read_text())
            self.assertFalse(value['restored']);self.assertEqual(value['outcome'],'failed')
            self.assertIn('Install reply was not settled',value['cleanup_error'])
            self.assertEqual(value['failure']['type'],'TimeoutExpired')
            self.assertTrue(value['deferred_cleanup']['required'])
            self.assertEqual(events,['mic-enter','camera-enter','fixture-close','mic-exit','camera-exit'])
            self.assertEqual(commands.count('miniapp_cli uninstall 8001237796221269'),1)
            self.assertFalse(any('insmod ' in c or 'rmmod ' in c or c.startswith('kill ') for c in commands))

    def test_actual_finalizer_does_not_mask_original_failure_or_report_restored(self):
        main=next(n for n in ast.parse(Path(trial.__file__).read_text()).body
            if isinstance(n,ast.FunctionDef) and n.name=='main')
        node=next(n for n in reversed(main.body) if isinstance(n,ast.Try))
        node.body=[ast.Raise(exc=ast.Name(id='primary',ctx=ast.Load()),cause=None)]
        code=compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),trial.__file__,'exec')
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory);primary=subprocess.CalledProcessError(1,['adb','shell','<redacted>'])
            def offline(command):raise RuntimeError('cleanup transport unavailable')
            scope=dict(primary=primary,result={},receiver=None,forward_port=None,keyboard=None,installed=True,
                owner={'pid':'42','starttime':'99'},shell=offline,home='owned-home',remote='/userdisk/pen-owned',
                args=SimpleNamespace(output=output,serial='7G12000010905426'),sys=sys,json=json,
                APP=trial.APP,PKG=trial.PKG,failure_location=trial.failure_location)
            with self.assertRaises(subprocess.CalledProcessError) as caught:exec(code,scope)
            self.assertIs(caught.exception,primary)
            value=json.loads((output/'receipt.json').read_text())
            self.assertEqual(value['failure']['type'],'CalledProcessError')
            self.assertEqual(value['cleanup_failure']['type'],'RuntimeError')
            self.assertFalse(value['restored']);self.assertEqual(value['outcome'],'failed')
            self.assertEqual(value['deferred_cleanup']['test_directory'],'/userdisk/pen-owned')

    def test_capture_flags_refuse_other_scopes_before_archive_or_device_access(self):
        for extra in ([],['--gpu-actions','--visibility-copy-probe','absent'],['--gpu-actions','--serial','phone']):
            with self.subTest(extra=extra),tempfile.TemporaryDirectory() as directory:
                root=Path(directory)
                argv=['trial','--serial','7G12000010905426','--archive',str(root/'absent.amr'),
                    '--output',str(root/'out'),'--capture-frame-actions','--fixture-directory',str(root),*extra]
                with patch.object(sys,'argv',argv),patch.object(trial,'verify_ordinary_archive') as archive,\
                        patch.object(trial.subprocess,'check_output') as device:
                    with self.assertRaisesRegex(AssertionError,'isolated measured Y07 GPU'):trial.main()
                    archive.assert_not_called();device.assert_not_called()
                self.assertEqual(list(root.iterdir()),[])

    def test_four_capture_modes_reach_archive_check_without_device_access(self):
        for mode in ('native','rotate90','rotate180','rotate270'):
            argv=['trial','--serial','7G12000010905426','--archive','absent.amr','--output','unused',
                '--capture-frame-actions','--gpu-actions','--fixture-directory','unused','--browser-mode',mode]
            with self.subTest(mode=mode),patch.object(sys,'argv',argv),\
                    patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}),\
                    patch.object(trial,'verify_ordinary_archive',side_effect=FileNotFoundError('owned archive absent')) as archive,\
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(FileNotFoundError,'owned archive absent'):trial.main()
                archive.assert_called_once_with(Path('absent.amr'),True);device.assert_not_called()

    def test_copy_scene_binary_requires_current_session_and_geometry(self):
        session='a'*32
        def record(**updates):
            values=dict(magic=0x50485331,version=1,observed=123456,state=1,width=568,height=1210,count=1,opacity=1)
            values.update(updates)
            return struct.pack('<IIQ32s5I20i4x',values['magic'],values['version'],values['observed'],session.encode(),
                values['state'],values['width'],values['height'],values['count'],values['opacity'],1,2,10,20,*([0]*16))
        value=trial.copy_scene_record(record(),session)
        self.assertEqual(value['rectangles'],[[1,2,10,20]])
        blocked=record(state=0,count=0,opacity=0)
        self.assertEqual(trial.copy_scene_record(blocked,session,None)['state'],0)
        self.assertEqual(trial.copy_scene_record(blocked,session,0)['rectangles'],[])
        with self.assertRaises(AssertionError):trial.copy_scene_record(blocked,session)
        with self.assertRaises(AssertionError):trial.copy_scene_record(record(state=0),session,None)
        for kwargs in ({'magic':0},{'version':2},{'observed':0},{'state':0},{'width':960},{'count':6},{'opacity':2}):
            with self.subTest(kwargs=kwargs),self.assertRaises(AssertionError):trial.copy_scene_record(record(**kwargs),session)
        with self.assertRaises(AssertionError):trial.copy_scene_record(record()[:-1],session)
        with self.assertRaises(AssertionError):trial.copy_scene_record(record(),'b'*32)

    def test_binary_scene_uses_checked_text_rpc_on_legacy_adb(self):
        session='a'*32
        raw=struct.pack('<IIQ32s5I20i4x',0x50485331,1,123456,session.encode(),1,568,1210,0,0,*([0]*20))
        commands=[]
        def shell(command):
            commands.append(command)
            if command.startswith('stat '):return '600:0:152'
            self.assertEqual(command,"od -An -tx1 -v '/private/host scene'")
            return '\r\n'.join(' '.join(f'{b:02x}' for b in raw[i:i+16]) for i in range(0,len(raw),16))
        self.assertEqual(trial.read_copy_scene(shell,'/private/host scene',session)['observed_us'],123456)
        self.assertEqual(len(commands),2)
        for status in ('644:0:152','600:1:152','600:0:151'):
            with self.subTest(status=status),self.assertRaises(AssertionError):trial.read_copy_scene(lambda _:status,'/p',session)
        with self.assertRaises(AssertionError):trial.read_copy_scene(lambda c:'600:0:152' if c.startswith('stat ') else 'not hex','/p',session)

    def run_refused(self, mode, message):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); archive = write_preflight_archive(root); commands = []
            @legacy_transport
            def device(command, **kwargs):
                self.assertEqual(command[:3], ['adb', '-s', 'fixture'])
                self.assertEqual(command[3], 'shell')
                text = command[4]; commands.append(text)
                if text == 'uname -m': return 'armv7l' if mode == 'architecture' else 'aarch64'
                if text == 'hostname': return 'YoudaoDictionaryPen-fixture'
                if text.startswith('pidof '): return ''
                if text.endswith('echo fresh'):
                    return 'occupied' if mode == 'data' and text.count('/userdata/') else 'fresh'
                if text.startswith('cat /etc/miniapp/'):
                    if mode=='asleep':return json.dumps(dict(screen=dict(width=568,height=1210,direction=180,
                        tp_direction=180,tp_xoffset=0,tp_yoffset=0),device=dict(tp='/dev/input/by-path/hyn_ts')))
                    return json.dumps(dict(screen=dict(width=960,height=266,direction=270,
                        tp_direction=270,tp_xoffset=113,tp_yoffset=0),device=dict(tp='/dev/input/by-path/hyn_ts')))
                if text=='cat /sys/class/backlight/dcs-backlight/bl_power':return '4'
                if text=='cat /sys/class/backlight/dcs-backlight/actual_brightness':return '0'
                self.fail('Unexpected device access: ' + text)
            argv = ['trial', '--serial','fixture','--archive',str(archive),'--output',str(root/'output')]
            with patch.object(sys,'argv',argv), patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}), \
                    patch.object(trial.subprocess,'check_output',side_effect=device), patch.object(trial.subprocess,'run') as run:
                with self.assertRaisesRegex(AssertionError,message): trial.main()
                run.assert_not_called()
            self.assertFalse((root/'output').exists())
            self.assertFalse(any(word in text for text in commands for word in ('install ', 'start ', 'kill ', 'rm ', 'mkdir ', 'push ')))

    def test_refuse_phone_or_armv7_before_writes(self): self.run_refused('architecture','')
    def test_refuse_existing_alternate_test_data_root(self): self.run_refused('data','Preserve existing test app/data')
    def test_refuse_unverified_sku_geometry(self): self.run_refused('geometry','')
    def test_sleeping_display_is_refused_before_install_or_any_mutation(self):self.run_refused('asleep','display must be awake')

    def test_receipt_records_the_selected_device_not_the_spoofed_model(self):
        tree=ast.parse(Path(trial.__file__).read_text())
        main=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='main')
        assignment=next(node for node in main.body if isinstance(node,ast.Assign) and
            any(isinstance(target,ast.Name) and target.id=='result' for target in node.targets))
        screen=dict(width=568,height=1210,direction=180)
        values=dict(args=SimpleNamespace(serial='7G12000010905426',gpu_actions=False,capture_frame_actions=False),
            architecture='aarch64',hostname='YoudaoDictionaryPen-426',s=screen,touch='/dev/input/by-path/hyn_ts',
            receipt={'archive_sha256':'a'*64},miniapp='3037',birth='2040343',crash='1',taint='0',needs_fixture=False,
            remote='/userdisk/pen-owned')
        exec(compile(ast.Module(body=[assignment],type_ignores=[]),str(trial.__file__),'exec'),values)
        self.assertEqual(values['result']['device'],dict(serial='7G12000010905426',architecture='aarch64',
            hostname='YoudaoDictionaryPen-426',screen=screen,touch_device='/dev/input/by-path/hyn_ts'))


if __name__ == '__main__': unittest.main()

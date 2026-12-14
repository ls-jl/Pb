# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import copy
import ast
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import patch
import ordinary_package_trial
from ordinary_package_trial import ordinary_configuration,listening_ports,launcher_button,ordinary_taint_transition,new_kernel_diagnostics
from remote_shell_fixture import legacy_transport, RemoteResult
from launch_archive_fixture import seal_launch_fixture, update_launch_fixture, archive_entries, write_entries, snapshot_project
import package_launch

def configuration():
    receipt={'appid':'8001237796221269','gpu_mode':'off','distribution_variant':'cpu-clean',
        'diagnostic_capture':False,'diagnostics':False,'diagnostic_timeout_seconds':0,'touch_trial':True,
        'keyboard_backend':'auto','test_url':'','gpu_startup_override':''}
    props={'browser_engine':'chromium','development_no_sandbox':True,'browser_gpu_mode':'off',
        'browser_diagnostic_capture':False,'browser_diagnostics':False,'browser_diagnostic_timeout_seconds':0,
        'browser_input_enabled':True,'keyboard_backend':'auto','browser_test_url':'',
        'browser_gpu_startup_override':''}
    return receipt,{'appid':receipt['appid'],'props':props}

def write_preflight_archive(root, gpu=False):
    receipt,manifest=configuration()
    if gpu:
        receipt.update(gpu_mode='auto',distribution_variant='gpu-private')
        manifest['props']['browser_gpu_mode']='auto'
    runtime_metadata={'distribution_variant':receipt['distribution_variant'],'mpp_backend':'direct',
        'unstripped_content_sha256':'0'*64,
        'embedder_inputs':{'pen_browser/pen_renderer_status.h':'0'*64}}
    if gpu:runtime_metadata['gpu_kernel_policy']='existing-device-only'
    runtime=json.dumps(runtime_metadata).encode()
    archive=root/'ordinary.amr'
    with zipfile.ZipFile(archive,'w') as package:
        package.writestr('manifest.json',json.dumps(manifest))
        package.writestr('assets/browser-runtime/runtime-manifest.json',runtime)
        for name in ('assets/browser-runtime/pen_browser','assets/browser-runtime/browser-supervisor',
                'assets/browser-runtime/libexec/browser-spawn','libs/libjsapi_browser_12345.so'):
            package.writestr(name,b'preflight-only fixture; never installed')
    receipt.update(archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
        jsapi_sha256=hashlib.sha256(b'preflight-only fixture; never installed').hexdigest(),
        runtime_manifest_sha256=hashlib.sha256(runtime).hexdigest())
    seal_launch_fixture(archive,receipt)
    (root/'package-receipt.json').write_text(json.dumps(receipt))
    return archive

class OrdinaryTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(tempfile.TemporaryDirectory(prefix='ordinary-source-fixture-'))
        project = snapshot_project(Path(temporary)/'project')
        self.enterContext(patch.object(package_launch, 'PROJECT', project))
        decoder=patch('ordinary_package_trial.require_image_module')
        self.image_decoder=decoder.start()
        self.addCleanup(decoder.stop)

    def test_missing_host_decoder_refuses_before_device_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root)
            self.image_decoder.side_effect=ModuleNotFoundError('No module named PIL')
            argv=['trial','--serial','chosen-serial','--archive',str(archive),'--output',str(root/'output')]
            with patch.object(sys,'argv',argv),patch('ordinary_package_trial.subprocess.check_output') as device:
                with self.assertRaises(ModuleNotFoundError):ordinary_package_trial.main()
                device.assert_not_called()
            self.assertFalse((root/'output').exists())

    def test_retained_gpu_is_explicit_measured_device_only(self):
        for serial, extra in (('fixture',['--gpu-actions']),('MEB0400008900794',[])):
            argv=['trial','--serial',serial,'--archive','absent.amr','--output','unused',
                '--retained-gpu-ownership','owner.json',*extra]
            with self.subTest(serial=serial,extra=extra),patch.object(sys,'argv',argv), \
                    patch('ordinary_package_trial.verify_ordinary_launch_archive') as archive, \
                    patch('ordinary_package_trial.subprocess.check_output') as device:
                with self.assertRaisesRegex(AssertionError,'Retained legacy GPU requires'):
                    ordinary_package_trial.main()
                archive.assert_not_called();device.assert_not_called()

    def test_orange_gpu_capture_requires_retained_ownership_and_keeps_four_modes(self):
        for mode in ('native','rotate90','rotate180','rotate270'):
            argv=['trial','--serial','MEB0400008900794','--archive','absent.amr','--output','unused',
                '--gpu-actions','--capture-actions','--capture-frame-actions','--fixture-directory','unused',
                '--retained-gpu-ownership','owner.json','--browser-mode',mode]
            with self.subTest(mode=mode),patch.object(sys,'argv',argv),\
                    patch('ordinary_package_trial.verify_ordinary_launch_archive',side_effect=FileNotFoundError('owned archive absent')) as archive,\
                    patch('ordinary_package_trial.subprocess.check_output') as device:
                with self.assertRaisesRegex(FileNotFoundError,'owned archive absent'):ordinary_package_trial.main()
                archive.assert_called_once_with(Path('absent.amr'),True);device.assert_not_called()
        argv=['trial','--serial','MEB0400008900794','--archive','absent.amr','--output','unused',
            '--gpu-actions','--capture-actions','--fixture-directory','unused']
        with patch.object(sys,'argv',argv),patch('ordinary_package_trial.verify_ordinary_launch_archive') as archive,\
                patch('ordinary_package_trial.subprocess.check_output') as device:
            with self.assertRaisesRegex(AssertionError,'GPU capture requires'):ordinary_package_trial.main()
            archive.assert_not_called();device.assert_not_called()

    def test_actual_gpu_capture_guard_stops_under_pressure_but_never_blocks_cleanup(self):
        from ordinary_lifecycle_trial import record_headroom
        tree=ast.parse(Path(ordinary_package_trial.__file__).read_text())
        main=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='main')
        functions=[node for node in main.body if isinstance(node,ast.FunctionDef) and node.name in ('memory_guard','capture_shell')]
        final=next(node for node in main.body if isinstance(node,ast.Try)).finalbody
        self.assertIsInstance(final[0],ast.Assign)
        self.assertEqual(final[0].targets[0].id,'headroom_checks');self.assertIs(final[0].value.value,False)
        cleanup=ast.parse('def cleanup():\n nonlocal headroom_checks\n return capture_shell("cleanup-check")\n').body[0]
        cleanup.body.insert(1,copy.deepcopy(final[0]))
        # Preserve nonlocal semantics using the real functions, not a parallel policy model.
        outer=ast.parse('def construct():\n last_headroom_check=0\n headroom_checks=True\n return memory_guard,capture_shell,cleanup\n').body[0]
        outer.body[2:2]=functions+[cleanup]
        commands=[];clock=[10];available=[200000]
        def shell(command):
            commands.append(command)
            return 'MemAvailable: '+str(available[0])+' kB\n' if command=='cat /proc/meminfo' else 'read-only'
        scope=dict(gpu_capture=True,time=SimpleNamespace(monotonic=lambda:clock[0]),record_headroom=record_headroom,
            shell=shell,evidence={'headroom_observation':{}})
        exec(compile(ast.fix_missing_locations(ast.Module(body=[outer],type_ignores=[])),str(ordinary_package_trial.__file__),'exec'),scope)
        guard,capture_shell,cleanup=scope['construct']();guard(startup=True)
        self.assertEqual(capture_shell('cat owned-log'),'read-only')
        self.assertEqual(commands.count('cat /proc/meminfo'),1)
        clock[0]+=1;available[0]=81919
        with self.assertRaisesRegex(AssertionError,'Protective stop: MemAvailable=81919KiB'):
            capture_shell('must-not-run')
        self.assertNotIn('must-not-run',commands)
        self.assertEqual(scope['evidence']['headroom_observation']['min_available_kib'],81919)
        self.assertEqual(cleanup(),'read-only')
        self.assertIn('cleanup-check',commands)

    def test_retained_gpu_refuses_autoload_and_packaged_modules_before_device_access(self):
        for fault in ('autoload','module'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);archive=write_preflight_archive(root,gpu=True)
                receipt=json.loads((root/'package-receipt.json').read_text())
                metadata={'distribution_variant':'gpu-private','mpp_backend':'direct',
                    'gpu_kernel_policy':'autoload' if fault=='autoload' else 'existing-device-only'}
                if fault=='module':
                    with zipfile.ZipFile(archive,'a') as package:
                        package.writestr('assets/browser-runtime/gpu/modules/foreign.ko',b'never installed')
                    receipt['archive_sha256']=hashlib.sha256(archive.read_bytes()).hexdigest()
                    (root/'package-receipt.json').write_text(json.dumps(receipt))
                update_launch_fixture(archive,runtime_changes=metadata)
                argv=['trial','--serial','MEB0400008900794','--archive',str(archive),'--output',str(root/'output'),
                    '--gpu-actions','--retained-gpu-ownership','owner.json']
                with patch.object(sys,'argv',argv), \
                        patch('ordinary_package_trial.subprocess.check_output') as device:
                    with self.assertRaisesRegex(AssertionError,'must never autoload' if fault=='autoload' else 'must not package a KO'):
                        ordinary_package_trial.main()
                    device.assert_not_called();self.image_decoder.assert_not_called()

    def test_rotated_mode_cannot_enter_legacy_ui_or_gpu_collectors(self):
        for mode in ('rotate90','rotate180','rotate270'):
            for extra in ([],['--gpu-actions','--capture-actions','--fixture-directory','unused']):
                argv=['trial','--serial','never-use-a-device','--archive','absent.amr','--output','unused','--browser-mode',mode,*extra]
                with self.subTest(mode=mode,extra=extra),patch.object(sys,'argv',argv),patch('ordinary_package_trial.subprocess.check_output') as device:
                    with self.assertRaisesRegex(AssertionError,'Rotated ordinary mode requires'):
                        ordinary_package_trial.main()
                    device.assert_not_called()

    def test_capture_mode_refuses_legacy_deny_packages_before_device_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root)
            argv=['trial','--serial','chosen-serial','--archive',str(archive),'--output',str(root/'output'),
                '--capture-actions','--fixture-directory',str(root)]
            with patch.object(sys,'argv',argv),patch('ordinary_package_trial.subprocess.check_output') as device:
                with self.assertRaises(AssertionError):ordinary_package_trial.main()
                device.assert_not_called();self.image_decoder.assert_not_called()
            self.assertFalse((root/'output').exists())

    def test_legacy_zero_transport_with_remote_failure_cannot_reach_install(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root);calls=[]
            @legacy_transport
            def device(command,**unused):
                self.assertEqual(command[:4],['adb','-s','chosen-serial','shell'])
                calls.append(command[4]);self.assertEqual(command[4],'uname -m')
                return RemoteResult('aarch64',17)
            argv=['trial','--serial','chosen-serial','--archive',str(archive),'--output',str(root/'output')]
            with patch.object(sys,'argv',argv),patch('ordinary_package_trial.subprocess.check_output',side_effect=device), \
                    patch('ordinary_package_trial.subprocess.run') as mutation:
                with self.assertRaises(subprocess.CalledProcessError) as failure:ordinary_package_trial.main()
                self.assertEqual(failure.exception.returncode,17)
                mutation.assert_not_called()
            self.assertEqual(calls,['uname -m']);self.assertFalse((root/'output').exists())

    def test_global_terminal_without_page_hide_is_valid_but_uuid_is_not_success(self):
        opened='console.warn: keyboard global request id=current kind=address uuid=uuid-1\n'
        self.assertEqual(ordinary_package_trial.global_keyboard_open(opened,'current'),{'uuid':'uuid-1'})
        self.assertIsNone(ordinary_package_trial.global_keyboard_terminal(opened,'','current','confirmed'))
        app=opened+'console.warn: keyboard backend ready backend=global evidence=confirmed id=current\n'
        native='[WARNING] Pen keyboard completion id=current status=confirmed reason=user_confirmed\n'
        self.assertEqual(ordinary_package_trial.global_keyboard_terminal(app,native,'current','confirmed'),
            {'terminal':'confirmed','page_hide_observed':False})
        hidden=app+'console.warn: keyboard backend ready backend=global evidence=page_hide id=current\n'
        self.assertTrue(ordinary_package_trial.global_keyboard_terminal(hidden,native,'current','confirmed')['page_hide_observed'])

    def test_global_evidence_rejects_other_requests_empty_uuid_duplicate_open_or_terminal(self):
        opened='keyboard global request id=current kind=address uuid=uuid-1\n'
        app='keyboard backend ready backend=global evidence=cancelled id=current\n'
        native='Pen keyboard completion id=current status=cancelled reason=user_cancelled\n'
        for text in (opened.replace('id=current','id=old'),opened.replace('id=current','id=current-extra')):
            self.assertIsNone(ordinary_package_trial.global_keyboard_open(text,'current'))
        for text in (opened+opened,opened.replace('uuid=uuid-1','uuid='),opened.replace('uuid=uuid-1','uuid=empty')):
            with self.assertRaises(AssertionError):ordinary_package_trial.global_keyboard_open(text,'current')
        for wrong_app,wrong_native in ((app.replace('id=current','id=old'),native),
                (app,native.replace('id=current','id=current-extra')),(app,'')):
            self.assertIsNone(ordinary_package_trial.global_keyboard_terminal(wrong_app,wrong_native,'current','cancelled'))
        for wrong_app,wrong_native in ((app+app,native),(app,native+native),
                (app.replace('evidence=cancelled','evidence=confirmed'),native),
                (app,native.replace('status=cancelled','status=confirmed'))):
            with self.assertRaises(AssertionError):
                ordinary_package_trial.global_keyboard_terminal(wrong_app,wrong_native,'current','cancelled')

    def test_only_owned_out_of_tree_transition_is_expected_not_warnings_or_clearing(self):
        lines=['Pen GPU owner: loaded owned module='+name for name in
            ('pen_gpu_power','pen_gpu_platform','bifrost_kbase')]
        log='\n'.join(lines)+'\n'
        self.assertFalse(ordinary_taint_transition('4096','4096',True,'')['owned_out_of_tree_added'])
        self.assertTrue(ordinary_taint_transition('0','4096',True,log)['owned_out_of_tree_added'])
        for before,after,gpu,text in (('0','4096',False,log),('0','4096',True,''),
                ('0','4608',True,log),('4096','4608',True,log),('4096','0',True,log),
                ('0','128',True,log),('0','8192',True,log),('','0',True,log)):
            with self.subTest(before=before,after=after),self.assertRaises(AssertionError):
                ordinary_taint_transition(before,after,gpu,text)
        for missing in range(len(lines)):
            with self.subTest(missing=missing),self.assertRaises(AssertionError):
                ordinary_taint_transition('0','4096',True,'\n'.join(lines[:missing]+lines[missing+1:]))
        for malformed in ('\n'.join([lines[0]]*3),log.replace(lines[2],lines[2]+'-foreign')):
            with self.subTest(malformed=malformed),self.assertRaises(AssertionError):
                ordinary_taint_transition('0','4096',True,malformed)

    def test_taint_guard_matches_actual_native_owner_log_and_stock_module_contract(self):
        runtime=Path(__file__).resolve().parents[1]/'runtime'
        owner=(runtime/'pen-gpu-owner.cc').read_text()
        emissions=[line.strip() for line in owner.splitlines() if 'loaded owned module=' in line]
        self.assertEqual(len(emissions),1)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'owner-log.cc';binary=root/'owner-log'
            source.write_text('#include <cstdio>\n#include "pen-gpu-stock-profile.h"\n'
                'int main() { using namespace pen::gpu; '
                'for (unsigned index=0; index<sizeof(kModules)/sizeof(kModules[0]); ++index) { '
                +emissions[0]+' } }\n')
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-I'+str(runtime),
                str(source),'-o',str(binary)],check=True,capture_output=True,timeout=15)
            result=subprocess.run([str(binary)],check=True,capture_output=True,text=True,timeout=5)
        self.assertEqual(len(result.stderr.splitlines()),3)
        self.assertEqual(result.stdout,'')
        self.assertTrue(ordinary_taint_transition('0','4096',True,result.stderr)['owned_out_of_tree_added'])

    def test_kernel_diagnostics_do_not_disappear_when_taint_is_expected(self):
        before='\n'.join('[%d] old event'%i for i in range(20))
        after=before+'\n[21] Pen GPU owner module loaded\n[22] vdd_cpu_npu_gpu: Underflow of regulator enable count\n[23] WARNING: fault\n'
        self.assertEqual(new_kernel_diagnostics(before,after),[
            '[22] vdd_cpu_npu_gpu: Underflow of regulator enable count','[23] WARNING: fault'])
        self.assertEqual(new_kernel_diagnostics(before,before+'\n[21] normal'),[])
        for changed in ('','[21] missing baseline',before+'\n'+before):
            with self.assertRaises(AssertionError):new_kernel_diagnostics(before,changed)
    def test_shared_archive_gate_binds_native_library_before_any_device_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root)
            ordinary_package_trial.verify_ordinary_launch_archive(archive)
            receipt=json.loads((root/'package-receipt.json').read_text())
            receipt['jsapi_sha256']='f'*64
            (root/'package-receipt.json').write_text(json.dumps(receipt))
            with patch('ordinary_package_trial.subprocess.check_output') as device:
                with self.assertRaisesRegex(ValueError,'unbound archived payload'):
                    ordinary_package_trial.verify_ordinary_launch_archive(archive)
                device.assert_not_called()

    def test_historical_inspection_does_not_grant_launch_admission(self):
        from package_launch import CONTRACT_PATH
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root)
            entries=archive_entries(archive);del entries[CONTRACT_PATH];write_entries(archive,entries)
            path=root/'package-receipt.json';receipt=json.loads(path.read_text())
            receipt.pop('launch_contract_sha256')
            receipt['archive_sha256']=hashlib.sha256(archive.read_bytes()).hexdigest()
            path.write_text(json.dumps(receipt))
            ordinary_package_trial.verify_ordinary_archive(archive)
            with self.assertRaisesRegex(ValueError,'missing standalone launch contract'):
                ordinary_package_trial.verify_ordinary_launch_archive(archive)

    def test_install_timeout_cannot_skip_uninstall_or_certify_a_late_launch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);archive=write_preflight_archive(root);calls=[]
            cfg={'screen':dict(width=960,height=266,direction=270,tp_direction=270,tp_xoffset=113,tp_yoffset=0),
                 'device':{'tp':'/dev/input/by-path/hyn_ts'}}
            @legacy_transport
            def adb(command,**kwargs):
                self.assertEqual(command[:3],['adb','-s','fixture'])
                calls.append(command)
                if command[3]=='push':return ''
                self.assertEqual(command[3],'shell');text=command[4]
                if text.startswith('miniapp_cli install '):
                    self.assertEqual(kwargs['timeout'],180)
                    raise subprocess.TimeoutExpired(command,kwargs['timeout'])
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                if text=='pidof miniapp':return '42'
                if text.startswith('pidof ') or text.startswith('grep -E '):return ''
                if text.endswith('echo free'):return 'free'
                if text.endswith('echo fresh'):return 'fresh'
                if text.endswith('echo absent'):return 'absent'
                if text=='cat /etc/miniapp/resources/cfg.json':return json.dumps(cfg)
                if text=='cat /etc/miniapp/resources/local_packages.json':
                    return json.dumps({'PackageList':[{'Category':'HOME','SystemApp':True,'id':'1234567890'}]})
                if text in ('cat /tmp/app_crash_count','cat /proc/sys/kernel/tainted'):return '0'
                if text=='cat /proc/net/tcp':return ' sl local_address rem_address st\n'
                if 'IPV6_TABLE_ABSENT' in text:return 'IPV6_TABLE_ABSENT'
                if text=="awk '{print $22}' /proc/42/stat":return '99'
                if text.startswith(('mkdir -m 700 /userdisk/pen-ordinary-','rm -rf /userdisk/pen-ordinary-')):return ''
                if text in ('miniapp_cli start 1234567890 index','miniapp_cli uninstall 8001237796221269'):return '{"ret": 0}'
                self.fail('Unexpected device operation: '+text)
            argv=['ordinary_package_trial.py','--serial','fixture','--archive',str(archive),'--output',str(root/'output')]
            with patch.object(sys,'argv',argv),patch('ordinary_package_trial.subprocess.check_output',side_effect=adb),\
                    patch('ordinary_package_trial.subprocess.run',return_value=subprocess.CompletedProcess([],0)):
                with self.assertRaises(AssertionError):ordinary_package_trial.main()
            result=json.loads((root/'output/receipt.json').read_text())
            self.assertEqual(result['outcome'],'failed');self.assertFalse(result['restored'])
            self.assertTrue(result['test_app_absent']);self.assertNotIn('install_response_confirmed',result)
            self.assertIn('timed out',result['error'])
            self.assertEqual(sum(call[-1]=='miniapp_cli uninstall 8001237796221269' for call in calls),1)

    def test_both_install_roots_and_ambiguous_home_refuse_before_mutation(self):
        for scenario in ('secondary','primary','ambiguous-home','missing-home','armv7','other-sku'):
            with self.subTest(scenario=scenario),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);archive=write_preflight_archive(root);calls=[]
                @legacy_transport
                def adb(command,**unused):
                    self.assertEqual(command[:4],['adb','-s','chosen-serial','shell'])
                    text=command[4];calls.append(text)
                    if text=='uname -m':return 'armv7l' if scenario=='armv7' else 'aarch64'
                    if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                    if text.startswith('pidof '):return ''
                    if text.startswith('test '):
                        occupied=scenario=='secondary' and '/userdisk/secondary/' in text or scenario=='primary' and '/userdata/' in text
                        return 'occupied' if occupied else 'fresh'
                    if text=='cat /etc/miniapp/resources/cfg.json':
                        return json.dumps({'screen':dict(width=568 if scenario=='other-sku' else 960,
                            height=266,direction=270,tp_direction=270,tp_xoffset=113,tp_yoffset=0),
                            'device':{'tp':'/dev/input/by-path/hyn_ts'}})
                    if text=='cat /etc/miniapp/resources/local_packages.json':
                        home={'Category':'HOME','SystemApp':True,'id':'1234567890'}
                        return json.dumps({'PackageList':[home,dict(home,id='2345678901')] if scenario=='ambiguous-home' else []})
                    self.fail('Unexpected preflight operation: '+text)
                argv=['trial','--serial','chosen-serial','--archive',str(archive),'--output',str(root/'output')]
                with patch.object(sys,'argv',argv),patch('ordinary_package_trial.subprocess.check_output',side_effect=adb), \
                        patch('ordinary_package_trial.subprocess.run') as run:
                    reason=('Preserve existing test app/data' if scenario in ('secondary','primary') else
                        'unique registered system Home' if scenario in ('ambiguous-home','missing-home') else
                        'Unsupported dictionary-pen architecture' if scenario=='armv7' else 'Other SKU needs')
                    with self.assertRaisesRegex(AssertionError,reason):ordinary_package_trial.main()
                    run.assert_not_called()
                self.assertFalse((root/'output').exists())
                self.assertFalse(any(text.startswith(('miniapp_cli ','mkdir ','kill ','rm ','chmod ')) for text in calls))

    def test_launch_locator_uses_the_actual_control_not_a_fixed_row(self):
        def pixel(point):
            x,y=point
            return (121,214,107) if 10<=x<122 and 142<=y<178 else (0,0,0)
        self.assertEqual(launcher_button(960,266,pixel),(65.5,159.5))
        self.assertEqual(launcher_button(568,1210,pixel),(65.5,159.5))
        with self.assertRaises(AssertionError):launcher_button(960,266,lambda _: (0,0,0))
        with self.assertRaises(AssertionError):launcher_button(960,266,lambda _: (121,214,107))
        with self.assertRaises(AssertionError):launcher_button(266,960,pixel)

    def test_actual_ordinary_configuration(self):
        receipt,manifest=configuration();ordinary_configuration(receipt,manifest)
        for key in receipt:
            changed=copy.deepcopy(receipt);changed.pop(key)
            with self.assertRaises(AssertionError):ordinary_configuration(changed,manifest)
        for key in manifest['props']:
            changed=copy.deepcopy(manifest);changed['props'].pop(key)
            with self.assertRaises(AssertionError):ordinary_configuration(receipt,changed)
        for target,key,value in (('receipt','diagnostic_timeout_seconds',False),('props','browser_diagnostics',0),
            ('receipt','diagnostic_capture',True),('props','browser_test_url','http://127.0.0.1/'),
            ('props','development_no_sandbox',False)):
            a,b=copy.deepcopy(receipt),copy.deepcopy(manifest)
            (a if target=='receipt' else b['props'])[key]=value
            with self.assertRaises(AssertionError):ordinary_configuration(a,b)

    def test_removed_import_cli_is_rejected_before_archive_or_device_access(self):
        for flag in ('--import-wpe-data','--import-wpe-data=false','--migration-actions',
                '--pen-import-wpe-db=/unused-legacy-database'):
            argv=['trial','--serial','never-use-a-device','--archive','absent.amr','--output','unused',flag]
            stderr=io.StringIO()
            with self.subTest(flag=flag),patch.object(sys,'argv',argv), \
                    patch('ordinary_package_trial.verify_ordinary_launch_archive') as archive, \
                    patch('ordinary_package_trial.subprocess.check_output') as device, \
                    patch('ordinary_package_trial.subprocess.run') as run,contextlib.redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as error:ordinary_package_trial.main()
                self.assertEqual(error.exception.code,2)
                self.assertIn('unrecognized arguments: '+flag,stderr.getvalue())
                archive.assert_not_called();device.assert_not_called();run.assert_not_called()

    def test_gpu_requires_an_explicit_matching_variant(self):
        receipt,manifest=configuration()
        with self.assertRaises(AssertionError):ordinary_configuration(receipt,manifest,True)
        receipt.update(gpu_mode='auto',distribution_variant='gpu-private')
        manifest['props']['browser_gpu_mode']='auto'
        ordinary_configuration(receipt,manifest,True)
        with self.assertRaises(AssertionError):ordinary_configuration(receipt,manifest)

    def test_real_socket_table_fields_not_string_search(self):
        header=' sl local_address rem_address st\n'
        self.assertEqual(listening_ports(header),set())
        self.assertEqual(listening_ports(header+'0: 0100007F:2406 00000000:0000 0A\n'),{9222})
        self.assertEqual(listening_ports(header+'0: 00000000000000000000000000000000:2406 00:00 01\n'),set())
        for raw in ('', 'missing', header+'bad\n'):
            with self.assertRaises(AssertionError):listening_ports(raw)

    def test_existing_data_refused_before_any_device_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);archive=write_preflight_archive(root)
            commands=root/'commands';adb=root/'adb'
            (root/'PIL').mkdir()
            (root/'PIL/__init__.py').write_text('Image=object()\n')
            adb.write_text('''#!/usr/bin/python3
import atexit,os,sys
from remote_shell_fixture import decode_shell_frame
command,marker=decode_shell_frame(sys.argv[-1])
if marker:atexit.register(lambda:sys.stdout.write(marker+'0\\n'))
with open(os.environ['ORDINARY_COMMANDS'],'a') as out:out.write(command+'\\n')
if command=='uname -m':print('aarch64')
elif command=='hostname':print('YoudaoDictionaryPen-fixture')
elif command.startswith('pidof'):pass
elif command.startswith('test') and '/data' not in command:print('free')
elif command.startswith('test') and command.endswith('echo free'):print('free')
elif command.startswith('test') and command.endswith('echo fresh'):print('existing')
else:raise SystemExit('Unexpected device operation: '+command)
''');adb.chmod(0o755)
            result=subprocess.run([sys.executable,str(Path(__file__).with_name('ordinary_package_trial.py')),
                '--serial','fixture','--archive',str(archive),'--output',str(root/'output')],
                capture_output=True,text=True,timeout=10,env=dict(os.environ,
                    PATH=str(root)+os.pathsep+os.environ['PATH'],
                    PYTHONPATH=str(root)+os.pathsep+str(Path(__file__).parent),ORDINARY_COMMANDS=str(commands)))
            self.assertNotEqual(result.returncode,0)
            self.assertIn('Preserve existing test app/data',result.stderr)
            self.assertFalse((root/'output').exists())
            self.assertFalse(any(word in commands.read_text() for word in ('install ','start ','kill ','rm ','push')))

if __name__=='__main__':unittest.main()

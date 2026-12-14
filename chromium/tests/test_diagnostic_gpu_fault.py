# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real fault result, guard and runner boundaries with explicit device IO fixtures."""
import copy
import ast
import json
import os
import shutil
import subprocess
import sys
from types import SimpleNamespace
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from native_gpu_fault_control import validate_result,run_actor
from diagnostic_stock_gpu_guard import DiagnosticStockGpuGuard
from native_stock_gpu_guard import NativeStockGpuGuard,DEVICE
from gpu_owner_inputs import DIAGNOSTIC_POLICY
import test_native_stock_gpu_guard as stock_fixture
import miniapp_rotation_trial as trial
import diagnostic_gpu_admission as admission
from native_gpu_fault_checks import verify_exit
import native_gpu_fault_checks as checks
from test_native_gpu_kernel_reset import KernelDevice
from native_profile_geometry import ProfileGeometry
import gpu_owner_inputs as inputs
from diagnostic_gpu_history_fixture import historical_owner_context, sealed_owner_build

SERIAL='MEA2300009007113'


def actor(owner):
    return dict(kind='diagnostic-gpu-fault-control-v1',success=True,phase='complete',errno=0,
        owner_pid=int(owner['pid']),owner_birth=owner['birth'],boot=owner['boot'],trial=owner['trial'],
        module_inode=owner['module2'].split(':')[2],serial_selector=SERIAL,session=owner['session'],generation=owner['generation'],attempted=True,
        write_return=-1,write_errno=5,initial_fault=0,initial_status=0,fault=2,status=3,samples=1,
        contexts_created=0,control_fds_closed=True,retirement_observed=True,
        control_fds_opened=2,control_fds_close_attempts=2,control_close_errno=0,
        storage_release_authorized=False,kernel_syscall_may_block=True)


class FaultResultTests(unittest.TestCase):
    def setUp(self):
        self.owner=dict(pid='50',birth='90',boot='boot',trial='a'*16,module2='hash:7:123:note',session='a'*32,generation='1')

    def test_consumed_retired_failure_is_not_storage_release(self):
        value=actor(self.owner)
        self.assertIs(validate_result(value,self.owner,SERIAL),value)
        changes=dict(success=False,phase='write',errno=5,owner_pid=51,owner_birth='91',boot='other',
            trial='b'*16,module_inode='124',serial_selector='phone',session='b'*32,generation='2',attempted=False,write_return=2,
            write_errno=0,initial_fault=1,initial_status=2,fault=3,status=2,samples=0,
            contexts_created=True,control_fds_closed=False,retirement_observed=False,
            storage_release_authorized=True,kernel_syscall_may_block=False)
        for key,value in changes.items():
            with self.subTest(field=key),self.assertRaises(AssertionError):
                validate_result(dict(actor(self.owner),**{key:value}),self.owner,SERIAL)

    def test_rpc_nonzero_timeout_or_partial_reply_is_not_retried(self):
        for failure in (None,'exit','timeout','json'):
            with self.subTest(failure=failure):
                calls=[];evidence={}
                def shell(command,timeout=None):
                    calls.append(command)
                    if command.startswith('test ! -e '):return ''
                    if command.startswith('if test -f '):return 'FAULT_CONTROL write-enter'
                    self.assertEqual(timeout,30)
                    if failure=='timeout':raise subprocess.TimeoutExpired(['redacted'],30)
                    if failure=='exit':raise subprocess.CalledProcessError(1,['redacted'],output=json.dumps(actor(self.owner)))
                    return '{bad' if failure=='json' else json.dumps(actor(self.owner))
                if failure:
                    with self.assertRaises((AssertionError,ValueError,subprocess.SubprocessError)):
                        run_actor(shell,'/owned/gpu-fault-control','/runtime','/work',self.owner,SERIAL,evidence)
                else:run_actor(shell,'/owned/gpu-fault-control','/runtime','/work',self.owner,SERIAL,evidence)
                self.assertEqual(sum(c.startswith('umask ') for c in calls),1)
                with self.assertRaises(AssertionError):
                    run_actor(shell,'/owned/gpu-fault-control','/runtime','/work',self.owner,SERIAL,evidence)


class DiagnosticGuardTests(unittest.TestCase):
    def setUp(self):
        self.io=stock_fixture.NativeStockGuardTests();self.io.setUp()
        self.io.state['trial']='a'*16
        self.io.rows['cat '+DEVICE+'/driver_override']='pen-mali-'+self.io.state['trial']

    def guard(self):
        with patch.object(DiagnosticStockGpuGuard,'snapshot',return_value=self.io.baseline):
            guard=DiagnosticStockGpuGuard(self.io.shell,SERIAL,DIAGNOSTIC_POLICY,'/work')
        ready='\n'.join((self.io.state['session'],self.io.state['generation'],self.io.state['pid'],'gpu'))
        with patch.object(guard,'journal',return_value=copy.deepcopy(self.io.state)),patch.object(guard,'private',return_value=ready), \
             patch('native_stock_gpu_guard.proc_birth',return_value=self.io.state['birth']), \
             patch('diagnostic_stock_gpu_guard.pins',return_value=self.io.modules) as pins:
            guard.verify_active(self.io.state['session'],'native')
            pins.assert_called_once_with(diagnostic=True)
        return guard

    def line(self):
        return '[12.345] pen-mali-'+self.io.state['trial']+' ff320000.gpu: GPU reset failed=-5; submitted work retained'

    def test_normal_constructor_still_rejects_diagnostic_policy(self):
        with self.assertRaises(AssertionError):NativeStockGpuGuard(self.io.shell,SERIAL,DIAGNOSTIC_POLICY,'/work')
        for serial,policy in (('7G12000010905426',DIAGNOSTIC_POLICY),(SERIAL,'stock-owned-development-v1')):
            with self.assertRaises(AssertionError):DiagnosticStockGpuGuard(self.io.shell,serial,policy,'/work')

    def test_only_one_bound_consumed_fault_can_exempt_its_exact_kernel_line(self):
        guard=self.guard()
        self.assertEqual(guard.kernel_errors([self.line()]),[self.line()])
        guard.record_fault(actor(self.io.state))
        self.assertEqual(guard.kernel_errors([self.line()]),[])
        with self.assertRaises(AssertionError):guard.record_fault(actor(self.io.state))
        for lines in ([],[self.line(),self.line()],[self.line().replace('a'*16,'b'*16)]):
            with self.assertRaises(AssertionError):guard.kernel_errors(lines)
        for failure in ('WARNING: fail','SError','GPU fatal quiesce failed=-5','GPU counter drain failed=-5',
                        'GPU sampling drain failed=-5','GPU context cancellation failed=-5','GPU reset retirement failed=-5'):
            with self.subTest(failure=failure):
                self.assertEqual(guard.kernel_errors([self.line(),failure]),[failure])

    def test_retirement_alone_does_not_publish_terminal_or_resource_return(self):
        guard=self.guard();guard.record_fault(actor(self.io.state))
        self.assertIsNone(guard.receipt['terminal']);self.assertFalse(guard.receipt['owner_returned'])
        self.io.rows['dmesg']='old\nanchor\n'+self.line()
        with patch.object(guard,'snapshot',return_value=self.io.baseline):
            with self.assertRaisesRegex(AssertionError,'terminal ownership'):guard.verify_after()


class FaultAdmissionExitTests(unittest.TestCase):
    def test_standalone_cli_resolves_its_modules_without_pythonpath_before_device_io(self):
        environment=dict(os.environ)
        environment.pop('PYTHONPATH',None)
        with tempfile.TemporaryDirectory(prefix='pen-fault-cli-') as temporary:
            root=Path(temporary)
            script=Path(trial.__file__).resolve()
            done=subprocess.run([sys.executable,'-B',str(script),'--serial',SERIAL,'--device-profile','y02',
                '--gpu-actions','--diagnostic-stock-gpu','--gpu-fault-actions',
                '--kernel-fault-tool',str(root/'absent-tool'),'--archive',str(root/'absent.amr'),
                '--fixture-directory',str(root),'--output',str(root/'output')],
                env=environment,cwd=root,capture_output=True,text=True,timeout=10)
            self.assertNotEqual(done.returncode,0)
            self.assertIn('FileNotFoundError',done.stderr)
            self.assertIn('package-receipt.json',done.stderr)
            self.assertNotIn('ModuleNotFoundError',done.stderr)
            self.assertFalse((root/'output').exists())

    def options(self,**changes):
        return SimpleNamespace(**dict(dict(serial=SERIAL,device_profile='y02',diagnostic_stock_gpu=True,
            gpu_fault_actions=True,gpu_actions=True,kernel_fault_tool=Path('/tool'),fixture_directory=Path('/fixture'),
            native_stock_gpu=False,stock_gpu_owner=None,retained_gpu_ownership=None,remote_media_host=None,
            native_stock_power_rounds=0,native_stock_home_rounds=0),**changes))

    def test_closed_scope_does_not_widen_normal_or_y07_admission(self):
        self.assertEqual(admission.scope(self.options()),'diagnostic-fault')
        self.assertEqual(admission.scope(self.options(serial='MEB0400008900794',device_profile='x7-landscape')),'diagnostic-fault')
        for changes in ({'native_stock_gpu':True},{'gpu_actions':False},{'gpu_fault_actions':False},
                        {'kernel_fault_tool':None},{'media_actions':True},{'gpu_kernel_reset_actions':True},
                        {'native_stock_power_rounds':1},{'retained_gpu_ownership':Path('/foreign')},
                        {'serial':'7G12000010905426','device_profile':'y07'}):
            with self.subTest(changes=changes),self.assertRaises(AssertionError):admission.scope(self.options(**changes))

    def test_cli_missing_tool_or_mixed_normal_stops_before_any_device_io(self):
        flags=['trial','--serial',SERIAL,'--device-profile','y02','--gpu-actions','--diagnostic-stock-gpu',
               '--gpu-fault-actions','--archive','/absent','--fixture-directory','/fixture','--output','/unused']
        for more in ([],['--kernel-fault-tool','/absent','--native-stock-gpu']):
            with self.subTest(flags=more),patch.object(sys,'argv',flags+more), \
                 patch.object(subprocess,'check_output',side_effect=AssertionError('No device IO')) as device:
                with self.assertRaises(AssertionError):trial.main()
                device.assert_not_called()

    def log(self,requested=False,**changes):
        status=dict(reason='host_stop' if requested else 'crash',code=143 if requested else 93,
                    shutdown='orderly' if requested else 'not_requested',session='a'*32,browserMode='native')
        status.update(changes)
        return 'Pen generation completed: session='+status['session']+' generation=1 browser_code=0 result='+str(status['code'])+' presented=1 released=1\nPen exit receipt: '+json.dumps(status)+'\n'

    def test_exit_code_is_not_enough_without_presented_release_and_truthful_stop(self):
        owner=dict(generation='1')
        for requested in (False,True):
            self.assertEqual(verify_exit(self.log(requested),'a'*32,owner,requested)['code'],143 if requested else 93)
            for changes in ({'code':124},{'shutdown':'timeout'},{'shutdown':'already_exited'},
                            {'session':'b'*32},{'browserMode':'rotate90'}):
                with self.subTest(requested=requested,changes=changes),self.assertRaises(AssertionError):
                    verify_exit(self.log(requested,**changes),'a'*32,owner,requested)
            log=self.log(requested)
            for changed in (log.replace('released=1','released=0'),log.replace('presented=1','presented=0'),
                            log.replace('generation=1','generation=2'),log+log,log+self.log(requested,session='b'*32),log+'retrying CPU once\n'):
                with self.assertRaises(AssertionError):verify_exit(changed,'a'*32,owner,requested)

    def test_actual_runner_finally_preserves_pending_fault_without_home_stop_or_uninstall(self):
        tree=ast.parse(Path(trial.__file__).read_text())
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        cleanup=next(n.finalbody for n in main.body if isinstance(n,ast.Try) and n.finalbody)
        module=ast.Module(body=[ast.Try(body=[ast.Pass()],handlers=[],orelse=[],finalbody=cleanup)],type_ignores=[])
        executable=compile(ast.fix_missing_locations(module),trial.__file__,'exec')
        for pending in (dict(diagnostic_gpu_fault=dict(automatic_teardown_pending=True)),
                        dict(diagnostic_gpu_fault=dict(shutdown_pending=True)),
                        dict(fault_actor_call=dict(launched=True,returned=True,exit_code=1,
                            result=dict(attempted=True,success=False,control_fds_closed=True,retirement_observed=True))),
                        dict(fault_actor_call=dict(launched=True,returned=False,result=None))):
            with self.subTest(pending=pending),tempfile.TemporaryDirectory() as temporary:
                from unittest.mock import Mock
                evidence=dict(outcome='failed',**pending)
                shell=Mock(side_effect=AssertionError('No competing device mutation'))
                stop=Mock(side_effect=AssertionError('No competing stop'))
                adb=Mock()
                namespace=dict(off_start=None,remote_sender=None,fixture_server=None,device_fixture=None,
                    args=SimpleNamespace(gpu_fault_actions=True,browser_pm_mode=None,output=Path(temporary)),evidence=evidence,
                    forwarded=True,adb=adb,shell=shell,owned_stop=stop,json=json,
                    fault_cleanup_pending=trial.fault_cleanup_pending)
                with self.assertRaisesRegex(RuntimeError,'unproven'):exec(executable,namespace)
                shell.assert_not_called();stop.assert_not_called()
                adb.assert_called_once_with('forward','--remove','tcp:19381')
                saved=json.loads((Path(temporary)/'receipt.json').read_text())
                self.assertTrue(saved['cleanup_deferred']);self.assertFalse(saved['restored'])


class FaultArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        supplied=os.environ.get('PEN_DIAGNOSTIC_BROWSER_AMR')
        if not supplied:
            raise unittest.SkipTest('Set PEN_DIAGNOSTIC_BROWSER_AMR to a current-app diagnostic AMR; no retired fallback')
        cls.archive=Path(supplied)
        cls.receipt=json.loads((cls.archive.parent/'package-receipt.json').read_text())

    def owner_bytes(self):
        with zipfile.ZipFile(self.archive) as package:
            return (package.read(admission.PREFIX+admission.OWNER_BUILD),
                    package.read(admission.PREFIX+'libexec/pen-gpu-owner'))

    def test_actual_archive_payloads_and_gpu_capsule_verify_without_device_io(self):
        live=inputs.PROJECT
        with historical_owner_context(*self.owner_bytes()):
            result=admission.verify_archive(self.archive,self.receipt)
        self.assertEqual(inputs.PROJECT,live)
        self.assertTrue(result['all_runtime_payloads_verified']);self.assertFalse(result['hardware_admitted'])

    def test_live_current_sources_reject_the_actual_old_diagnostic_archive(self):
        self.assertEqual(inputs.PROJECT,Path(__file__).resolve().parents[2])
        build=sealed_owner_build(*self.owner_bytes())
        name='chromium/runtime/pen-gpu-owner.cc'
        self.assertNotEqual(inputs.sha(inputs.PROJECT/name),build['sources'][name])
        with self.assertRaisesRegex(AssertionError,
                'Diagnostic owner compiled source/build provenance changed: '+name):
            admission.verify_archive(self.archive,self.receipt)

    def test_archive_compiled_source_tampering_fails_and_context_restores_live_project(self):
        live=inputs.PROJECT
        with historical_owner_context(*self.owner_bytes()) as source:
            with tempfile.TemporaryDirectory(prefix='pen-diagnostic-archive-source-') as temporary:
                changed=Path(temporary)/'project'
                shutil.copytree(source,changed,copy_function=shutil.copyfile)
                path=changed/'chromium/runtime/pen-gpu-owner.cc'
                path.write_bytes(path.read_bytes()+b'\n')
                with patch.object(inputs,'PROJECT',changed):
                    with self.assertRaisesRegex(AssertionError,
                            'Diagnostic owner compiled source/build provenance changed: chromium/runtime/pen-gpu-owner.cc'):
                        admission.verify_archive(self.archive,self.receipt)
            self.assertEqual(inputs.PROJECT,source)
        self.assertEqual(inputs.PROJECT,live)

    def test_unsealed_archive_owner_cannot_enter_historical_context(self):
        raw,binary=self.owner_bytes();live=inputs.PROJECT
        for receipt,owner in ((raw+b'\n',binary),(raw,binary+b'changed')):
            with self.subTest(receipt_changed=receipt!=raw), \
                 self.assertRaisesRegex(AssertionError,'Malformed sealed owner fixture'):
                with historical_owner_context(receipt,owner):
                    self.fail('Unsealed bytes entered historical context')
            self.assertEqual(inputs.PROJECT,live)

    def test_metadata_cannot_promote_normal_or_unbounded_packages(self):
        # A stale live CPP must not make weakened receipt gates look correct.
        with historical_owner_context(*self.owner_bytes()):
            for key,value in (('diagnostic_gpu',False),('gpu_kernel_policy','stock-owned-development-v1'),
                              ('gpu_mode','off'),('diagnostic_timeout_seconds',True),
                              ('capture_policy','system-ask'),('archive_sha256','0'*64)):
                with self.subTest(field=key),self.assertRaises(AssertionError):
                    admission.verify_archive(self.archive,dict(self.receipt,**{key:value}))


class FaultCheckerDevice(KernelDevice):
    def __init__(self,output,geometry,bad=None,controlled=False):
        super().__init__(output,geometry)
        self.url='http://127.0.0.1:49153/rotation-seat.html?gpu=1'
        self.bad,self.controlled,self.ended=bad,controlled,False
        self.requests,self.stops=0,0
        self.stop_polls=0
        self.guard.record_fault=lambda value:validate_result(value,self.journal,SERIAL)
        self.guard.capture_terminal=self.terminal
        if bad=='monitor-rpc':
            self.guard.journal=lambda:dict(self.journal,phase='removing' if self.requests else 'ready')

    def client(self,target):
        device=self;base=super().client(target)
        class Client:
            def call(self,method,params):
                if method=='Page.navigate':device.url=params['url'];return {}
                return base.call(method,params)
            def close(self):pass
        return Client()

    def page(self):
        value=super().page()
        if self.bad=='software':value['renderer']='softpipe'
        return value

    def inject_fault(self,*args):
        self.requests+=1
        value=actor(self.journal)
        if self.bad=='unretired':value['status']=2
        if self.bad=='write':raise subprocess.TimeoutExpired(['actor'],30)
        self.ended=not self.controlled and self.bad!='delayed-auto'
        return value

    def stop(self):
        self.stops+=1;self.ended=True

    def stopped(self,timeout=None):
        if self.requests and self.bad=='delayed-auto':
            self.stop_polls+=1
            if self.stop_polls>=60:self.ended=True
        return self.ended

    def terminal(self):
        if self.bad=='retained':raise AssertionError('Retained native owner')
        self.guard.receipt['terminal']=dict(self.journal,phase='complete',uncertain='0',operation='-1')

    def shell(self,command):
        if self.requests and self.bad=='monitor-rpc' and command.startswith('cat /proc/'):
            raise subprocess.TimeoutExpired(['monitor'],5)
        if command.endswith('/chromium.log'):
            factory=FaultAdmissionExitTests()
            return factory.log(self.controlled,**({'shutdown':'timeout'} if self.bad=='shutdown' else {}))
        if command.endswith('/browser-session') and self.bad=='replacement':return 'b'*32
        if command=='cat /proc/44/stat 2>/dev/null || true':
            return '' if self.bad=='delayed-auto' else '44 (weston) S '+'0 '*18+'55'
        return super().shell(command)

    def capture(self,label):
        super().capture(label)
        if self.bad=='freeze-after-capture':self.frozen_frame=self.frames


class ActualFaultCheckerTests(unittest.TestCase):
    def run_checker(self,device,evidence):
        current=dict(mode='native',width=device.geometry.width,height=device.geometry.height,
                     rotation=device.geometry.rotation,crop=device.geometry.crop,session='a'*32,owner=device.owner)
        with patch.object(checks,'Client',side_effect=device.client),patch.object(checks,'get_json',side_effect=device.get_json), \
             patch.object(checks,'run_actor',side_effect=device.inject_fault),patch.object(checks.time,'monotonic',side_effect=device.clock), \
             patch.object(checks.time,'sleep'):
            checks.run_fault_checks('endpoint',device.shell,device.inject,current,evidence,device.capture,
                device.scope,device.guard,SERIAL,'/actor',device.output,device.stop,device.stopped)

    def test_actual_checker_requires_real_prefault_pixels_and_terminal_for_both_shutdown_paths(self):
        for controlled in (False,True):
            for geometry in (ProfileGeometry(),ProfileGeometry(936,280,270,(0,280,0,936))):
                with self.subTest(controlled=controlled,width=geometry.width),tempfile.TemporaryDirectory() as temporary:
                    device=FaultCheckerDevice(Path(temporary),geometry,controlled=controlled);evidence={}
                    self.run_checker(device,evidence)
                    result=evidence['diagnostic_gpu_fault']
                    self.assertTrue(result['verified']);self.assertFalse(result['recovery_accepted'])
                    self.assertEqual(device.requests,1);self.assertEqual(device.stops,int(controlled))

    def test_actual_checker_rejects_software_unretired_unknown_and_bad_shutdown_without_retries(self):
        for bad in ('software','unretired','write','retained','replacement','shutdown','freeze-after-capture'):
            with self.subTest(bad=bad),tempfile.TemporaryDirectory() as temporary:
                device=FaultCheckerDevice(Path(temporary),ProfileGeometry(),bad,controlled=bad=='shutdown');evidence={}
                with self.assertRaises((AssertionError,subprocess.SubprocessError)):
                    self.run_checker(device,evidence)
                self.assertFalse(evidence['diagnostic_gpu_fault']['verified'])
                self.assertLessEqual(device.requests,1)
                if bad in ('software','freeze-after-capture'):self.assertEqual(device.requests,0)

    def test_started_automatic_teardown_is_not_interrupted_by_a_competing_stop(self):
        with tempfile.TemporaryDirectory() as temporary:
            device=FaultCheckerDevice(Path(temporary),ProfileGeometry(),bad='delayed-auto');evidence={}
            self.run_checker(device,evidence)
            self.assertTrue(evidence['diagnostic_gpu_fault']['verified'])
            self.assertFalse(evidence['diagnostic_gpu_fault']['requested_controlled_stop'])
            self.assertEqual(device.stops,0)

    def test_monitor_error_after_teardown_observation_still_defers_runner_cleanup(self):
        with tempfile.TemporaryDirectory() as temporary:
            device=FaultCheckerDevice(Path(temporary),ProfileGeometry(),bad='monitor-rpc',controlled=True);evidence={}
            with self.assertRaises(subprocess.TimeoutExpired):self.run_checker(device,evidence)
            self.assertTrue(trial.fault_cleanup_pending(evidence))
            self.assertTrue(evidence['diagnostic_gpu_fault']['shutdown_pending'])
            self.assertEqual(device.stops,0)


if __name__=='__main__':unittest.main()

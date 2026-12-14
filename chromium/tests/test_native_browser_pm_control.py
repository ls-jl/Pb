# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real controller/policy; only the explicit remote shell IO is simulated."""
import base64
import copy
import hashlib
from itertools import count
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import native_browser_pm_control as control
from remote_shell import checked_shell


def encoded(value):
    return base64.b64encode(value).decode()


def stamp(pid, parent, group, birth, state='S'):
    return f'{pid} (fixture with spaces) {state} {parent} {group} '+ '0 '*16+str(birth)+'\n'


class ShellFixture:
    runtime = '/bundle/runtime'
    work = '/data/browser'
    session = 'a'*32
    boot = '12345678-1234-1234-1234-123456789abc'
    serial = 'MEB0400008900794'

    def __init__(self, mode='devices'):
        self.mode = mode
        self.calls = []
        self.go_count = self.request_count = 0
        self.done = self.armed = False
        self.lost_go = self.lost_request = self.lost_reads = False
        self.join = True
        self.failure = self.cancel = False
        self.fast_failure = False
        self.fast_failure_process = None
        self.refuse_go = False
        self.tamper = None
        self.before_log = b'previous generation log\n'
        self.private = {}
        self.owner = dict(version='1', boot=self.boot, session=self.session, generation='2',
            pid='102', birth='1002', trial='c'*16, phase='ready', operation='-1',
            borrowed='0', uncertain='0', reason='stock-admitted')
        self.hashes = {}
        for i, (name, pin) in enumerate(control.pins().items()):
            self.owner['module'+str(i)] = f"{pin['sha256']}:9:{31+i}:{pin['note_sha256']}"
            self.hashes[self.runtime+'/gpu/modules/5.10.160/'+name] = pin['sha256']
            self.hashes['/sys/module/'+name[:-3]+'/notes/.note.gnu.build-id'] = pin['note_sha256']
        self.hashes[self.runtime+'/'+control.SOURCE_MANIFEST] = control.source_pins()['manifest_sha256']
        stock = dict(kind=control.STOCK_POLICY, modules=control.pins(),
            source_delivery=dict(control.source_pins(), path=control.SOURCE_MANIFEST),
            hardware_fault_paths_accepted=False, public_release_accepted=False)
        binary = b'fixture ELF: independently validated by packaging'
        receipt = json.dumps(dict(sha256=hashlib.sha256(binary).hexdigest()), indent=4).encode()+b'\n'
        descriptor = dict(protocol='pm-child-v1', path='libexec/pm-device-test',
            receipt_path=control.PM_RECEIPT, receipt_sha256=hashlib.sha256(receipt).hexdigest(),
            binary_sha256=hashlib.sha256(binary).hexdigest())
        manifest = dict(kind='private_experimental_runtime', release_accepted=False,
            engine='pen_browser', distribution_variant='gpu-private', platform=dict(available='cooperative'),
            gpu_kernel_policy=control.STOCK_POLICY, gpu_owner_protocol='native-v1',
            stock_gpu_inputs=stock, browser_pm_diagnostic=descriptor)
        self.raw = {
            self.runtime+'/runtime-manifest.json': json.dumps(manifest).encode(),
            self.runtime+'/'+control.PM_RECEIPT: receipt,
            self.runtime+'/browser-pm-protocol': b'pm-child-v1\n',
            self.runtime+'/gpu-owner-protocol': b'native-v1\n',
            self.runtime+'/gpu-kernel-policy': (control.STOCK_POLICY+'\n').encode(),
            self.runtime+'/runtime-capabilities': b'gpu-private\n',
            '/proc/sys/kernel/random/boot_id': (self.boot+'\n').encode(),
            '/sys/firmware/devicetree/base/compatible': b'rockchip,rk3562-orange-v10\0rockchip,rk3562\0',
            '/sys/firmware/devicetree/base/gpu@ff320000/status': b'disabled\0',
            '/proc/cmdline': b'androidboot.slot_suffix=_a\n',
            '/sys/power/pm_test': b'[none] core processors platform devices freezer\n',
            '/sys/power/pm_print_times': b'0\n',
            control.DEVICE+'/power/control': b'auto\n',
            '/sys/power/state': b'freeze mem\n',
            '/sys/power/mem_sleep': b's2idle [deep]\n',
            '/sys/power/suspend_stats/success': b'4\n',
            '/sys/power/suspend_stats/fail': b'0\n',
            '/sys/class/rtc/rtc0/name': b'rk808-rtc rk808-rtc\n',
            '/sys/class/rtc/rtc0/device/power/wakeup': b'enabled\n',
            '/sys/class/rtc/rtc0/wakealarm': b'\n',
            '/proc/driver/rtc': b'alrm_time\t: 00:00:00\nalrm_date\t: 2000-01-01\nalarm_IRQ\t: no\nalrm_pending\t: no\n',
        }
        self.hashes[self.runtime+'/libexec/pm-device-test'] = descriptor['binary_sha256']
        self.hashes['/dev/block/by-name/boot_a'] = control.targets()[self.serial]['boot']
        self.publish_owner()

    def publish_owner(self):
        self.private[self.work+'/gpu-owner-state'] = ('[owner]\n'+''.join(k+'='+v+'\n' for k,v in self.owner.items())).encode()
        self.private[self.work+'/gpu-owner-ready'] = '\n'.join((self.session, '2', '102', 'gpu')).encode()
        self.private[self.work+'/browser-session'] = self.session.encode()

    def identity(self):
        return dict(runtime_root=self.runtime, browser_work=self.work, session=self.session,
            generation='2', owner_pid='102', owner_birth='1002', boot=self.boot, trial='c'*16,
            module_inode='33', pm_mode=self.mode, supervisor_pid='101', supervisor_birth='1001',
            operation_dir=self.op, actor_pid='103', actor_birth='1003', control_device='10', control_inode='70')

    def create_actor(self):
        if self.fast_failure:
            self.done=True
            return
        self.identity_fields = self.identity()
        if self.tamper:self.identity_fields[self.tamper] = 'stale'
        self.identity_raw = ''.join(k+'='+v+'\n' for k,v in self.identity_fields.items()).encode()
        self.private[self.op+'/pm-device-test-ready'] = self.identity_raw+b'phase=ready\n'
        self.private[self.op+'/pm-original-ready'] = self.identity_raw+b'originals=committed\n'
        for name,path in control.ORIGINALS.items():self.private[self.op+'/'+name] = self.raw[path]
        if self.mode == 'deep':
            self.private[self.op+'/mem-sleep.original'] = self.raw['/sys/power/mem_sleep']
            self.private[self.op+'/rtc-original.json'] = b'{"at":946684800,"enabled":false,"pending":false}\n'
        if self.cancel:self.complete()

    def complete(self):
        self.done = True
        phase = b'not-run' if self.cancel else b'complete'
        success = not (self.cancel or self.failure)
        bits = '1' if success else '0'
        self.private[self.op+'/pm-device-test-result'] = self.identity_raw+b'phase='+phase+b'\n'+(
            f'PM_DEVICE_TEST attempted={bits} kernel_returned={bits} restored={bits} probe_returned={bits}\n').encode()
        self.private[self.op+'/pm-device-test-ready'] = self.identity_raw+b'phase='+phase+b'\n'
        if self.mode == 'deep':
            self.private[self.op+'/pm-device-preflight-result'] = self.identity_raw+b'RTC_PREFLIGHT fired=1 restored=1\n'
            deep = {k:self.identity_fields[k] for k in control.DEEP_IDENTITY}
            deep.update(attempted=True, kernel_returned=True, restored=True, rtc_fired=True, suspended_ns=3_000_000_000)
            self.private[self.op+'/pm-device-deep-result.json'] = json.dumps(deep).encode()+b'\n'

    def log(self):
        if not self.armed:return self.before_log
        birth='0' if self.fast_failure else '1003'
        prefix = f'Pen PM child: session={self.session} generation=2 operation={self.operation} mode={self.mode} actor=103 birth={birth} '
        raw = self.before_log+(prefix+'phase=spawned code=-1 joined=0 wait_unproven=0\n').encode()
        if self.fast_failure:raw+=(prefix+'phase=failed-actor-identity code=-1 joined=0 wait_unproven=0\n').encode()
        if self.done and self.join:
            code = 6 if self.fast_failure else 1 if self.cancel or self.failure else 0
            raw += (prefix+f'phase=joined code={code} joined=1 wait_unproven=0\n').encode()
        return raw

    def kernel(self):
        before = 'kernel baseline\n'
        if not self.done or self.cancel or self.failure or self.fast_failure:return before.encode()
        prefix = 'pen-mali-'+self.owner['trial']+' ff320000.gpu: '
        callbacks = [prefix+'calling kbase_device_suspend+0x1/0x2 [bifrost_kbase] @ 1, parent: platform',
            prefix+'kbase_device_suspend+0x1/0x2 [bifrost_kbase] returned 0 after 2 usecs',
            prefix+'calling kbase_device_resume+0x1/0x2 [bifrost_kbase] @ 1, parent: platform',
            prefix+'kbase_device_resume+0x1/0x2 [bifrost_kbase] returned 0 after 2 usecs']
        lines = (['PM: suspend debug: Waiting for 5 seconds.']+callbacks if self.mode == 'devices' else
            ['PM: suspend entry (deep)', *callbacks[:2], 'Disabling non-boot CPUs ...',
             'Enabling non-boot CPUs ...', *callbacks[2:], 'PM: suspend exit'])
        return (before+'\n'.join(lines)+'\n').encode()

    def __call__(self, command, timeout=None):
        args = shlex.split(command.splitlines()[0])[2:]
        kind, *values = args
        self.calls.append((kind, values, command))
        if kind == 'request':
            self.request_count += 1
            self.operation = values[1];self.op = self.work+'/pm-'+self.operation
            self.private[self.work+'/browser-pm.request'] = base64.b64decode(values[2])
            self.armed = True;self.create_actor()
            if self.lost_request:raise subprocess.TimeoutExpired('fixture request transport', 1)
            return 'REQUESTED\n'
        if kind == 'go':
            self.go_count += 1
            if self.refuse_go:raise subprocess.CalledProcessError(1, 'fixture FIFO authentication failed')
            self.complete()
            if self.lost_go:raise subprocess.TimeoutExpired('fixture go transport', 1)
            return 'GO_WRITTEN\n'
        if self.armed and self.lost_reads and (self.lost_reads is True or self.done):
            raise ConnectionError('fixture USB unavailable')
        if kind == 'read':
            path, = values
            if path == '/sys/power/suspend_stats/success' and self.done and self.mode == 'deep':return encoded(b'5\n')
            return encoded(self.raw[path])
        if kind == 'private':
            path, = values
            data = self.log() if path == self.work+'/chromium.log' else self.private.get(path, self.raw.get(path))
            return 'ABSENT\n' if data is None else '0:600:1:10:80\n'+encoded(data)
        if kind == 'directory':return '0:700:10:60\n'
        if kind == 'hash':return self.hashes[values[0]]
        if kind == 'scalar':
            return {'uid':'0', 'machine':'aarch64', 'kernel':'5.10.160'}[values[0]]
        if kind == 'module':return '9:'+str(31+list(control.pins()).index(values[0]+'.ko'))
        if kind == 'link':
            path, = values
            if path.endswith('/driver/module'):return '/sys/module/bifrost_kbase'
            return self.runtime+{'101':'/browser-supervisor', '102':'/libexec/pen-gpu-owner', '103':'/libexec/pm-device-test'}[path.split('/')[2]]
        if kind == 'process':
            pid, = values
            if pid == '101':return encoded(stamp(101, 1, 101, 1001).encode())
            if pid == '102':return encoded(stamp(102, 101, 102, 1002).encode())
            if self.fast_failure:
                return ('ABSENT\n' if self.fast_failure_process is None else
                    encoded(stamp(103,**self.fast_failure_process).encode()))
            return encoded(stamp(103, 101, 103, 1003, 'Z' if self.done else 'S').encode())
        if kind == 'dmesg':return encoded(self.kernel())
        if kind == 'binding':return 'pen-mali-'+self.owner['trial']
        if kind == 'node':return 'CHAR\n'
        raise AssertionError('Unexpected shell IO: '+command)


class BrowserPmControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name)
        self.evidence = {}
        self.limit = patch.object(control, 'OBSERVATION_SECONDS', .2)
        self.limit.start();self.addCleanup(self.limit.stop)
        self.clock = patch.object(control.time, 'monotonic', side_effect=count(0, .01))
        self.clock.start();self.addCleanup(self.clock.stop)
        self.sleep = patch.object(control.time, 'sleep')
        self.sleep.start();self.addCleanup(self.sleep.stop)

    def run_actor(self, shell):
        return control.run_actor(shell, shell.runtime, shell.work, shell.owner,
            shell.session, shell.mode, shell.serial, self.output, self.evidence)

    def test_devices_real_policy_and_one_atomic_request_one_authenticated_go(self):
        shell = ShellFixture();result = self.run_actor(shell)
        self.assertTrue(result['verified'])
        self.assertFalse(control.pending(self.evidence))
        self.assertEqual((shell.request_count, shell.go_count), (1, 1))
        self.assertFalse(result['hardware_accepted'])
        request = next(command for kind,_,command in shell.calls if kind == 'request')
        go = next(command for kind,_,command in shell.calls if kind == 'go')
        for fragment in ('umask 077', 'chmod 0600', 'mkdir ', 'ln -T '):self.assertIn(fragment, request)
        for fragment in ('/proc/$$/fd/3', '/proc/$$/fd/4', 'control', "printf 'go\\n'"):
            self.assertIn(fragment, go)
        for forbidden in ('kill ', 'am start', 'input ', 'rmmod', 'insmod', 'pm-device-test --'):
            self.assertFalse(any(forbidden in command for _,_,command in shell.calls))

    def test_stale_ready_and_original_identity_fail_before_go_and_remain_pending(self):
        for key in control.IDENTITY:
            with self.subTest(key=key), tempfile.TemporaryDirectory() as output:
                self.output = Path(output);self.evidence = {}
                shell = ShellFixture();shell.tamper = key
                with self.assertRaises(control.BrowserPmError):self.run_actor(shell)
                self.assertEqual(shell.go_count, 0)
                self.assertTrue(control.pending(self.evidence))

    def test_transport_loss_after_go_never_replays_and_reentry_observes_same_operation(self):
        shell = ShellFixture();shell.lost_go = True
        self.assertTrue(self.run_actor(shell)['verified'])
        self.assertEqual(shell.go_count, 1)
        self.assertTrue(self.run_actor(shell)['verified'])
        self.assertEqual((shell.request_count, shell.go_count), (1, 1))

    def test_lost_usb_returns_pending_without_failure_capture_then_read_only_resume(self):
        shell = ShellFixture();shell.lost_reads = 'after-go'
        with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
        row = self.evidence['browser_pm_operation']
        self.assertTrue(row['pending']);self.assertTrue(row['go_attempted'])
        self.assertFalse(any(kind == 'dmesg' for kind,_,_ in shell.calls[shell.calls.index(next(c for c in shell.calls if c[0]=='request'))+1:]))
        operation = row['operation'];shell.lost_reads = False
        self.assertTrue(self.run_actor(shell)['verified'])
        self.assertEqual(self.evidence['browser_pm_operation']['operation'], operation)
        self.assertEqual((shell.request_count, shell.go_count), (1, 1))

    def test_uncertain_request_ack_is_not_republished(self):
        shell = ShellFixture();shell.lost_request = True
        self.assertTrue(self.run_actor(shell)['verified'])
        self.assertEqual((shell.request_count, shell.go_count), (1, 1))
        self.assertFalse(self.evidence['browser_pm_operation']['request_acknowledged'])

    def test_reentry_after_disconnect_before_go_has_no_mutation_authority(self):
        for lost_ack in (False, True):
            with self.subTest(lost_ack=lost_ack), tempfile.TemporaryDirectory() as output:
                self.output=Path(output);self.evidence={};shell=ShellFixture()
                shell.lost_reads=True;shell.lost_request=lost_ack
                with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
                row=self.evidence['browser_pm_operation'];operation=row['operation']
                self.assertFalse(row['go_attempted'])
                before=len(shell.calls);shell.lost_reads=False
                with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
                self.assertEqual((shell.request_count,shell.go_count),(1,0))
                self.assertTrue(all(kind not in ('request','go') for kind,_,_ in shell.calls[before:]))
                self.assertEqual(row['operation'],operation)
                self.assertEqual(row['mutation_authority'],'initial-call-only')
                self.assertTrue(control.pending(self.evidence))
                self.assertNotIn('after',row)

    def test_reentry_does_not_issue_previously_unattempted_request(self):
        shell=ShellFixture()
        with patch.object(control,'save',side_effect=OSError('fixture host evidence disk unavailable')):
            with self.assertRaises(OSError):self.run_actor(shell)
        row=self.evidence['browser_pm_operation']
        self.assertFalse(row['request_attempted'])
        before=len(shell.calls)
        with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
        self.assertEqual((shell.request_count,shell.go_count),(0,0))
        self.assertTrue(all(kind not in ('request','go') for kind,_,_ in shell.calls[before:]))
        self.assertTrue(control.pending(self.evidence))

    def test_unknown_birth_fast_failure_clears_pending_only_after_actual_join(self):
        shell=ShellFixture();shell.fast_failure=True;shell.join=False
        with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
        self.assertTrue(control.pending(self.evidence))
        self.assertEqual(shell.go_count,0)
        shell.join=True
        with self.assertRaises(control.BrowserPmFailed):self.run_actor(shell)
        row=self.evidence['browser_pm_operation']
        self.assertFalse(control.pending(self.evidence))
        self.assertEqual(row['actor'],dict(pid='103',birth='0'))
        self.assertTrue(row['actor_exited'] and row['supervisor_joined'])
        self.assertEqual(row['join_code'],6)
        self.assertFalse(row['verified'])
        self.assertEqual(shell.go_count,0)
        self.assertNotIn('identity',row)

    def test_unknown_birth_reused_pid_requires_observed_original_birth_then_join(self):
        shell=ShellFixture();shell.fast_failure=True;shell.join=False
        shell.fast_failure_process=dict(parent=101,group=103,birth=1003,state='Z')
        with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
        self.assertEqual(self.evidence['browser_pm_operation']['unknown_birth_observed'],'1003')
        shell.join=True
        with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
        self.assertTrue(control.pending(self.evidence))
        shell.fast_failure_process=dict(parent=999,group=103,birth=2003,state='S')
        with self.assertRaises(control.BrowserPmFailed):self.run_actor(shell)
        self.assertFalse(control.pending(self.evidence))
        self.assertEqual(shell.go_count,0)

    def test_fifo_authentication_failure_never_retries_go(self):
        shell = ShellFixture();shell.refuse_go = True
        with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
        with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
        self.assertEqual(shell.go_count, 1)
        self.assertTrue(control.pending(self.evidence))
        self.assertNotIn('after', self.evidence['browser_pm_operation'])

    def test_original_commit_and_settings_mismatch_prevent_go(self):
        for fault in ('commit', 'original'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as output:
                self.output=Path(output);self.evidence={};shell=ShellFixture()
                create=shell.create_actor
                def tampered():
                    create()
                    name='pm-original-ready' if fault=='commit' else 'pm-test.original'
                    shell.private[shell.op+'/'+name] += b'changed\n'
                shell.create_actor=tampered
                with self.assertRaises(control.BrowserPmError):self.run_actor(shell)
                self.assertEqual(shell.go_count, 0)
                self.assertTrue(control.pending(self.evidence))

    def test_forged_result_does_not_hide_actual_return_or_pass_qualification(self):
        shell=ShellFixture();complete=shell.complete
        def stale():
            complete();name=shell.op+'/pm-device-test-result'
            shell.private[name]=shell.private[name].replace(b'actor_birth=1003\n', b'actor_birth=9999\n')
        shell.complete=stale
        with self.assertRaises(control.BrowserPmFailed):self.run_actor(shell)
        self.assertFalse(control.pending(self.evidence))
        self.assertIn('after', self.evidence['browser_pm_operation'])

    def test_failed_result_without_join_still_prohibits_failure_capture(self):
        shell=ShellFixture();shell.failure=True;shell.join=False
        with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
        self.assertTrue(control.pending(self.evidence))
        self.assertNotIn('after', self.evidence['browser_pm_operation'])
        self.assertEqual(sum(kind=='dmesg' for kind,_,_ in shell.calls), 1)
        shell.join=True
        with self.assertRaises(control.BrowserPmFailed):self.run_actor(shell)
        self.assertFalse(control.pending(self.evidence))

    def test_stale_join_is_not_return_proof(self):
        shell=ShellFixture();original_log=shell.log
        def stale_log():
            data=original_log()
            if shell.done:data=data.replace(b'birth=1003 phase=joined',b'birth=7777 phase=joined')
            return data
        shell.log=stale_log
        with self.assertRaises(control.BrowserPmError):self.run_actor(shell)
        self.assertTrue(control.pending(self.evidence))

    def test_returned_pm_still_fails_on_settings_change_or_new_kernel_warning(self):
        for fault in ('settings', 'warning'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as output:
                self.output=Path(output);self.evidence={};shell=ShellFixture()
                if fault=='settings':
                    complete=shell.complete
                    def changed():
                        complete();shell.raw[control.DEVICE+'/power/control']=b'on\n'
                    shell.complete=changed
                else:
                    kernel=shell.kernel
                    shell.kernel=lambda:kernel()+(b'WARNING: test kernel fault\n' if shell.done else b'')
                with self.assertRaises(control.BrowserPmFailed):self.run_actor(shell)
                self.assertFalse(control.pending(self.evidence))
                self.assertIn('after',self.evidence['browser_pm_operation'])

    def test_preexisting_host_receipt_is_never_rewritten(self):
        receipt=self.output/'receipt.json';receipt.write_bytes(b'immutable main-runner original receipt\n')
        before=receipt.stat().st_mtime_ns
        self.run_actor(ShellFixture())
        self.assertEqual(receipt.read_bytes(),b'immutable main-runner original receipt\n')
        self.assertEqual(receipt.stat().st_mtime_ns,before)

    def test_no_new_generation_or_operation_can_replace_pending_context(self):
        shell=ShellFixture();shell.join=False
        with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
        old=copy.deepcopy(self.evidence['browser_pm_operation'])
        shell.owner['generation']='3'
        with self.assertRaises(control.BrowserPmError):self.run_actor(shell)
        self.assertEqual(self.evidence['browser_pm_operation'], old)
        self.assertEqual(shell.request_count, 1)

    def test_generated_posix_mutation_scripts_parse_without_executing_them(self):
        shell=ShellFixture();self.run_actor(shell)
        for kind,_,command in shell.calls:
            if kind not in ('request','go','private','process'):continue
            parsed=subprocess.run(['sh','-n'],input=command,text=True,capture_output=True)
            self.assertEqual(parsed.returncode, 0, parsed.stderr)

    def test_failed_returned_pm_and_cancel_clear_pending_but_never_claim_success(self):
        for cancel in (False, True):
            with self.subTest(cancel=cancel), tempfile.TemporaryDirectory() as output:
                self.output = Path(output);self.evidence = {}
                shell = ShellFixture();shell.cancel = cancel;shell.failure = not cancel
                with self.assertRaises(control.BrowserPmFailed):self.run_actor(shell)
                self.assertFalse(control.pending(self.evidence))
                self.assertTrue(self.evidence['browser_pm_operation']['supervisor_joined'])
                self.assertEqual(shell.go_count, 0 if cancel else 1)

    def test_result_or_process_exit_without_native_join_is_still_pending(self):
        shell = ShellFixture();shell.join = False
        with self.assertRaises(control.BrowserPmPending):self.run_actor(shell)
        row = self.evidence['browser_pm_operation']
        self.assertTrue(row['actor_exited']);self.assertTrue(control.pending(self.evidence))
        self.assertNotIn('after', row)
        shell.join = True
        self.assertTrue(self.run_actor(shell)['verified'])
        self.assertEqual(shell.go_count, 1)

    def test_deep_uses_existing_kernel_rtc_clock_evidence_and_preserves_raw_originals(self):
        shell = ShellFixture('deep');result = self.run_actor(shell)
        self.assertTrue(result['kernel_evidence']['physical_sleep_observed'])
        original = self.output/(result['operation']+'-rtc-original.json')
        raw, before = original.read_bytes(), original.stat().st_mtime_ns
        self.run_actor(shell)
        self.assertEqual(original.read_bytes(), raw)
        self.assertEqual(original.stat().st_mtime_ns, before)
        self.assertEqual(shell.request_count, 1)

    def test_deep_failed_preflight_clock_or_callbacks_cannot_pass(self):
        for fault in ('preflight', 'clock', 'callbacks'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as output:
                self.output = Path(output);self.evidence = {};shell = ShellFixture('deep')
                complete = shell.complete
                def bad():
                    complete()
                    if fault == 'preflight':shell.private[shell.op+'/pm-device-preflight-result'] = shell.identity_raw+b'RTC_PREFLIGHT fired=0 restored=1\n'
                    elif fault == 'clock':
                        path=shell.op+'/pm-device-deep-result.json';row=json.loads(shell.private[path]);row['suspended_ns']=0
                        shell.private[path]=json.dumps(row).encode()+b'\n'
                shell.complete = bad
                if fault == 'callbacks':shell.kernel = lambda: b'kernel baseline\nno bound callbacks\n'
                with self.assertRaises(control.BrowserPmFailed):self.run_actor(shell)
                self.assertFalse(control.pending(self.evidence))

    def test_admission_refuses_wrong_serial_board_owner_and_fault_runtime_without_request(self):
        for fault in ('serial', 'board', 'owner', 'runtime'):
            with self.subTest(fault=fault):
                self.evidence={};shell=ShellFixture()
                if fault == 'serial':shell.serial='7G12000010905426'
                elif fault == 'board':shell.raw['/sys/firmware/devicetree/base/compatible']=b'rockchip,rk3562-y02-v10\0'
                elif fault == 'owner':shell.owner['borrowed']='1';shell.publish_owner()
                else:shell.raw[shell.runtime+'/gpu-kernel-policy']=b'stock-owned-diagnostic-fault-v1\n'
                with self.assertRaises((AssertionError, control.BrowserPmError)):self.run_actor(shell)
                self.assertEqual(shell.request_count, 0)


class RequestScriptTests(unittest.TestCase):
    """Execute the actual generated script against private host files, not tags."""
    def invoke(self, work, *, prefix=''):
        row=dict(work=str(work),operation='b'*32,session='a'*32,owner={'generation':'2'},
            operation_dir=str(work/('pm-'+'b'*32)),mode='devices')
        def shell(command,timeout):
            return subprocess.run(['sh','-c',prefix+command],check=True,capture_output=True,
                text=True,timeout=timeout).stdout
        control.request(control.Remote(shell),row)
        return row

    def test_existing_file_or_symlink_is_never_overwritten(self):
        for kind in ('file','symlink','dangling-symlink','directory'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as temporary:
                work=Path(temporary);work.chmod(0o700);target=work/'browser-pm.request'
                foreign=work/'foreign';foreign.write_bytes(b'foreign original\n');foreign.chmod(0o600)
                if kind=='file':target.write_bytes(b'foreign request\n')
                elif kind=='directory':target.mkdir(mode=0o700)
                else:target.symlink_to(foreign if kind=='symlink' else work/'absent')
                before=target.lstat()
                with self.assertRaises(subprocess.CalledProcessError):self.invoke(work)
                self.assertEqual(target.lstat().st_ino,before.st_ino)
                self.assertEqual(target.lstat().st_mode,before.st_mode)
                self.assertEqual(foreign.read_bytes(),b'foreign original\n')
                if kind=='file':self.assertEqual(target.read_bytes(),b'foreign request\n')
                if kind=='directory':self.assertEqual(list(target.iterdir()),[])

    def test_existing_operation_directory_or_symlink_aborts_before_publication(self):
        for alias in (False,True):
            with self.subTest(alias=alias),tempfile.TemporaryDirectory() as temporary:
                work=Path(temporary);work.chmod(0o700);operation=work/('pm-'+'b'*32)
                if alias:operation.symlink_to(work/'absent')
                else:operation.mkdir(mode=0o700)
                with self.assertRaises(subprocess.CalledProcessError):self.invoke(work)
                self.assertFalse((work/'browser-pm.request').exists())

    def test_publish_race_never_replaces_file_or_follows_directory_symlink(self):
        for alias in (False,True):
            with self.subTest(alias=alias),tempfile.TemporaryDirectory() as temporary:
                work=Path(temporary);work.chmod(0o700);target=work/'browser-pm.request'
                foreign=work/'foreign';foreign.mkdir(mode=0o700)
                injection=('ln -s '+shlex.quote(str(foreign))+' '+shlex.quote(str(target)) if alias else
                    'printf "racing foreign request\\n" > '+shlex.quote(str(target)))
                prefix='chmod() { command chmod "$@"; '+injection+'; }\n'
                with self.assertRaises(subprocess.CalledProcessError):self.invoke(work,prefix=prefix)
                if alias:
                    self.assertTrue(target.is_symlink());self.assertEqual(target.resolve(),foreign)
                    self.assertEqual(list(foreign.iterdir()),[])
                else:self.assertEqual(target.read_bytes(),b'racing foreign request\n')

    def test_success_publishes_one_complete_private_single_link_request(self):
        with tempfile.TemporaryDirectory() as temporary:
            work=Path(temporary);work.chmod(0o700);row=self.invoke(work)
            target=work/'browser-pm.request'
            self.assertEqual(target.read_bytes(),base64.b64decode(row['request']))
            self.assertEqual(target.stat().st_mode&0o7777,0o600)
            self.assertEqual(target.stat().st_nlink,1)
            self.assertTrue(row['request_acknowledged'])


class CleanupControlTests(unittest.TestCase):
    """Actual cleanup script and unlink, with only UID/boot supplied by safe IO."""
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name);self.root.chmod(0o700)
        self.work=self.root/'work';self.work.mkdir(mode=0o700)
        self.runtime=self.root/'runtime';self.runtime.mkdir(mode=0o700)
        self.row,_,_=GoScriptTests().row(str(self.runtime),str(self.work))
        self.row.update(operation='b'*32,session='a'*32,mode='deep',pending=False,
            actor_exited=True,supervisor_joined=True,join_code=0,verified=True,
            mutation_authority='initial-call-only',go_attempted=True,request_attempted=True)
        self.op=Path(self.row['operation_dir']);self.op.mkdir(mode=0o700)
        self.fifo=self.op/'pm-device-control';os.mkfifo(self.fifo,0o600)
        # Pin the original inode so replacement tests cannot accidentally reuse it.
        fd=os.open(self.fifo,os.O_RDWR|os.O_NONBLOCK);self.addCleanup(os.close,fd)
        info=os.fstat(fd)
        self.row['identity'].update(control_device=str(info.st_dev),control_inode=str(info.st_ino))
        committed=(''.join(key+'='+self.row['identity'][key]+'\n' for key in control.IDENTITY)+'originals=committed\n').encode()
        self.records={'pm-original-ready':committed,'pm-device-test-ready':b'original ready bytes\n',
            'pm-device-test-result':b'original failed/success result bytes\n','rtc-original.json':b'original alarm bytes\n'}
        for name,data in self.records.items():
            (self.op/name).write_bytes(data);(self.op/name).chmod(0o600)
        self.calls=[]
        self.uid='0';self.boot=ShellFixture.boot
        self.hook=''

    def shell(self,command,timeout):
        kind,*_=shlex.split(command.splitlines()[0])[2:]
        self.assertEqual(kind,'cleanup-control')
        self.calls.append(command)
        prefix=('cat() { case "$1" in /proc/sys/kernel/random/boot_id) printf "%s\\n" '+
            shlex.quote(self.boot)+';; *) command cat "$@";; esac; }\n'
            'stat() { case "$2" in "%u:%a"|"%u:%a:%h:%d:%i") '
            'command stat "$1" '+shlex.quote(self.uid)+':"${2#*:}" "$3";; '
            '*) command stat "$@";; esac; }\n'+self.hook)
        return checked_shell(prefix+command,lambda wrapped:subprocess.run(['sh','-c',wrapped],
            check=True,capture_output=True,text=True,timeout=timeout).stdout)

    def unchanged_records(self,op=None):
        op=self.op if op is None else op
        for name,data in self.records.items():self.assertEqual((op/name).read_bytes(),data)

    def test_actual_unlink_is_private_fifo_only_and_absence_is_idempotent(self):
        before={key:self.row[key] for key in ('mutation_authority','go_attempted','request_attempted','verified')}
        result=control.cleanup_control(self.shell,self.row)
        self.assertEqual(result['outcome'],'removed')
        self.assertTrue(result['resource_only'])
        self.assertFalse(self.fifo.exists());self.assertTrue(self.op.is_dir())
        self.unchanged_records()
        self.assertEqual(control.cleanup_control(self.shell,self.row)['outcome'],'absent')
        self.assertEqual({key:self.row[key] for key in before},before)
        for command in self.calls:
            self.assertNotIn('rmdir',command);self.assertNotIn('rm -',command)
            self.assertNotIn("printf 'go",command);self.assertNotIn('kill ',command)
            self.assertIn('/proc/$$/fd/4',command)

    def test_pending_unproven_or_missing_identity_refuses_before_shell_io(self):
        for key,value in (('pending',True),('actor_exited',False),('supervisor_joined',False),
                ('identity',None),('identity',{})):
            with self.subTest(key=key,value=value):
                row=copy.deepcopy(self.row);row[key]=value
                with self.assertRaises(control.BrowserPmError):control.cleanup_control(self.shell,row)
                self.assertEqual(self.calls,[])
                self.assertTrue(self.fifo.exists())

    def test_wrong_type_symlink_replaced_inode_mode_or_links_never_unlinked(self):
        for fault in ('regular','symlink','dangling','inode','mode','links','identity','commit','boot','uid'):
            with self.subTest(fault=fault):
                row=copy.deepcopy(self.row);held=self.op/'held-original'
                if fault in ('regular','symlink','dangling','inode'):
                    self.fifo.rename(held)
                    if fault=='regular':self.fifo.write_bytes(b'foreign file\n');self.fifo.chmod(0o600)
                    elif fault=='symlink':self.fifo.symlink_to(held)
                    elif fault=='dangling':self.fifo.symlink_to(self.op/'absent-foreign')
                    else:os.mkfifo(self.fifo,0o600)
                elif fault=='mode':self.fifo.chmod(0o644)
                elif fault=='links':os.link(self.fifo,held)
                elif fault=='identity':row['identity']['actor_birth']='9999'
                elif fault=='commit':(self.op/'pm-original-ready').write_bytes(b'foreign commit\n')
                elif fault=='boot':self.boot='different-boot'
                else:self.uid='55'
                before=self.fifo.lstat()
                with self.assertRaises((control.BrowserPmError,subprocess.CalledProcessError)):
                    control.cleanup_control(self.shell,row)
                self.assertEqual(self.fifo.lstat().st_ino,before.st_ino)
                if fault in ('regular','symlink','dangling','inode'):
                    self.fifo.unlink();held.rename(self.fifo)
                elif fault=='mode':self.fifo.chmod(0o600)
                elif fault=='links':held.unlink()
                elif fault=='commit':(self.op/'pm-original-ready').write_bytes(self.records['pm-original-ready'])
                self.boot=ShellFixture.boot;self.uid='0'
        self.unchanged_records()

    def test_operation_directory_symlink_or_replacement_preserves_foreign_fifo(self):
        held=self.work/'held-original';self.op.rename(held)
        foreign=self.work/'foreign';foreign.mkdir(mode=0o700)
        pipe=foreign/'pm-device-control';os.mkfifo(pipe,0o600)
        self.op.symlink_to(foreign)
        with self.assertRaises(subprocess.CalledProcessError):control.cleanup_control(self.shell,self.row)
        self.assertTrue(pipe.exists());self.unchanged_records(held)
        self.op.unlink();foreign.rename(self.op)
        with self.assertRaises(subprocess.CalledProcessError):control.cleanup_control(self.shell,copy.deepcopy(self.row))
        self.assertTrue((self.op/'pm-device-control').exists());self.unchanged_records(held)

    def test_absent_fifo_still_requires_the_same_terminal_proof(self):
        self.fifo.unlink()
        self.assertEqual(control.cleanup_control(self.shell,self.row)['outcome'],'absent')
        changed=copy.deepcopy(self.row);changed['join_code']=1
        with self.assertRaises(control.BrowserPmError):control.cleanup_control(self.shell,changed)
        self.assertEqual(len(self.calls),1)
        os.mkfifo(self.fifo,0o600)
        with self.assertRaises(subprocess.CalledProcessError):control.cleanup_control(self.shell,self.row)
        self.assertTrue(self.fifo.exists());self.unchanged_records()

    def test_failed_but_returned_pm_allows_only_resource_cleanup(self):
        self.row.update(verified=False,join_code=1,status='failed-returned')
        self.assertEqual(control.cleanup_control(self.shell,self.row)['outcome'],'removed')
        self.assertFalse(self.row['verified'])
        self.assertEqual(self.row['join_code'],1)
        self.unchanged_records()

    def test_lost_cleanup_ack_does_not_retry_and_explicit_reentry_accepts_absence(self):
        def lost(command,timeout):
            self.shell(command,timeout)
            raise subprocess.TimeoutExpired('host fixture acknowledgement lost',timeout)
        with self.assertRaises(subprocess.TimeoutExpired):control.cleanup_control(lost,self.row)
        self.assertEqual(len(self.calls),1)
        self.assertFalse(self.fifo.exists())
        self.assertEqual(control.cleanup_control(self.shell,self.row)['outcome'],'absent')
        self.assertEqual(len(self.calls),2)
        self.unchanged_records()

    def test_directory_replaced_after_fd_capture_does_not_mutate_foreign_directory(self):
        held=self.work/'held-original'
        self.hook=('sha256sum() { command sha256sum "$@"; '
            'mv '+shlex.quote(str(self.op))+' '+shlex.quote(str(held))+'; '
            'mkdir -m 700 '+shlex.quote(str(self.op))+'; '
            'mkfifo -m 600 '+shlex.quote(str(self.fifo))+'; }\n')
        with self.assertRaises(subprocess.CalledProcessError):control.cleanup_control(self.shell,self.row)
        self.assertTrue(self.fifo.exists())
        self.assertTrue((held/'pm-device-control').exists())
        self.unchanged_records(held)

    def test_cleanup_wrapped_rpc_stays_within_real_app_id_path_budget(self):
        fixture=GoScriptTests();row,_,_=fixture.row(fixture.runtime,fixture.work,worst=True)
        row.update(operation='b'*32,session='a'*32,mode='deep',pending=False,
            actor_exited=True,supervisor_joined=True,join_code=0)
        commands=[]
        def capture(command,timeout):commands.append(command);return 'ABSENT'
        control.cleanup_control(capture,row)
        wrapped=[]
        def wire(command):
            wrapped.append(command)
            return 'ABSENT\n__PEN_REMOTE_EXIT_'+'f'*32+'__=0\n'
        with patch('remote_shell.secrets.token_hex',return_value='f'*32):checked_shell(commands[0],wire)
        self.assertLessEqual(len(('shell:'+wrapped[0]).encode()),3000)


class GoScriptTests(unittest.TestCase):
    runtime='/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/a/assets/browser-runtime'
    work='/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/data/browser/chromium'

    def row(self,runtime,work, *, worst=False):
        ids=('2147483645','2147483646','2147483647') if worst else ('101','102','103')
        births=('18446744073709551615',)*3 if worst else ('1001','1002','1003')
        supervisor=dict(pid=ids[0],parent='2147483644' if worst else '1',group=ids[0],birth=births[0],state='S')
        owner_stamp=dict(pid=ids[1],parent=ids[0],group=ids[1],birth=births[1],state='S')
        actor_stamp=dict(pid=ids[2],parent=ids[0],group=ids[2],birth=births[2],state='S')
        operation=work+'/pm-'+'b'*32
        owner=dict(version='1',session='a'*32,generation='4294967295' if worst else '2',
            pid=ids[1],birth=births[1],boot=ShellFixture.boot,trial='c'*16,phase='ready',
            operation='-1',borrowed='0',uncertain='0',reason='stock-admitted')
        for i,pin in enumerate(control.pins().values()):
            owner['module'+str(i)]=pin['sha256']+':18446744073709551615:18446744073709551615:'+pin['note_sha256']
        row=dict(runtime=runtime,work=work,operation_dir=operation,owner=owner,
            owner_stamp=owner_stamp,supervisor=supervisor,actor=dict(pid=ids[2],birth=births[2]))
        identity=control.expected_identity(dict(row,session='a'*32,mode='deep'),row['actor'])
        identity.update(control_device='18446744073709551615',control_inode='18446744073709551615')
        row['identity']=identity
        row['owner_raw']=encoded(('[owner]\n'+''.join(k+'='+v+'\n' for k,v in owner.items())).encode())
        raw_ready=(''.join(k+'='+v+'\n' for k,v in identity.items())+'phase=ready\n').encode()
        return row,raw_ready,actor_stamp

    def generate(self,row,raw_ready,actor_stamp, *, directory='10:60', execute=None):
        commands=[]
        def shell(command,timeout):
            kind,*args=shlex.split(command.splitlines()[0])[2:]
            if kind=='process':
                return encoded(stamp(int(actor_stamp['pid']),int(actor_stamp['parent']),int(actor_stamp['group']),
                    int(actor_stamp['birth'])).encode())
            if kind=='link':return row['runtime']+'/libexec/pm-device-test'
            if kind=='directory':return '0:700:'+directory
            if kind=='go':
                commands.append(command)
                return 'GO_WRITTEN\n' if execute is None else execute(command,timeout)
            raise AssertionError(command)
        control.go(control.Remote(shell),row,raw_ready)
        return commands[0]

    def test_production_go_wrapped_rpc_budget_with_real_app_id_paths_and_maximum_ids(self):
        row,raw_ready,actor=self.row(self.runtime,self.work,worst=True)
        command=self.generate(row,raw_ready,actor,directory='18446744073709551615:18446744073709551615')
        wrapped=[]
        def capture(script):
            wrapped.append(script)
            return 'GO_WRITTEN\n__PEN_REMOTE_EXIT_'+'f'*32+'__=0\n'
        with patch('remote_shell.secrets.token_hex',return_value='f'*32):
            checked_shell(command,capture)
        self.assertEqual(len(wrapped),1)
        wire_bytes=len(('shell:'+wrapped[0]).encode('utf-8'))
        self.assertLessEqual(wire_bytes,3000,f'raw={len(command.encode())}, wrapped service bytes={wire_bytes}')

    def test_actual_generated_go_transaction_with_private_fifo_and_safe_proc_io(self):
        faults=(None,'owner-digest','ready-digest','boot','supervisor','owner','actor','fifo','fifo-mode','fifo-links','directory')
        faults+=tuple(role+'-'+field for role in ('supervisor','owner','actor') for field in ('pid','birth','parent','group'))
        for fault in faults:
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary);root.chmod(0o700)
                work=root/'work';work.mkdir(mode=0o700)
                runtime=root/'runtime';runtime.mkdir(mode=0o700)
                row,raw_ready,actor=self.row(str(runtime),str(work))
                operation=Path(row['operation_dir']);operation.mkdir(mode=0o700)
                fifo=operation/'pm-device-control';os.mkfifo(fifo,0o600)
                fd=os.open(fifo,os.O_RDWR|os.O_NONBLOCK)
                try:
                    info=os.fstat(fd)
                    row['identity'].update(control_device=str(info.st_dev),control_inode=str(info.st_ino))
                    raw_ready=(''.join(k+'='+v+'\n' for k,v in row['identity'].items())+'phase=ready\n').encode()
                    (work/'gpu-owner-state').write_bytes(base64.b64decode(row['owner_raw']))
                    (operation/'pm-device-test-ready').write_bytes(raw_ready)
                    proc=root/'fake-proc';proc.mkdir(mode=0o700)
                    (proc/'boot').write_text(ShellFixture.boot+'\n')
                    for entry in (row['supervisor'],row['owner_stamp'],actor):
                        (proc/(entry['pid']+'.stat')).write_text(stamp(int(entry['pid']),int(entry['parent']),
                            int(entry['group']),int(entry['birth'])))
                    # Only /proc identity and the host fixture's unprivileged UID
                    # are substituted. Hashes, directory/FIFO FDs, and the Go
                    # write execute the real generated script and POSIX IO.
                    prefix=('cat() { case "$1" in /proc/sys/kernel/random/boot_id) command cat '+
                        shlex.quote(str(proc/'boot'))+';; /proc/101/stat) command cat '+shlex.quote(str(proc/'101.stat'))+
                        ';; /proc/102/stat) command cat '+shlex.quote(str(proc/'102.stat'))+
                        ';; /proc/103/stat) command cat '+shlex.quote(str(proc/'103.stat'))+';; *) command cat "$@";; esac; }\n'
                        'readlink() { case "$1" in /proc/101/exe) printf "%s\\n" '+shlex.quote(str(runtime/'browser-supervisor'))+
                        ';; /proc/102/exe) printf "%s\\n" '+shlex.quote(str(runtime/'libexec/pen-gpu-owner'))+
                        ';; /proc/103/exe) printf "%s\\n" '+shlex.quote(str(runtime/'libexec/pm-device-test'))+
                        ';; *) command readlink "$@";; esac; }\n'
                        'stat() { if test "$2" = "%u:%a:%h:%d:%i"; then command stat -Lc "0:%a:%h:%d:%i" "$3"; else command stat "$@"; fi; }\n')
                    if fault in ('owner-digest','ready-digest'):
                        target=work/'gpu-owner-state' if fault=='owner-digest' else operation/'pm-device-test-ready'
                        target.write_bytes(target.read_bytes()+b'\n')
                    if fault=='boot':(proc/'boot').write_text('different-boot\n')
                    if fault in ('supervisor','owner','actor'):
                        role={'supervisor':'browser-supervisor','owner':'libexec/pen-gpu-owner','actor':'libexec/pm-device-test'}[fault]
                        prefix=prefix.replace(shlex.quote(str(runtime/role)),shlex.quote(str(runtime/'foreign-executable')))
                    if fault and '-' in fault and fault.split('-')[0] in ('supervisor','owner','actor') and fault!='owner-digest':
                        role,field=fault.split('-')
                        entry=dict(row['supervisor'] if role=='supervisor' else row['owner_stamp'] if role=='owner' else actor)
                        original_pid=entry['pid'];entry[field]='9999'
                        (proc/(original_pid+'.stat')).write_text(stamp(int(entry['pid']),int(entry['parent']),int(entry['group']),int(entry['birth'])))
                    if fault=='fifo':
                        fifo.rename(operation/'held-fifo');os.mkfifo(fifo,0o600)
                    if fault=='fifo-mode':fifo.chmod(0o644)
                    if fault=='fifo-links':os.link(fifo,operation/'foreign-fifo-link')
                    directory=operation.stat();expected=f'{directory.st_dev}:{directory.st_ino}'
                    if fault=='directory':expected='9999:9999'
                    def execute(command,timeout):
                        return checked_shell(prefix+command,lambda wrapped:subprocess.run(['sh','-c',wrapped],
                            check=True,text=True,capture_output=True,timeout=timeout).stdout)
                    if fault is None:
                        self.generate(row,raw_ready,actor,directory=expected,execute=execute)
                        self.assertEqual(os.read(fd,16),b'go\n')
                    else:
                        with self.assertRaises(subprocess.CalledProcessError):
                            self.generate(row,raw_ready,actor,directory=expected,execute=execute)
                    with self.assertRaises(BlockingIOError):os.read(fd,16)
                finally:os.close(fd)


if __name__ == '__main__':unittest.main()

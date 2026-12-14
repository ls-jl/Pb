# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run the real kernel-reset browser checker with explicit device/GL boundaries."""
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch

from PIL import Image

import native_gpu_kernel_reset_checks as kernel
import native_gpu_reset_control as control
from miniapp_rotation_trial import scanout_point
from native_profile_geometry import ProfileGeometry
from native_renderer_evidence import decode_renderer
from test_native_stock_gpu_loss import Device, SESSION
import test_native_stock_gpu_loss as loss_fixture
import miniapp_rotation_trial as trial


URL = 'http://127.0.0.1:49153/gpu-kernel-reset.html'
SERIAL = 'MEA2300009007113'


class KernelDevice(Device):
    def __init__(self, output, geometry, failure=None):
        super().__init__(output, geometry)
        self.url, self.failure, self.phase, self.resets = URL, failure, 0, 0
        self.witnesses, self.witness_frame = 0, 0
        self.frozen_frame = None
        self.journal.update(trial='a' * 16, module2='hash:7:123:note')

    def client(self, target):
        device = self

        class Client:
            def call(self, method, params):
                assert method == 'Runtime.evaluate' and target == 'page'
                expression = params['expression']
                if expression == 'window.kernelResetResult?.()':
                    return {'result': {'value': device.page()}}
                if expression == 'window.kernelResetWitness()':
                    if device.failure != 'no-witness':
                        device.witnesses += 1
                        device.witness_frame = device.frames + 20
                        if device.failure == 'freeze-after-last-witness' and device.phase == 3:
                            device.frames += 1
                            device.witness_frame = device.frames
                            device.frozen_frame = device.frames
                    return {'result': {'value': True}}
                assert expression.startswith('window.kernelResetPaint(')
                phase = int(expression.split('(')[1].split(')')[0])
                if device.failure == 'paint-rejected':
                    return {'result': {'value': False}}
                assert phase == device.phase + 1
                device.phase = phase
                return {'result': {'value': True}}

            def close(self):
                pass

        return Client()

    def page(self):
        self.frames = self.frozen_frame if self.frozen_frame is not None else self.frames + 20
        active = self.resets > 0
        return dict(token='reloaded' if active and self.failure == 'reload' else 'same',
                    url=self.url, builds=2 if active and self.failure == 'context' else 1,
                    lost=int(active and self.failure == 'context'), restored=0,
                    frames=1 if active and self.failure == 'no-progress' else self.frames,
                    phase=self.phase, painted=self.phase, pixel=[*kernel.COLORS[self.phase], 255],
                    witnesses=self.witnesses, witnessFrame=self.witness_frame,
                    clicks=self.clicks, trusted=not (active and self.failure == 'untrusted'),
                    error='GPU draw failed' if active and self.failure == 'draw-error' else '',
                    renderer='softpipe' if active and self.failure == 'software' else 'Mali-G52',
                    width=self.geometry.width, height=self.geometry.height - self.geometry.toolbar)

    def scope(self, mode):
        result = super().scope(mode)
        if self.resets and self.failure in ('browser', 'gpu', 'weston'):
            for row in result['processes']:
                if row['role'] == self.failure:
                    row['pid'] += 100
                    row['birth'] = '999'
        return result

    def shell(self, command):
        if command.startswith('tail -c 1048576 '):
            value = decode_renderer(self.wire())
            return ('browser renderer observed session=' + value['session'] +
                    ' status=' + value['status'] + ' generation=1 epoch=1 sequence=1')
        if self.resets and self.failure == 'fallback' and command.endswith('/gpu-profile'):
            return 'cpu'
        return super().shell(command)

    def capture(self, label):
        if self.failure == 'missing-pixels' and self.resets:
            return
        g = self.geometry
        size = (g.height, g.width) if g.rotation in (90, 270) else (g.width, g.height)
        image = Image.new('RGB', size)
        phase = 0 if self.resets and self.failure == 'old-pixels' else self.phase
        for x, y in ((48, 48), (60, 60), (72, 72)):
            image.putpixel(scanout_point(x, g.toolbar + y, g.width, g.height, g.rotation),
                           kernel.COLORS[phase])
        image.save(self.output / (label + '.png'))

    def reset(self, phase, owner):
        self.resets += 1
        assert phase == self.resets
        if self.failure == 'owner':
            self.journal['birth'] = '91'
        value = actor(owner)
        value.update(before=10 + phase * 4, after=12 + phase * 4)
        if self.failure == 'reset-error':
            value.update(success=False, errno=5)
        if self.failure == 'replayed-counter' and phase == 2:
            value.update(before=14, after=16)
        return value


def actor(owner):
    return dict(kind='normal-gpu-reset-control-v1', success=True, phase='complete', errno=0,
                attempted=True, write_return=2, write_errno=0, owner_pid=int(owner['pid']),
                owner_birth=owner['birth'], boot=owner['boot'], trial=owner['trial'],
                module_inode=owner['module2'].split(':')[2], serial_selector=SERIAL,
                before=10, after=12, runtime_pm_before='active', runtime_pm_after='active',
                samples=1, counter_source='monitor-context-disjoint-query',
                monitor_contexts_created=1, monitor_setup_attempted=True,
                monitor_closed=True, monitor_close_errno=0, reset_status_checked=True,
                reset_status_available=False, retirement_known=False, kernel_syscall_may_block=True)


class KernelCheckerTests(unittest.TestCase):
    def run_checker(self, device, evidence):
        with patch.object(kernel, 'get_json', side_effect=device.get_json), \
             patch.object(kernel, 'Client', side_effect=device.client), \
             patch.object(kernel.time, 'monotonic', side_effect=device.clock), \
             patch.object(kernel.time, 'sleep'):
            kernel.run_kernel_reset_checks('endpoint', URL, device.shell, device.inject,
                '/work', '/runtime', device.owner, SESSION, evidence, device.capture,
                device.scope, device.guard, device.geometry, SERIAL, device.output, device.reset)

    def test_actual_checker_accepts_three_retained_resets_on_both_geometries(self):
        for geometry in (ProfileGeometry(), ProfileGeometry(936, 280, 270, (0, 280, 0, 936))):
            with self.subTest(width=geometry.width), tempfile.TemporaryDirectory() as temporary:
                device = KernelDevice(Path(temporary), geometry)
                evidence = {}
                self.run_checker(device, evidence)
                result = evidence['native_gpu_kernel_reset']
                self.assertTrue(result['verified'])
                self.assertFalse(result['kernel_fatal_recovery_accepted'])
                self.assertEqual(device.resets, 3)
                self.assertEqual(result['requests'], 3)
                self.assertTrue(all(row['verified'] for row in result['rounds']))
                self.assertEqual(result['final']['builds'], 1)
                self.assertEqual(result['final']['clicks'], 2)

    def test_actual_checker_rejects_faults_without_issuing_later_requests(self):
        for failure in ('reload', 'context', 'software', 'draw-error', 'no-progress', 'untrusted',
                        'browser', 'gpu', 'weston', 'owner', 'fallback', 'reset-error',
                        'paint-rejected', 'no-witness', 'missing-pixels', 'old-pixels', 'replayed-counter',
                        'freeze-after-last-witness'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as temporary:
                device = KernelDevice(Path(temporary), ProfileGeometry(), failure)
                evidence = {}
                with self.assertRaises((AssertionError, FileNotFoundError)):
                    self.run_checker(device, evidence)
                self.assertFalse(evidence['native_gpu_kernel_reset']['verified'])
                self.assertLessEqual(device.resets, 2 if failure == 'replayed-counter' else
                                     3 if failure in ('fallback', 'freeze-after-last-witness') else 1)

    def test_actor_validator_rejects_unknown_error_close_counter_and_identity(self):
        owner = dict(pid='50', birth='90', boot='boot', trial='a' * 16, module2='hash:7:123:note')
        valid = actor(owner)
        kernel.validate_reset_actor(valid, owner, SERIAL)
        changes = dict(success=False, phase='write-error', errno=5, attempted=False,
                       write_return=1, write_errno=5, owner_pid=51, owner_birth='91',
                       boot='other', trial='b' * 16, module_inode='124', serial_selector='phone',
                       before=True, after=None, runtime_pm_after='suspended', samples=0,
                       counter_source='fake', monitor_contexts_created=True,
                       monitor_setup_attempted=False, monitor_closed=False,
                       monitor_close_errno=5, reset_status_checked=False,
                       reset_status_available=True, retirement_known=True,
                       kernel_syscall_may_block=False)
        for key, value in changes.items():
            with self.subTest(key=key), self.assertRaises(AssertionError):
                kernel.validate_reset_actor(dict(valid, **{key: value}), owner, SERIAL)
        for before, after in ((20, 21), (20, 19), (0, 0x80000000), (0xffffffff, 0)):
            with self.subTest(before=before, after=after), self.assertRaises(AssertionError):
                kernel.validate_reset_actor(dict(valid, before=before, after=after), owner, SERIAL)


class ActorRpcTests(unittest.TestCase):
    def test_actual_rpc_requires_exit_zero_and_complete_json_without_retry(self):
        owner = dict(pid='50', birth='90', boot='boot', trial='a' * 16, module2='hash:7:123:note')
        for failure in (None, 'exit', 'timeout', 'json'):
            with self.subTest(failure=failure):
                calls = []
                evidence = {}
                def shell(command, timeout=None):
                    calls.append((command, timeout))
                    if command.startswith('test ! -e '):
                        return ''
                    if command.startswith('if test -f '):
                        return 'RESET_CONTROL write-enter: no retry\n'
                    self.assertTrue(command.startswith('umask 077\nenv -i '))
                    self.assertEqual(timeout, 30)
                    value = json.dumps(actor(owner))
                    if failure == 'exit':
                        raise subprocess.CalledProcessError(1, 'fixture', output=value)
                    if failure == 'timeout':
                        raise subprocess.TimeoutExpired('fixture', timeout)
                    return '{broken' if failure == 'json' else value
                if failure:
                    with self.assertRaises((subprocess.SubprocessError, ValueError)):
                        control.run_actor(shell, '/owned/gpu-reset-control', '/runtime', '/work',
                                          owner, SERIAL, 1, evidence)
                else:
                    value = control.run_actor(shell, '/owned/gpu-reset-control', '/runtime', '/work',
                                              owner, SERIAL, 1, evidence)
                    self.assertTrue(value['success'])
                self.assertEqual(sum(command.startswith('umask ') for command, _ in calls), 1)
                row = evidence['kernel_reset_actor_calls'][0]
                self.assertEqual(row['returned'], failure != 'timeout')
                if failure == 'exit':
                    self.assertEqual(row['exit_code'], 1)
                    self.assertTrue(row['result']['success'])  # Nonzero exit still rejected.
                elif failure == 'timeout':
                    self.assertIsNone(row['exit_code'])
                    self.assertIsNone(row['result'])


class BuildValidationTests(unittest.TestCase):
    def test_actual_validator_rejects_changed_bytes_or_source_bindings(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            binary = root / 'control'
            binary.write_bytes(b'fixture ELF bytes; ELF/ABI boundary mocked')
            headers = {}
            upstream_headers = {}
            for name in control.HEADERS:
                path = root / 'uapi' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(name.encode())
                headers[name] = control.digest(path)
                upstream_headers[name] = path.read_bytes()
            revision = 'acdf68dc443a7c9a68be769abc6cf4d85617f283'
            row = dict(kind='normal-gpu-reset-control-build-v1',
                       source_sha256=control.digest(control.PROJECT / 'tools/diagnostics/pen_gpu_reset_control.c'),
                       builder_sha256=control.digest(Path(control.__file__)),
                       profile_sha256=control.digest(control.PROJECT / 'chromium/runtime/pen-gpu-stock-profile.h'),
                       abi_inspector_sha256=control.digest(control.PROJECT / 'scripts/verify_elf_abi.mjs'),
                       binary_sha256=control.digest(binary), normal_module_pins=control.pins(),
                       source_kit_manifest_sha256=control.source_pins()['manifest_sha256'],
                       revision=revision,
                       headers=headers, needed=['libc.so.6'], hardware_accepted=False, retirement_accepted=False)
            metadata = root / 'reset-control-build.json'
            def write(value):
                metadata.write_text(json.dumps(value))
            with patch.object(control, 'inspect_elf', return_value=['libc.so.6']), \
                 patch.object(control, 'normal_source_headers', return_value=(
                     dict(upstream=dict(revision=revision)), upstream_headers)), \
                 patch.object(control.subprocess, 'run'):
                write(row)
                control.validate_tool(binary)
                for key in ('source_sha256', 'builder_sha256', 'profile_sha256',
                            'abi_inspector_sha256', 'binary_sha256', 'source_kit_manifest_sha256'):
                    with self.subTest(key=key), self.assertRaises(AssertionError):
                        write(dict(row, **{key: '0' * 64}))
                        control.validate_tool(binary)
                for key in ('hardware_accepted', 'retirement_accepted'):
                    with self.subTest(key=key), self.assertRaises(AssertionError):
                        write(dict(row, **{key: True}))
                        control.validate_tool(binary)
                write(row)
                path = root / 'uapi' / control.HEADERS[0]
                path.write_text('wrong header after build')
                with self.assertRaises(AssertionError):
                    control.validate_tool(binary)


class AdmissionTests(unittest.TestCase):
    def test_actual_scope_allows_both_measured_targets_not_other_workloads(self):
        factory = loss_fixture.AdmissionCleanupTests()
        def options(**changes):
            return factory.options(**dict(dict(gpu_process_loss_actions=False,
                gpu_kernel_reset_actions=True), **changes))
        self.assertEqual(trial.native_stock_scope(options()), 'kernel-reset')
        self.assertEqual(trial.native_stock_scope(options(serial='MEB0400008900794',
            device_profile='x7-landscape')), 'kernel-reset')
        for changes in ({'serial': '7G12000010905426', 'device_profile': 'y07'},
                        {'gpu_process_loss_actions': True}, {'media_actions': True},
                        {'native_stock_power_rounds': 1}, {'native_stock_home_rounds': 1},
                        {'native_stock_passive_power': True}, {'gpu_actions': False}):
            with self.subTest(changes=changes), self.assertRaises(AssertionError):
                trial.native_stock_scope(options(**changes))

    def test_actual_cli_refuses_missing_tool_or_y07_before_device_io(self):
        common = ['trial', '--serial', 'MEA2300009007113', '--device-profile', 'y02',
                  '--gpu-actions', '--native-stock-gpu', '--gpu-kernel-reset-actions',
                  '--archive', '/not-an-archive', '--output', '/unused', '--fixture-directory', '/fixture']
        for argv in (common, [v.replace('MEA2300009007113', '7G12000010905426').replace('y02', 'y07')
                             for v in common] + ['--kernel-reset-tool', '/not-a-tool']):
            with patch.object(sys, 'argv', argv), \
                 patch.object(trial.subprocess, 'check_output', side_effect=AssertionError('No device IO')) as io:
                with self.assertRaises(AssertionError):
                    trial.main()
                io.assert_not_called()


class ReceiptTests(unittest.TestCase):
    def test_cleanup_failure_cannot_publish_a_verified_overall_outcome(self):
        for restored, error in ((False, None), (True, AssertionError('New kernel taint'))):
            with self.subTest(restored=restored), tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary) / 'receipt.json'
                evidence = dict(outcome='verified-native-stock-gpu-kernel-reset', restored=restored,
                                native_gpu_kernel_reset=dict(verified=True))
                from unittest.mock import Mock
                guard = Mock()
                guard.verify_after.side_effect = error
                guard.verify_after.return_value = dict(owner_returned=True)
                with self.assertRaises(AssertionError):
                    trial.finalize_trial_receipt(guard, evidence, path)
                saved = json.loads(path.read_text())
                self.assertEqual(saved['outcome'], 'failed')
                self.assertEqual(saved['scenario_outcome'], 'verified-native-stock-gpu-kernel-reset')
                self.assertTrue(saved['native_gpu_kernel_reset']['verified'])
                self.assertTrue(saved['cleanup_error'])

    def test_success_requires_both_resource_guard_and_test_environment_return(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'receipt.json'
            evidence = dict(outcome='verified-native-stock-gpu-kernel-reset', restored=True)
            guard = Mock()
            guard.verify_after.return_value = dict(owner_returned=True)
            trial.finalize_trial_receipt(guard, evidence, path)
            saved = json.loads(path.read_text())
            self.assertEqual(saved['outcome'], 'verified-native-stock-gpu-kernel-reset')
            self.assertTrue(saved['module_guard_verified'])
            self.assertNotIn('cleanup_error', saved)


if __name__ == '__main__':
    unittest.main()

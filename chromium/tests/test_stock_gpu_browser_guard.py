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
"""Read-only child admission must bind the live owning parent and exact modules."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from stock_gpu_browser_guard import StockGpuBrowserGuard, validate_owner
from stock_mali_trial import DEVICE, MODULES


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.path = self.root/'receipt.json'
        self.token = '0123456789abcdef'
        self.boot = '12345678-1234-1234-1234-123456789abc'
        self.report = dict(kind='bounded-stock-mali-trial-v1', serial='MEB0400008900794',
            trial=self.token, status='bound', remote='/tmp/pen-stock-mali-'+self.token,
            host_owner=dict(pid=1234, birth='45'), actor_sha256='actor',
            before=dict(boot=self.boot), bound=dict(boot=self.boot), platform_inode='77',
            jobs=[dict(state='done', code=0)], browser_task=dict(state='running'),
            modules={}, inputs={}, intentions={})
        self.rows = {'uname -m': 'aarch64', 'uname -r': '5.10.160',
            'cat /proc/sys/kernel/random/boot_id': self.boot,
            'cat /proc/sys/kernel/tainted': '4096', 'dmesg': 'old\nanchor\n',
            'cat /tmp/pen-stock-mali-'+self.token+'/owner': self.token,
            'stat -L -c %i '+DEVICE: '77', 'cat '+DEVICE+'/driver_override': 'pen-mali-'+self.token,
            'readlink -f '+DEVICE+'/driver/module': '/sys/module/bifrost_kbase',
            'test -c /dev/mali0': '',
            'cat /sys/module/pen_gpu_platform/version': 'guarded-platform-4',
            'cat /sys/module/pen_gpu_platform/parameters/trial': self.token,
            'cat /sys/module/bifrost_kbase/parameters/pen_platform_trial': self.token,
            'cat '+DEVICE+'/power/runtime_status': 'suspended',
            'cat '+DEVICE+'/utilisation': '0'}
        for name in ('mali', 'helper', 'platform', 'mali_receipt', 'helper_receipt',
                     'stock_module', 'kernel_exports', 'platform_abi'):
            path = self.root/name
            path.write_bytes(name.encode())
            self.report['inputs'][name] = dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        for index, name in enumerate(MODULES):
            note = (name+'-note').encode()
            identity = dict(note=hashlib.sha256(note).hexdigest(), inode=str(index+10), refs=0, state='live')
            self.report['modules'][name] = identity
            self.rows['base64 /sys/module/'+name+'/notes/.note.gnu.build-id'] = base64.b64encode(note).decode()
            for key, value in (('inode', identity['inode']), ('initstate', 'live'), ('refcnt', '0')):
                command = 'stat -c %i /sys/module/'+name if key == 'inode' else 'cat /sys/module/'+name+'/'+key
                self.rows[command] = value
        self.calls = []

    def shell(self, command):
        self.calls.append(command)
        return self.rows[command]

    def guard(self):
        self.path.write_text(json.dumps(self.report))
        with (patch('stock_gpu_browser_guard.host_parent', return_value=dict(pid=1234, birth='45')),
              patch('stock_gpu_browser_guard.actor_sha', return_value='actor')):
            return StockGpuBrowserGuard(self.shell, 'MEB0400008900794', self.path, 'existing-device-only')

    def test_owner_shape_requires_terminal_loads_and_live_parent(self):
        validate_owner(self.report, self.report['serial'], 'existing-device-only', dict(pid=1234, birth='45'))
        for key, value in (('status', 'failed'), ('serial', '7G12000010905426'),
                ('trial', 'bad'), ('host_owner', dict(pid=1234, birth='99')),
                ('jobs', [dict(state='observation_timeout')]), ('jobs', [dict(state='done', code=1)]),
                ('modules', {}), ('browser_task', dict(state='done'))):
            changed = copy.deepcopy(self.report)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_owner(changed, self.report['serial'], 'existing-device-only', dict(pid=1234, birth='45'))
        for serial, policy in (('7G12000010905426', 'existing-device-only'),
                               (self.report['serial'], 'autoload')):
            with self.assertRaises(ValueError):
                validate_owner(self.report, serial, policy, dict(pid=1234, birth='45'))

    def test_read_only_guard_admits_matching_owner_without_module_actions(self):
        guard = self.guard()
        with (patch('stock_gpu_browser_guard.host_parent', return_value=dict(pid=1234, birth='45')),
              patch('stock_gpu_browser_guard.actor_sha', return_value='actor')):
            self.assertEqual(guard.verify_after()['mode'], 'parent_owned_stock_trial')
        self.assertFalse(any(word in command for command in self.calls for word in ('insmod', 'rmmod', 'kill ')))

    def test_live_boot_nonce_module_identity_and_binding_are_not_inferred(self):
        original = dict(self.rows)
        for command, value in (('cat /proc/sys/kernel/random/boot_id', 'different'),
                ('cat '+DEVICE+'/driver_override', 'foreign'), ('stat -L -c %i '+DEVICE, '78'),
                ('cat /sys/module/pen_gpu_platform/version', 'guarded-platform-3'),
                ('stat -c %i /sys/module/bifrost_kbase', 'other'),
                ('cat /sys/module/bifrost_kbase/refcnt', '1')):
            self.rows = dict(original, **{command: value})
            with self.subTest(command=command), self.assertRaises(ValueError):
                self.guard()

    def test_post_browser_reference_leak_or_warning_does_not_count_as_restored(self):
        for command, value in (('cat /sys/module/pen_gpu_power/refcnt', '1'),
                ('cat /proc/sys/kernel/tainted', '4608'), ('dmesg', 'old\nanchor\nWARNING: failure\n')):
            original = dict(self.rows)
            guard = self.guard()
            self.rows[command] = value
            with (patch('stock_gpu_browser_guard.host_parent', return_value=dict(pid=1234, birth='45')),
                  patch('stock_gpu_browser_guard.actor_sha', return_value='actor'), self.assertRaises(ValueError)):
                guard.verify_after()
            self.rows = original

    def test_parent_replacement_and_changed_link_input_refuse_post_admission(self):
        guard = self.guard()
        with patch('stock_gpu_browser_guard.host_parent', return_value=dict(pid=1234, birth='46')):
            with self.assertRaises(ValueError):
                guard.verify_after()
        (self.root/'helper').write_bytes(b'changed')
        with (patch('stock_gpu_browser_guard.host_parent', return_value=dict(pid=1234, birth='45')),
              patch('stock_gpu_browser_guard.actor_sha', return_value='actor'), self.assertRaises(ValueError)):
            guard.verify_after()

    def test_rotation_cli_does_not_accept_y07_or_mix_legacy_owner(self):
        script = Path(__file__).with_name('miniapp_rotation_trial.py')
        base = ['python3', '-B', str(script), '--serial', '7G12000010905426',
                '--archive', '/nonexistent', '--output', '/nonexistent', '--gpu-actions',
                '--stock-gpu-owner', '/nonexistent', '--fixture-directory', '/nonexistent']
        for extra in (['--device-profile', 'y07'], ['--retained-gpu-ownership', '/nonexistent']):
            result = subprocess.run(base+extra, capture_output=True, text=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('AssertionError', result.stderr)
            self.assertNotIn('FileNotFoundError', result.stderr)

    def test_wake_uses_verified_native_key_result_not_a_sysfs_write(self):
        from miniapp_rotation_trial import wake_stock_trial_display
        calls = []
        result = dict(already_awake=False, key_events=2, released=True, awake=True)
        def shell(command):
            calls.append(command)
            return '0' if command.startswith('cat ') else json.dumps(result)
        self.assertFalse(wake_stock_trial_display(shell, '/owned/display-key', 'x7-landscape')['forced_sysfs'])
        self.assertFalse(any('>' in command for command in calls))
        for invalid in (dict(result, released=False), dict(result, key_events=1),
                        dict(result, awake=1), dict(result, already_awake='false')):
            with self.subTest(invalid=invalid), self.assertRaises(AssertionError):
                wake_stock_trial_display(lambda command: json.dumps(invalid), '/owned/display-key', 'y02')


if __name__ == '__main__':
    unittest.main()

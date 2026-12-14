#!/usr/bin/env python3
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
"""Real admission/error paths with instrumented read boundaries, not hardware."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from retained_gpu_trial import MODULES, MODULE_QUERY, RetainedGpuTrial


class RetainedTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'ownership.json'
        self.boot = '4d269677-51dd-420c-ac50-bed4a6203a49'
        self.value = dict(version=1, serial='MEB0400008900794', boot_id=self.boot,
            owner='explicit-user-request-20261021', modules=copy.deepcopy(MODULES),
            policy='retain until reboot; do not rmmod known legacy teardown', production_autoload_changed=False)
        self.rows = {
            MODULE_QUERY: 'bifrost_kbase 413696 0 - Live 0xffffffc000977000\nx7_gpu_dt_enable 16384 0 - Live 0xffffffc00094a000 (O)',
            'uname -m': 'aarch64', 'uname -r': '5.10.160',
            'cat /proc/sys/kernel/random/boot_id': self.boot,
            'cat /sys/firmware/devicetree/base/compatible': 'rockchip,rk3562-orange-v10\0rockchip,rk3562\0',
            'test -c /dev/mali0 && echo present': 'present',
            'readlink -f /sys/class/misc/mali0/device/driver/module': '/sys/module/bifrost_kbase',
            'cat /sys/module/bifrost_kbase/srcversion': '4667E398C639FBA28A919A9',
            'cat /sys/module/bifrost_kbase/version': 'g17p0-01eac0 (UK version 11.37)',
            'cat /proc/sys/kernel/tainted': '4096', 'dmesg': '[1] baseline',
            'cat /sys/devices/platform/ff320000.gpu/power/runtime_status': 'suspended',
            'cat /sys/devices/platform/ff320000.gpu/utilisation': '0',
        }
        self.calls = []

    def shell(self, command):
        self.calls.append(command)
        return self.rows[command]

    def guard(self, serial='MEB0400008900794', policy='existing-device-only'):
        self.path.write_text(json.dumps(self.value))
        return RetainedGpuTrial(self.shell, serial, self.path, policy)

    def test_explicit_preservation(self):
        guard = self.guard()
        self.assertEqual(guard.verify_after()['mode'], 'explicit_retained_legacy')
        self.assertFalse(guard.receipt['module_cycle_accepted'])
        self.assertFalse(any('insmod' in cmd or 'rmmod' in cmd or 'kill' in cmd for cmd in self.calls))

    def test_default_still_refuses_modules(self):
        with self.assertRaises(AssertionError): RetainedGpuTrial(self.shell, 'MEB0400008900794')
        self.rows[MODULE_QUERY] = ''
        self.assertEqual(RetainedGpuTrial(self.shell, 'another-device').verify_after()['mode'], 'no_modules')

    def test_wrong_device_or_autoload(self):
        for serial, policy in (('phone', 'existing-device-only'), ('MEB0400008900794', 'autoload')):
            with self.subTest(serial=serial, policy=policy), self.assertRaises(AssertionError): self.guard(serial, policy)

    def test_receipt_and_boot_errors(self):
        original = copy.deepcopy(self.value)
        for field, value in (('version', 2), ('serial', 'phone'), ('boot_id', 'bad'),
                ('owner', 'system'), ('production_autoload_changed', True), ('modules', {})):
            self.value = copy.deepcopy(original); self.value[field] = value
            with self.subTest(field=field), self.assertRaises(AssertionError): self.guard()
        self.value = original
        self.rows['cat /proc/sys/kernel/random/boot_id'] = 'another-boot'
        with self.assertRaises(AssertionError): self.guard()

    def test_busy_foreign_or_missing_gpu(self):
        original = self.rows.copy()
        for command, value in ((MODULE_QUERY, original[MODULE_QUERY].replace('413696 0', '413696 1')),
                ('test -c /dev/mali0 && echo present', ''),
                ('cat /sys/module/bifrost_kbase/srcversion', 'foreign'),
                ('cat /sys/module/bifrost_kbase/version', 'managed'), ('cat /proc/sys/kernel/tainted', '4608')):
            self.rows = original.copy(); self.rows[command] = value
            with self.subTest(command=command), self.assertRaises(AssertionError): self.guard()

    def test_cleanup_state_changes(self):
        original = self.rows.copy()
        for command, value in ((MODULE_QUERY, ''), ('cat /proc/sys/kernel/random/boot_id', 'rebooted'),
                ('cat /proc/sys/kernel/tainted', '4608'),
                ('cat /sys/devices/platform/ff320000.gpu/power/runtime_status', 'active'),
                ('dmesg', '[1] baseline\n[2] regulator underflow')):
            self.rows = original.copy(); guard = self.guard(); self.rows[command] = value
            with self.subTest(command=command), self.assertRaises(AssertionError): guard.verify_after()

    def test_symlink(self):
        real = self.path.with_name('real.json'); real.write_text(json.dumps(self.value)); self.path.symlink_to(real)
        with self.assertRaises(AssertionError): RetainedGpuTrial(self.shell, 'MEB0400008900794', self.path, 'existing-device-only')


if __name__ == '__main__': unittest.main()

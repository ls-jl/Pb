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
"""Host-only actor protocol tests. Synthetic input/logs never certify a device."""
import json
from types import SimpleNamespace
import unittest

import installed_update_checks as trial


class OwnerBoundary:
    def __init__(self):
        self.schema = trial.schema()
        self.panel = 'none'
        self.session = 'a' * 32
        self.active = 0
        self.enabled = True
        self.admitted = True
        self.manual_check = True
        self.guards = 0
        self.inputs = []
        self.after_input = None
        self.profile = SimpleNamespace(serial='MEA2300009007113', screen=(936, 280, 180), crop=(0, 936, 0, 280))

    def guard(self):
        self.guards += 1
        return self.admitted

    def read(self, path):
        if path.endswith('/input-enabled'):
            return '1' if self.enabled else '0'
        if path.endswith('/browser-ready'):
            return self.session
        if path.endswith('/chromium.log'):
            stage = self.schema['current'] if self.panel == 'update' else self.schema['checking']
            line = f'[1:2:WARNING:pen_window_update.cc:42] Pen update geometry panel={self.schema[self.panel]} stage={stage} version_known=1'
            line += ' more=850,4,76,36,1 settings=500,90,100,48,1 about=20,140,100,48,1 check=20,200,200,48,1'
            if self.panel == 'update' and self.manual_check:
                line += '\n[1:2:WARNING:pen_window_update.cc:43] Pen update action=check'
            return line
        raise AssertionError('Unexpected host read boundary')

    def shell(self, command):
        if command.endswith(' info'):
            return json.dumps(dict(active_contacts=self.active, x_max=936, y_max=280))
        assert ' swipe-guarded ' in command and '/work/input-enabled' in command and '/work/browser-ready' in command
        self.inputs.append(command)
        self.panel = {'none': 'menu', 'menu': 'settings', 'settings': 'about',
                      'about': 'update', 'update': 'none'}[self.panel]
        if self.after_input:
            self.after_input()
        return json.dumps(dict(guarded_swipe_status=0))

    def run(self):
        return trial.run(self.shell, self.read, self.profile, '/dev/input/by-path/owned-seat',
                         '/work', '/private/owned-tool', dict(session='a' * 32), guard=self.guard, timeout=1)


class InstalledUpdateProtocol(unittest.TestCase):
    def test_host_protocol_self_test_never_claims_installed_acceptance(self):
        self.assertFalse(trial.self_test()['installed_ui_accepted'])

    def test_native_route_and_explicit_current_check_with_all_input_guards(self):
        owner = OwnerBoundary()
        result = owner.run()
        self.assertEqual([row['control'] for row in result['native_clicks']], ['more', 'settings', 'about', 'check', 'more'])
        self.assertEqual(len(owner.inputs), 5)
        self.assertGreaterEqual(owner.guards, 10)
        self.assertTrue(result['manual_check_observed'])
        self.assertFalse(result['raw_logs_stored'])
        self.assertNotIn(owner.session, json.dumps(result))
        self.assertNotIn('/work', json.dumps(result))

    def test_manual_contact_blocks_all_input(self):
        owner = OwnerBoundary()
        owner.active = 1
        with self.assertRaises(AssertionError):
            owner.run()
        self.assertFalse(owner.inputs)

    def test_foreground_guard_blocks_all_input(self):
        owner = OwnerBoundary()
        owner.admitted = False
        with self.assertRaises(ValueError):
            owner.run()
        self.assertFalse(owner.inputs)
        owner = OwnerBoundary()

        def private_failure():
            raise RuntimeError('PRIVATE_SESSION_AND_PATH')

        owner.guard = private_failure
        with self.assertRaises(ValueError) as error:
            owner.run()
        self.assertNotIn('PRIVATE', str(error.exception))
        self.assertFalse(owner.inputs)

    def test_session_change_blocks_all_input(self):
        owner = OwnerBoundary()
        owner.session = 'b' * 32
        with self.assertRaises(ValueError):
            owner.run()
        self.assertFalse(owner.inputs)

    def test_input_revocation_after_a_touch_stops_further_actions(self):
        owner = OwnerBoundary()
        owner.after_input = lambda: setattr(owner, 'enabled', False)
        with self.assertRaises(ValueError):
            owner.run()
        self.assertEqual(len(owner.inputs), 1)

    def test_automatic_current_without_manual_check_cannot_pass(self):
        owner = OwnerBoundary()
        owner.manual_check = False
        with self.assertRaises(TimeoutError):
            owner.run()
        self.assertEqual(len(owner.inputs), 4)

    def test_clipped_disabled_and_foreign_panel_coordinates_rejected(self):
        owner = OwnerBoundary()
        row = trial.records(owner.read('/work/chromium.log'))[0][-1]
        for bounds in ((0, 0, 0, 0, 1), (0, 0, 60, 12, 1), (0, 0, 60, 36, 0), (-1, 0, 60, 36, 1)):
            with self.assertRaises(ValueError):
                trial.target(dict(row, more=bounds), 'more', owner.schema['none'], 936, 280)
        with self.assertRaises(ValueError):
            trial.target(row, 'more', owner.schema['update'], 936, 280)


if __name__ == '__main__':
    unittest.main()

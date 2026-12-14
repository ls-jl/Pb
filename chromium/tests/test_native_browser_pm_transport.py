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
"""Actual transport ownership policy; no ADB, browser or system PM operations."""
import unittest
from unittest.mock import Mock, patch
import native_browser_pm_transport as transport

from native_browser_pm_transport import ensure_forward, remove_forward, check_processes, LOCAL, REMOTE


class ForwardTests(unittest.TestCase):
    def test_socket_diagnostic_filters_only_local_devtools_port(self):
        commands=[]
        def shell(command):
            commands.append(command)
            return 'net:[123]' if command.startswith('if test ') else '0100007F:2406 0A'
        value=transport.socket_facts(shell,42)
        self.assertEqual(value['local_9222'],['0100007F:2406 0A'])
        self.assertIn('$2 ~ /:2406$/',commands[-1])
        missing=transport.socket_facts(lambda command:'unavailable' if command.startswith('if test ') else '',42)
        self.assertIsNone(missing['browser_namespace'])
        self.assertIsNone(missing['observer_namespace'])
        with self.assertRaises(AssertionError):transport.socket_facts(shell,True)

    def test_endpoint_retries_only_network_reads_and_preserves_target(self):
        page = dict(type='page', id='same', url='http://127.0.0.1/test')
        read = Mock(side_effect=[ConnectionResetError(), [page]])
        reconnect = Mock(return_value=dict(verified=True, browser_mutated=False))
        with patch.object(transport.time,'sleep'):
            result = transport.wait_endpoint(read,reconnect,page['id'],page['url'])
        self.assertTrue(result['verified']);self.assertEqual(result['errors'],['ConnectionResetError'])
        self.assertEqual(read.call_count,2);reconnect.assert_called_once_with()
        for changed in (dict(page,id='new'),dict(page,url='about:blank')):
            with self.subTest(changed=changed), self.assertRaises(AssertionError):
                transport.wait_endpoint(lambda:[changed],reconnect,page['id'],page['url'])

    def test_endpoint_deadline_preserves_read_failure_without_new_pm(self):
        now = iter((0, .1, .2, .3, 2))
        read = Mock(side_effect=ConnectionResetError());reconnect=Mock(return_value={})
        with patch.object(transport.time,'monotonic',side_effect=lambda:next(now)), \
             patch.object(transport.time,'sleep'):
            with self.assertRaises(AssertionError) as failed:
                transport.wait_endpoint(read,reconnect,'same','url',seconds=1)
        self.assertEqual(read.call_count,3)
        self.assertFalse(failed.exception.transport_observation['verified'])

    def test_retained_process_identity_is_checked_without_browser_mutation(self):
        before = dict(processes=[dict(pid=10+n, birth=str(100+n), role=role)
            for n, role in enumerate(('browser','gpu','weston'))])
        root = '/userdisk/owned/runtime'
        for failure in (None, 'birth', 'gone', 'executable', 'second-stamp'):
            with self.subTest(failure=failure):
                seen = {}; commands = []
                def shell(command):
                    commands.append(command)
                    pid = int(command.split('/proc/')[1].split('/')[0]); index = pid-10
                    if command.startswith('cat '):
                        seen[pid] = seen.get(pid, 0)+1
                        birth = 999 if failure == 'birth' or failure == 'second-stamp' and seen[pid] > 1 else 100+index
                        # State is tail index0, starttime is tail index19.
                        return str(pid)+' (owned worker) '+('Z' if failure == 'gone' else 'S')+' '+' '.join(['1']*18+[str(birth)])
                    return '/foreign' if failure == 'executable' else root+('/weston' if index == 2 else '/pen_browser')
                if failure is None:
                    value = check_processes(shell, root, before)
                    self.assertTrue(value['verified']);self.assertFalse(value['maps_verified'])
                    self.assertEqual(len(commands), 9)
                else:
                    with self.assertRaises(AssertionError):check_processes(shell, root, before)
                self.assertTrue(all(row.startswith(('cat /proc/', 'readlink /proc/')) for row in commands))

    def device(self, rows=(), failure=None):
        current, commands = list(rows), []
        def adb(*args):
            commands.append(args)
            if args == ('forward', '--list'):
                return '\n'.join(' '.join(row) for row in current)
            if args == ('forward', '--no-rebind', LOCAL, REMOTE):
                assert not any(row[1] == LOCAL for row in current)
                if failure != 'create':current.append(('MEB0400008900794', LOCAL, REMOTE))
            elif args == ('forward', '--remove', LOCAL):
                if failure != 'remove':current[:] = [row for row in current if row[1] != LOCAL]
            else:raise AssertionError(args)
            return ''
        return adb, commands, current

    def test_initial_route_reconnect_and_already_removed_cleanup(self):
        adb, commands, current = self.device()
        self.assertTrue(ensure_forward(adb, 'MEB0400008900794')['created'])
        self.assertFalse(ensure_forward(adb, 'MEB0400008900794')['created'])
        current.clear()  # Actual USB suspend may discard an owned ADB mapping.
        self.assertTrue(ensure_forward(adb, 'MEB0400008900794')['created'])
        self.assertTrue(remove_forward(adb, 'MEB0400008900794')['removed'])
        self.assertTrue(remove_forward(adb, 'MEB0400008900794')['already_absent'])
        self.assertEqual(sum(row[:2] == ('forward', '--no-rebind') for row in commands), 2)

    def test_foreign_replaced_duplicate_or_bad_routes_never_mutate(self):
        for rows in ([('7G12000010905426', LOCAL, REMOTE)],
                     [('MEB0400008900794', LOCAL, 'tcp:8888')],
                     [('MEB0400008900794', LOCAL, REMOTE)]*2,
                     [('malformed', LOCAL)]):
            for operation in (ensure_forward, remove_forward):
                with self.subTest(rows=rows, operation=operation.__name__):
                    adb, commands, _ = self.device(rows)
                    with self.assertRaises(AssertionError):operation(adb, 'MEB0400008900794')
                    self.assertEqual(commands, [('forward', '--list')])

    def test_unknown_pen_and_failed_rpc_effect_are_not_success(self):
        adb, commands, _ = self.device()
        with self.assertRaises(AssertionError):ensure_forward(adb, '7G12000010905426')
        self.assertFalse(commands)
        for failure, operation, rows in (('create', ensure_forward, ()),
                ('remove', remove_forward, [('MEB0400008900794', LOCAL, REMOTE)])):
            with self.subTest(failure=failure):
                adb, _, _ = self.device(rows, failure)
                with self.assertRaises(AssertionError):operation(adb, 'MEB0400008900794')


if __name__ == '__main__':
    unittest.main()

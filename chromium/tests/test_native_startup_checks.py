# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the actual startup collector at mocked IO boundaries, never ADB."""
import ast
import json
from pathlib import Path
import re
import shlex
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import urlparse


HERE = Path(__file__).resolve().parent


def compile_nodes(path, nodes):
    return compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec')


class StartupCollectorTests(unittest.TestCase):
    def test_actual_loopback_dispatch_is_scoped_and_never_starts_a_lan_server(self):
        path = HERE / 'miniapp_session_trial.py'
        tree = ast.parse(path.read_text())
        assignment = next(n for n in tree.body if isinstance(n, ast.Assign) and
            any(isinstance(t, ast.Name) and t.id == 'startup_loopback' for t in n.targets))
        branch = next(n for n in ast.walk(tree) if isinstance(n, ast.If) and
            any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and
                c.func.id == 'DevicePrivacyFixture' for statement in n.body for c in ast.walk(statement)))
        flags = {n.attr: False for n in ast.walk(branch) if isinstance(n, ast.Attribute) and
            isinstance(n.value, ast.Name) and n.value.id == 'args'}
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(**dict(flags, serial='fixture', startup_actions=True,
                media_fixture_directory=Path(directory), output=Path(directory)))
            for enabled, url, expected in ((True, 'http://127.0.0.1:49153/settings-seat.html', True),
                    (False, 'http://127.0.0.1:49153/settings-seat.html', False),
                    (True, 'http://127.0.0.1:49154/settings-seat.html', False),
                    (True, 'http://192.168.1.2:49153/settings-seat.html', False),
                    (True, 'https://127.0.0.1:49153/settings-seat.html', False)):
                args.startup_actions = enabled
                scope = dict(args=args, fixture_url=url, urlparse=urlparse,
                    adb=None, shell=None, remote='/owned', evidence={})
                exec(compile_nodes(path, [assignment]), scope)
                self.assertEqual(scope['startup_loopback'], expected)
                if not expected:
                    continue
                with patch('device_privacy_fixture.DevicePrivacyFixture') as fixture, \
                        patch('native_media_checks.start_fixture_server') as lan:
                    fixture.return_value.start.return_value = {'owned': True}
                    exec(compile_nodes(path, [branch]), scope)
                    self.assertEqual(fixture.call_args.args[-1], ('settings-seat.html',))
                    self.assertEqual(fixture.call_args.kwargs, {'deadline_seconds': 600})
                    self.assertEqual(scope['evidence']['device_fixture'], {'owned': True})
                    lan.assert_not_called()

    def test_terminal_peer_requires_one_real_global_entry_not_textarea_or_old_id(self):
        path = HERE / 'native_startup_checks.py'
        tree = ast.parse(path.read_text())
        function = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == 'confirm_peer')
        request = dict(id='current-1', kind='address', session='session', inputType='EnUSPreferred')
        valid = 'keyboard global request id=current-1 kind=address uuid=owned-uuid'
        for log, passes in ((valid, True), ('', False), (valid+'\n'+valid, False),
                (valid.replace('current-1', 'current-10'), False),
                (valid.replace('kind=address', 'kind=home_url'), False),
                (valid+'\nkeyboard textarea request id=current-1 kind=address', False)):
            checks = []; published = []; injected = []
            def shell(command):
                if '/requests/current.json' in command:
                    return 'clear' if command.startswith('test ') else json.dumps(request)
                if '/input-enabled' in command:
                    return '0' if not published else '1'
                if command.startswith('cat ') and command.endswith('/chromium.log'):
                    return 'Pen keyboard completion id=current-1 status=confirmed'
                if 'YD_PEN_APP.log' in command:
                    self.assertTrue(command.startswith('grep -F current-1 '))
                    return log
                raise AssertionError(command)
            def wait(predicate, label):
                value = predicate()
                self.assertTrue(value, label)
                return value
            scope = dict(shell=shell, wait=wait, work='/owned', session='session', json=json,
                q=shlex.quote, re=re, checks=checks, time=SimpleNamespace(sleep=lambda _: None),
                inject=injected.append, publish=lambda *args: published.append(args))
            exec(compile_nodes(path, [function]), scope)
            if passes:
                scope['confirm_peer']('address', 'text from explicit test peer')
                self.assertEqual(checks[0]['global_uuid'], 'owned-uuid')
                self.assertFalse(checks[0]['natural_input_accepted'])
                self.assertTrue(checks[0]['terminal_peer'])
            else:
                with self.subTest(log=log), self.assertRaises(AssertionError):
                    scope['confirm_peer']('address', 'text from explicit test peer')
                self.assertEqual(checks, [])
            self.assertEqual(injected, [])

    def test_invalid_template_loop_checks_unchanged_preferences_after_each_terminal(self):
        path = HERE / 'native_startup_checks.py'
        tree = ast.parse(path.read_text())
        loop = next(n for n in ast.walk(tree) if isinstance(n, ast.For) and
            isinstance(n.target, ast.Tuple) and ast.unparse(n.target) == '(index, invalid)')
        for changed in (False, True):
            submitted = []; captures = []; taps = []; evidence = {}; original = ['search_engine|baidu']
            def wait(predicate, label):
                self.assertTrue(predicate(), label)
            scope = dict(original=original, evidence=evidence, wait=wait,
                query=lambda _: ['search_engine|custom'] if changed else original[:],
                confirm_peer=lambda kind, text: submitted.append((kind, text)),
                returned_panel=lambda panel: panel == 16, capture=captures.append,
                tap=lambda *point: taps.append(point))
            if changed:
                with self.assertRaisesRegex(AssertionError, 'Invalid template changed'):
                    exec(compile_nodes(path, [loop]), scope)
                self.assertEqual(len(submitted), 1)
                self.assertEqual(captures, [])
            else:
                exec(compile_nodes(path, [loop]), scope)
                self.assertEqual([text for _, text in submitted], ['http://example.com/?q=%s',
                    'https://example.com/search', 'https://example.com/?a=%s&b=%s'])
                self.assertEqual(taps, [(480, 108)]*3)
                self.assertEqual(len(evidence['startup_invalid_templates']), 3)
                self.assertEqual(len(captures), 3)


if __name__ == '__main__':
    unittest.main()

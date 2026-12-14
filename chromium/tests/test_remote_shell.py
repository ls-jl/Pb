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
"""Exercise the real RPC framing against a legacy-status shell and broken peers."""
import subprocess
import ast
from pathlib import Path
import unittest
from unittest.mock import patch

from remote_shell import checked_shell, RemoteShellProtocolError
from remote_shell_fixture import legacy_transport, RemoteResult

TOKEN = 'a' * 32
MARKER = '__PEN_REMOTE_EXIT_' + TOKEN + '__='


def legacy_shell(script):
    # The outer shell's status is zero even when its child fails, just like X7 ADB.
    result = subprocess.run(['/bin/sh', '-c', script], text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=5, check=True)
    return result.stdout


class RemoteShellTests(unittest.TestCase):
    def test_real_shell_preserves_text_quoting_newlines_and_exec(self):
        for command, expected in (("printf 'abc'", 'abc'), ("printf 'one\\n\\n'", 'one\n\n'),
                                  ("printf '%s' \"quote'\\\"value\"", "quote'\"value"),
                                  ("exec printf done", 'done'), ('# comment\nprintf ok', 'ok')):
            with self.subTest(command=command):
                self.assertEqual(checked_shell(command, legacy_shell), expected)

    def test_remote_failures_do_not_become_host_success_or_leak_the_command(self):
        for command, status in (('false', 1), ('exit 37', 37), ('exec /bin/false', 1),
                                ('exit 255', 255), ("printf 'private-output'; exit 3", 3)):
            with self.subTest(status=status), self.assertRaises(subprocess.CalledProcessError) as failure:
                checked_shell(command, legacy_shell)
            self.assertEqual(failure.exception.returncode, status)
            self.assertEqual(failure.exception.cmd, ['adb', 'shell', '<redacted>'])
            self.assertNotIn('private-output', str(failure.exception))
        self.assertEqual(failure.exception.output, 'private-output')

    def test_signal_and_syntax_failure_still_publish_the_child_result(self):
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            checked_shell('kill -TERM $$', legacy_shell)
        self.assertEqual(failure.exception.returncode, 143)
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            checked_shell("printf '", legacy_shell)
        self.assertEqual(failure.exception.returncode, 2)

    def test_explicit_optional_failure_is_owned_by_the_command(self):
        self.assertEqual(checked_shell('false || true', legacy_shell), '')

    def test_process_listing_of_the_actual_wrapper_is_not_a_duplicate_receipt(self):
        output = checked_shell('ps -p "$PPID" -o args=', legacy_shell)
        self.assertIn('__PEN_REMOTE_EXIT_%s%s__=%d', output)
        self.assertNotRegex(output, r'__PEN_REMOTE_EXIT_[a-f0-9]{32}__=')

    @patch('remote_shell.secrets.token_hex', return_value=TOKEN)
    def test_tty_line_endings_preserve_lone_carriage_returns(self, unused):
        self.assertEqual(checked_shell('unused', lambda _: 'a\r\nb\r' + MARKER + '0\r\n'), 'a\nb\r')
        self.assertEqual(checked_shell('unused', lambda _: 'rockchip,rk3562\0' + MARKER + '0\n'), 'rockchip,rk3562\0')

    @patch('remote_shell.secrets.token_hex', return_value=TOKEN)
    def test_missing_wrong_duplicate_truncated_or_out_of_range_status_rejects(self, unused):
        cases = ('', 'private-output', MARKER + '0', MARKER + '0\ntrailing', MARKER + '256\n',
                 MARKER + '-1\n', MARKER + '00\n', MARKER + 'x\n', MARKER + '0\n' + MARKER + '0\n',
                 '__PEN_REMOTE_EXIT_' + 'b' * 32 + '__=0\n', b'not text')
        for raw in cases:
            with self.subTest(raw=raw), self.assertRaises(RemoteShellProtocolError) as failure:
                checked_shell('private-command', lambda _: raw)
            self.assertNotIn('private', str(failure.exception))

    @patch('remote_shell.secrets.token_hex', return_value=TOKEN)
    def test_transport_failure_and_timeout_are_not_retried_or_accepted(self, unused):
        for error in (subprocess.CalledProcessError(9, ['private-command'], output=MARKER + '0\n'),
                      subprocess.TimeoutExpired(['private-command'], 1, output=MARKER + '0\n')):
            calls = []
            def execute(script):
                calls.append(script)
                raise error
            with self.subTest(error=type(error).__name__), self.assertRaises(type(error)) as failure:
                checked_shell('private-command', execute)
            self.assertEqual(len(calls), 1)
            self.assertNotIn('private', str(failure.exception))
            self.assertEqual(failure.exception.output, MARKER + '0\n')

    def test_invalid_commands_do_not_touch_a_transport(self):
        for command in ('', ' ', b'false', None, 'abc\0def'):
            with self.subTest(command=command), self.assertRaises(ValueError):
                checked_shell(command, lambda _: self.fail('Invalid command reached a device'))

    def test_fresh_marker_is_generated_for_each_rpc(self):
        calls = []
        def execute(script):
            calls.append(script)
            return legacy_shell(script)
        for _ in range(2):
            self.assertEqual(checked_shell('true', execute), '')
        self.assertNotEqual(calls[0], calls[1])

    def test_real_collector_shell_functions_require_valid_remote_completion(self):
        trials = {'miniapp_session_trial.py': False, 'miniapp_rotation_trial.py': True,
                  'ordinary_package_trial.py': True, 'native_mpp_codec_trial.py': False,
                  'cooperative_trial.py': False, 'ordinary_lifecycle_trial.py': True,
                  'ordinary_y07_ui_trial.py': True, 'second_sku_platform_trial.py': True}
        for name, stripped in trials.items():
            tree = ast.parse(Path(__file__).with_name(name).read_text())
            functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == 'shell']
            self.assertEqual(len(functions), 1, name)
            for status in (0, 23, None):
                seen = []
                @legacy_transport
                def transport(arguments, **kwargs):
                    self.assertEqual(arguments[:4], ['adb', '-s', 'chosen-serial', 'shell'])
                    seen.append(arguments[4])
                    return RemoteResult('aarch64\n', status or 0)
                def execute(*parts, **kwargs):
                    if status is None:
                        return 'aarch64\n'  # A legacy successful transport without the actual child receipt.
                    return transport(['adb', '-s', 'chosen-serial', *parts], **kwargs)
                namespace = {'checked_shell': checked_shell, 'adb': execute, 'command': execute}
                exec(compile(ast.Module(body=functions, type_ignores=[]), name, 'exec'), namespace)
                with self.subTest(collector=name, status=status):
                    if status is None:
                        with self.assertRaises(RemoteShellProtocolError): namespace['shell']('uname -m')
                    elif status:
                        with self.assertRaises(subprocess.CalledProcessError) as failure: namespace['shell']('uname -m')
                        self.assertEqual(failure.exception.returncode, status)
                    else:
                        self.assertEqual(namespace['shell']('uname -m'), 'aarch64' if stripped else 'aarch64\n')
                if status is not None: self.assertEqual(seen, ['uname -m'])


if __name__ == '__main__':
    unittest.main()

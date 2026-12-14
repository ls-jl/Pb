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
"""Host-only operator safety tests. Never run ADB, an engine, or a device trial."""
import copy
import base64
import hashlib
import http.client
import json
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
import zipfile

import extension_headless_device_trial as trial
from launch_archive_fixture import seal_launch_fixture, snapshot_project, write_entries

NONCE = 'a' * 32
REMOTE = trial.REMOTE_PARENT + '/chromium-extension-trial-' + NONCE
SERIAL = 'MEA2300009007113'
PORTS = dict(http=49231, device=49232, host=49233)


class ChallengePOSTReceiptTests(unittest.TestCase):
    def setUp(self):
        self.device = Mock(remote=REMOTE)
        self.ledger = trial.fixture_bridge.DeviceLedger(self.device)
        self.nonce = self.ledger.issue('persistent', None, 'a' * 32, 1)
        self.origin = 'chrome-extension://' + self.ledger.extension_id
        trial.runtime_trial.Ledger.release(self.ledger, self.nonce)
        self.receipt = 'POST\n' + trial.runtime_trial.PREFIX + 'challenge/' + self.nonce + '\n' + self.origin + '\n'

    def test_post_receipt_is_required_before_host_challenge_is_served(self):
        self.assertFalse(self.ledger.phases[self.nonce]['challenge_served'])
        self.ledger.import_receipts(self.nonce, dict(challenge=self.receipt))
        self.assertTrue(self.ledger.phases[self.nonce]['challenge_served'])
        self.assertIsNone(self.ledger.phases[self.nonce]['proof'])

    def test_get_wrong_missing_origin_and_unexpected_body_receipts_are_rejected(self):
        for receipt in (self.receipt.replace('POST\n', 'GET\n', 1),
                        self.receipt.replace(self.origin, 'null'),
                        self.receipt.replace(self.origin, 'http://ordinary.invalid'),
                        self.receipt.replace(self.origin, ''),
                        self.receipt + 'nonempty-body', self.receipt + self.origin + '\n'):
            with self.subTest(receipt=receipt), self.assertRaisesRegex(ValueError, 'origin/route'):
                self.ledger.import_receipts(self.nonce, dict(challenge=receipt))
            self.assertFalse(self.ledger.phases[self.nonce]['challenge_served'])

    def test_valid_post_receipt_cannot_bypass_host_release_gate(self):
        self.ledger.phases[self.nonce]['released'] = False
        with self.assertRaisesRegex(ValueError, 'not released'):
            self.ledger.import_receipts(self.nonce, dict(challenge=self.receipt))
        self.assertFalse(self.ledger.phases[self.nonce]['challenge_served'])


class HostChallengePOSTTests(unittest.TestCase):
    """Real host HTTP handler tests; supplied Origin is not a live-browser claim."""
    def setUp(self):
        self.ledger = trial.runtime_trial.Ledger()
        self.nonce = self.ledger.issue('persistent', None, 'a' * 32, 1)
        self.origin = 'chrome-extension://' + self.ledger.extension_id
        self.server = trial.runtime_trial.server_for(self.ledger, '127.0.0.1', 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, method='POST', origin=True, body=b'', content_type='text/plain', extra=()):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        self.addCleanup(connection.close)
        connection.putrequest(method, trial.runtime_trial.PREFIX + 'challenge/' + self.nonce)
        if method == 'POST':
            connection.putheader('Content-Length', str(len(body)))
            if content_type is not None:
                connection.putheader('Content-Type', content_type)
        if origin is not None:
            connection.putheader('Origin', self.origin if origin is True else origin)
        for name, value in extra:
            connection.putheader(name, value)
        connection.endheaders(body if body else None)
        response = connection.getresponse()
        return response.status, response.read()

    def test_empty_post_release_and_get_rejection(self):
        self.assertEqual(405, self.request('GET')[0])
        self.assertEqual(425, self.request()[0])
        self.assertFalse(self.ledger.phases[self.nonce]['challenge_served'])
        self.ledger.release(self.nonce)
        self.assertEqual(405, self.request('GET')[0])
        status, body = self.request()
        self.assertEqual(200, status)
        self.assertEqual(dict(challenge=self.ledger.phases[self.nonce]['challenge']), json.loads(body))

    def test_missing_wrong_and_null_origin_never_receive_challenge(self):
        self.ledger.release(self.nonce)
        for origin in (None, 'null', 'http://ordinary.invalid', 'chrome-extension://' + 'a' * 32):
            with self.subTest(origin=origin):
                self.assertEqual(403, self.request(origin=origin)[0])
                self.assertFalse(self.ledger.phases[self.nonce]['challenge_served'])

    def test_nonempty_or_wrong_content_type_is_rejected(self):
        self.ledger.release(self.nonce)
        for body, content_type in ((b'x', 'text/plain'), (b'{}', 'text/plain'),
                                   (b'', 'application/json'), (b'', None)):
            with self.subTest(body=body, content_type=content_type):
                self.assertEqual(400, self.request(body=body, content_type=content_type)[0])
                self.assertFalse(self.ledger.phases[self.nonce]['challenge_served'])

    def test_duplicate_authentication_or_framing_headers_fail_closed(self):
        self.ledger.release(self.nonce)
        for extra in ((('Origin', self.origin),), (('Origin', 'http://evil.invalid'),),
                      (('Content-Length', '0'),), (('Content-Type', 'text/plain'),),
                      (('Transfer-Encoding', 'chunked'),)):
            with self.subTest(extra=extra):
                self.ledger.phases[self.nonce]['challenge_served'] = False
                self.assertIn(self.request(extra=extra)[0], (400, 403))
                self.assertFalse(self.ledger.phases[self.nonce]['challenge_served'])


class BrowserCensusTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-browser-census-host-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.engine = str(self.root / 'runtime/pen_browser')

    def process(self, pid, ppid=1, args=None, comm='pen_browser', executable=None, group=None):
        directory = self.root / str(pid)
        directory.mkdir()
        executable = executable or self.engine
        (directory / 'exe').symlink_to(executable)
        argv = [executable] if args is None else args
        (directory / 'cmdline').write_bytes(b'\0'.join(value.encode() for value in argv) +
                                          (b'\0' if argv else b''))
        # Fields 3..22; starttime is the twentieth field AFTER the comm.
        fields = ['S', str(ppid), str(pid if group is None else group), *(['0'] * 16), str(1000 + pid)]
        (directory / 'stat').write_text(str(pid) + ' (' + comm + ') ' + ' '.join(fields) + '\n')

    def census(self):
        command = trial.browser_count_command().replace('/proc/', str(self.root) + '/')
        return subprocess.run(['sh', '-c', command], text=True, capture_output=True, timeout=3)

    def assert_count(self, expected):
        result = self.census()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(str(expected) + '\n', result.stdout)

    def test_real_nul_cmdlines_skip_renderer_zygote_and_other_executables(self):
        self.process(100, args=[self.engine, '--no-sandbox', '--pen-diagnostics'])
        self.process(101, 100, [self.engine, '--type=zygote', '--no-sandbox'])
        self.process(102, 101, [self.engine, '--type=renderer', '--field-trial-handle=1'])
        self.process(103, 100, [self.engine, '--type=gpu-process'])
        self.process(104, 1, ['/bin/other'], executable='/bin/other')
        self.assert_count(1)

    def test_fork_inherited_or_empty_cmdline_is_not_another_root(self):
        inherited = [self.engine, '--no-sandbox', '--pen-session=owned']
        self.process(100, args=inherited, comm='browser root ) with spaces')
        self.process(101, 100, inherited, comm='forked ) browser ( child )')
        self.process(102, 101, [], comm='not yet initialized')
        self.assert_count(1)

    def test_two_and_three_independent_roots_preserve_hard_limit(self):
        self.process(100)
        self.process(101, 100, [])
        self.process(200)
        self.process(201, 200, [self.engine, '--no-sandbox'])
        self.assert_count(2)
        self.assertEqual([], trial.sample_rows('browsers|2', '100'))
        self.process(300)
        self.assert_count(3)
        with self.assertRaisesRegex(ValueError, 'two browsers'):
            trial.sample_rows('browsers|3', '100')

    def test_same_basename_different_executable_is_an_independent_root(self):
        self.process(100)
        self.process(101, 100, executable=str(self.root / 'other-runtime/pen_browser'))
        self.assert_count(2)

    def test_typed_orphan_child_is_not_a_browser_root(self):
        self.process(100)
        self.process(200, 1, [self.engine, '--type=renderer'])
        self.assert_count(1)

    def test_live_untyped_process_with_unreadable_or_malformed_stat_fails_closed(self):
        self.process(100)
        path = self.root / '100/stat'
        path.unlink()
        self.assertEqual(76, self.census().returncode)
        path.write_text('100 (malformed comm with spaces) S invalid-parent\n')
        self.assertEqual(76, self.census().returncode)


class OwnedSampleTests(unittest.TestCase):
    def setUp(self):
        self.proc = BrowserCensusTests()
        self.proc.setUp()
        self.addCleanup(self.proc.doCleanups)
        self.root = self.proc.root
        self.device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        self.device.owner = dict(pid='100', pgid='100', starttime='1100')
        self.device.fixture_owner = dict(pid='200', pgid='200', starttime='1200')
        self.device.owned_root = Mock(return_value='true')
        self.commands = []
        self.device.sh = self.shell
        self.add_process(100, pss=100, swap=10)
        self.add_process(101, ppid=100, group=100, pss=50, swap=5,
                         args=[REMOTE + '/runtime/pen_browser', '--type=renderer'], comm='renderer ) with spaces')
        self.add_process(200, group=200, pss=25, swap=2, executable=REMOTE + '/extension-fixture-http')

    def add_process(self, pid, ppid=1, group=None, pss=0, swap=0, **kwargs):
        self.proc.process(pid, ppid, group=group, executable=kwargs.pop('executable', REMOTE + '/runtime/pen_browser'), **kwargs)
        (self.root / str(pid) / 'smaps_rollup').write_text(f'Pss: {pss} kB\nSwapPss: {swap} kB\n')

    def shell(self, command, cleanup=False):
        self.commands.append(command)
        command = command.replace('/proc/', str(self.root) + '/')
        result = subprocess.run(['sh', '-c', command], text=True, capture_output=True, timeout=3)
        if result.returncode:
            raise subprocess.CalledProcessError(result.returncode, ['sh'], result.stdout, result.stderr)
        return result.stdout.strip()

    def test_single_scan_collects_browser_renderer_and_fixture_with_combined_memory(self):
        rows = self.device.sample()
        self.assertEqual({100, 101, 200}, {row['pid'] for row in rows})
        self.assertEqual(192, sum(row['pss_kib'] + row['swap_pss_kib'] for row in rows))
        self.assertEqual(1, len(self.commands))
        self.assertEqual(1, self.commands[0].count('for p in /proc/[0-9]*; do'))
        self.assertNotIn("awk '{print $22}'", self.commands[0])

    def test_fixture_only_view_still_uses_one_scan(self):
        rows = self.device.sample(fixture=True)
        self.assertEqual([200], [row['pid'] for row in rows])
        self.assertEqual(1, len(self.commands))

    def test_foreign_browser_counts_but_never_reads_foreign_smaps(self):
        self.proc.process(300, executable='/foreign/runtime/pen_browser')
        self.assertEqual(3, len(self.device.sample()))
        self.proc.process(400, executable='/another/runtime/pen_browser')
        with self.assertRaisesRegex(ValueError, 'two browsers'):
            self.device.sample()

    def test_combined_640_mib_limit_includes_helper_swap(self):
        (self.root / '100/smaps_rollup').write_text('Pss: 655333 kB\nSwapPss: 0 kB\n')
        (self.root / '101/smaps_rollup').write_text('Pss: 0 kB\nSwapPss: 0 kB\n')
        self.assertEqual(3, len(self.device.sample()))
        (self.root / '200/smaps_rollup').write_text('Pss: 25 kB\nSwapPss: 3 kB\n')
        with self.assertRaisesRegex(ValueError, '640 MiB'):
            self.device.sample()
        self.assertEqual(3, len(self.device.sample(cleanup=True)))

    def test_group_mismatch_fails_before_memory_read(self):
        path = self.root / '101/stat'
        path.write_text(path.read_text().replace(' S 100 100 ', ' S 100 999 '))
        (self.root / '101/smaps_rollup').unlink()
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.device.sample()
        self.assertEqual(76, error.exception.returncode)

    def test_both_registered_leader_births_are_checked(self):
        for pid in (100, 200):
            with self.subTest(pid=pid):
                owner = self.device.owner if pid == 100 else self.device.fixture_owner
                original = owner['starttime']
                try:
                    owner['starttime'] = '99999'
                    with self.assertRaisesRegex(ValueError, 'PID was reused'):
                        self.device.sample()
                finally:
                    owner['starttime'] = original

    def test_missing_live_pss_or_swap_fails_closed(self):
        (self.root / '200/smaps_rollup').write_text('Pss: 25 kB\n')
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.device.sample()
        self.assertEqual(76, error.exception.returncode)


class SocketInventoryTests(unittest.TestCase):
    def test_transport_checks_each_stage_before_deleting_archive(self):
        with tempfile.TemporaryDirectory(prefix='pb-extension-unpack-') as temporary:
            root=Path(temporary);stage=root/'stage';stage.mkdir()
            (stage/'leaf').write_bytes(b'checked bytes')
            (stage/'payload.sha256').write_text(trial.digest(stage/'leaf')+'  leaf\n')
            target=root/'payload.tar.gz';record=trial.pack_transport(stage,target)
            device=Mock(remote=str(root));device.owned_root.return_value='true'
            command=trial.unpack_transport_command(device,record['sha256'])
            self.assertNotIn('-z',command)
            result=subprocess.run(['sh','-c',command],capture_output=True,timeout=3)
            self.assertEqual(0,result.returncode,result.stderr)
            self.assertEqual(b'checked bytes',(root/'leaf').read_bytes())
            self.assertFalse(target.exists())
            target.write_bytes(b'corrupt gzip')
            command=trial.unpack_transport_command(device,trial.digest(target))
            result=subprocess.run(['sh','-c',command],capture_output=True,timeout=3)
            self.assertNotEqual(0,result.returncode)
            self.assertTrue(target.exists())
            record=trial.pack_transport(stage,target)
            result=subprocess.run(['sh','-c',trial.unpack_transport_command(device,'0'*64)],
                                  capture_output=True,timeout=3)
            self.assertNotEqual(0,result.returncode)
            self.assertTrue(target.exists())

    def test_real_transport_preserves_bytes_modes_and_rejects_links(self):
        with tempfile.TemporaryDirectory(prefix='pb-extension-transport-') as temporary:
            root=Path(temporary);stage=root/'stage';(stage/'runtime').mkdir(parents=True)
            (stage/'runtime/engine').write_bytes(b'host transport fixture, not an executable')
            (stage/'runtime/engine').chmod(0o755)
            (stage/'payload.sha256').write_text('fixture inventory')
            target=root/'payload.tar.gz';record=trial.pack_transport(stage,target)
            self.assertEqual(record['sha256'],trial.digest(target))
            with trial.tarfile.open(target) as archive:
                self.assertEqual({m.name for m in archive.getmembers()}, {'runtime','runtime/engine','payload.sha256'})
                self.assertTrue(all(m.uid==0 and m.gid==0 for m in archive.getmembers()))
                self.assertEqual(archive.getmember('runtime/engine').mode,0o755)
                self.assertEqual(archive.extractfile('runtime/engine').read(),(stage/'runtime/engine').read_bytes())
            (stage/'escape').symlink_to('/etc/passwd')
            with self.assertRaises(ValueError):trial.pack_transport(stage,target)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-socket-inventory-host-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.tcp = self.root / 'tcp'
        self.tcp6 = self.root / 'tcp6'
        self.ipv4 = (' 0: 0100007F:' + format(PORTS['device'], '04X') +
            ' 00000000:0000 0A 00000000:00000000 00:00000000 00000000 0 0 12345\n')
        self.tcp.write_text(self.ipv4)
        # Execute the production shell control flow, substituting only the
        # proc-table directory. Never access ADB or mutate real proc tables.
        self.command = trial.socket_inventory_command().replace('/proc/net/', str(self.root) + '/')

    def run_inventory(self, prefix=''):
        return subprocess.run(['sh', '-c', prefix + self.command],
            text=True, capture_output=True, timeout=3)

    def test_absent_ipv6_preserves_ipv4_and_cdp_ownership(self):
        result = self.run_inventory()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(self.ipv4, result.stdout)
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        device.owner = dict(pid='22')
        device.sh = Mock(side_effect=[result.stdout, 'socket:[12345]'])
        device.verify_cdp_owner(PORTS['device'])
        self.assertEqual(trial.socket_inventory_command(), device.sh.call_args_list[0].args[0])

    def test_absent_ipv6_does_not_hide_occupied_ipv4_port(self):
        result = self.run_inventory()
        self.assertEqual(0, result.returncode, result.stderr)
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        device.sh = Mock(side_effect=['aarch64\n' + 'a' * 36 + '\n300000', '', '999999', result.stdout])
        device.adb = Mock(side_effect=['device', '\n'])
        with self.assertRaisesRegex(ValueError, 'Device port is listening'):
            device.preflight(PORTS, 100, native_http=True)
        self.assertFalse(device.created)

    def test_existing_unreadable_ipv6_fails_closed_after_ipv4(self):
        self.tcp6.write_text('existing IPv6 table\n')
        # A deterministic permission-denied cat also works when tests run as
        # root, where chmod(000) would not actually make a file unreadable.
        prefix = ('cat() { if [ "$1" = ' + shlex.quote(str(self.tcp6)) +
            ' ]; then printf "Permission denied\\n" >&2; return 1; '
            'else command cat "$@"; fi; }\n')
        result = self.run_inventory(prefix)
        self.assertEqual(75, result.returncode)
        self.assertEqual(self.ipv4, result.stdout)
        self.assertIn('Permission denied', result.stderr)

    def test_existing_readable_ipv6_is_included(self):
        ipv6 = 'existing readable IPv6 table\n'
        self.tcp6.write_text(ipv6)
        result = self.run_inventory()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(self.ipv4 + ipv6, result.stdout)

    def test_missing_ipv4_fails_even_when_ipv6_exists(self):
        self.tcp.unlink()
        self.tcp6.write_text('IPv6 cannot replace required IPv4\n')
        result = self.run_inventory()
        self.assertEqual(75, result.returncode)
        self.assertEqual('', result.stdout)


class OperatorSafetyTests(unittest.TestCase):
    def test_uid_exposure_keeps_public_ancestors_and_direct_paths_unchanged(self):
        device=trial.Device(SERIAL,REMOTE,NONCE,time.monotonic()+120)
        device.sh=Mock(return_value='755\n755')
        self.assertEqual('direct',device.expose_for_uid()['kind'])
        self.assertEqual(REMOTE,device.remote)
        self.assertFalse(device.mount_attempted)
        self.assertEqual(1,device.sh.call_count)

    def test_uid_exposure_binds_only_owned_tree_and_unmounts_without_force(self):
        device=trial.Device(SERIAL,REMOTE,NONCE,time.monotonic()+120)
        device.sh=Mock(side_effect=['700\n700','','',''])
        result=device.expose_for_uid()
        alias='/run/pen-extension-trial-'+NONCE+'/payload'
        self.assertEqual('owned-session-bind',result['kind'])
        self.assertEqual(alias,device.remote)
        self.assertEqual(REMOTE,device.storage)
        self.assertIn('mount --bind '+REMOTE+' '+alias,device.sh.call_args.args[0])
        self.assertNotIn('chmod 711 /userdisk',device.sh.call_args.args[0])
        self.assertIn(' -ef '+REMOTE,device.owned_root())
        trial.launch_command(alias,NONCE,PORTS['device'],False,58973)
        device.release_exposure()
        command=device.sh.call_args.args[0]
        self.assertIn('umount '+alias,command)
        self.assertNotIn('umount -',command)
        self.assertIn('rmdir '+alias,command)
        self.assertEqual(REMOTE,device.remote)
        self.assertFalse(device.mount_attempted)
        subprocess.run(['sh','-n'],input=command,text=True,check=True,timeout=3)

    def test_mount_failure_keeps_intent_and_cleanup_failure_preserves_source(self):
        device=trial.Device(SERIAL,REMOTE,NONCE,time.monotonic()+120)
        device.sh=Mock(side_effect=['700\n700','',RuntimeError('mount failed')])
        with self.assertRaises(RuntimeError):device.expose_for_uid()
        self.assertTrue(device.mount_attempted)
        self.assertEqual(REMOTE,device.remote)
        device.created=True
        device.sh=Mock(side_effect=RuntimeError('busy'))
        report={};trial.cleanup(device,PORTS,None,report)
        self.assertFalse(report['cleanup_complete'])
        self.assertFalse(report['storage_exposure_released'])
        self.assertTrue(report['candidate_retained'])
        self.assertTrue(all('rm -rf' not in call.args[0] for call in device.sh.call_args_list))

    def test_bounded_browser_log_redacts_nonfixture_urls_and_secrets(self):
        ledger = trial.runtime_trial.Ledger()
        nonce = ledger.issue('persistent', None, 'marker', 1)
        fixture = 'http://127.0.0.1:49231/__pen_extensions__/page/' + nonce
        raw = (f'FATAL startup context failed\n{fixture}?run=secret&marker=value\n'
            'https://username:password@example.org/private?token=secret\n'
            'http://127.0.0.1:49231/user-profile\nfile:///userdisk/private\n'
            '\x1b[31mERROR\x00\n').encode()
        report = trial.sanitize_log(raw, 49231, ledger)
        self.assertIn('FATAL startup context failed', report['text'])
        self.assertIn(fixture, report['text'])
        for forbidden in ('secret', 'password', 'username', 'example.org', 'user-profile',
                          'file://', '\x1b', '\x00'):
            self.assertNotIn(forbidden, report['text'])
        self.assertLess(len(report['text'].encode()), 256 * 1024)
        with self.assertRaisesRegex(ValueError, 'bound'):
            trial.sanitize_log(b'x' * (trial.MAX_LOG_BYTES + 1), 49231, ledger)
        self.assertEqual(trial.MAX_LOG_BYTES, len(trial.sanitize_log(
            b'x' * trial.MAX_LOG_BYTES, 49231, ledger)['text'].encode()))

    def test_browser_log_read_is_owned_nonsymlink_and_bounded(self):
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() - 1)
        device.sh = Mock(return_value=base64.b64encode(b'FATAL owned startup\n').decode())
        report = trial.capture_browser_log(device, 49231, None)
        self.assertEqual('FATAL owned startup\n', report['text'])
        command = device.sh.call_args.args[0]
        self.assertIn(device.owned_root(), command)
        self.assertIn('test ! -L ' + REMOTE + '/browser.log', command)
        self.assertIn('head -c 262143 ', command)
        self.assertTrue(device.sh.call_args.kwargs['cleanup'])
        subprocess.run(['sh', '-n'], input=command, text=True, check=True, timeout=3)

    def test_launch_is_only_owned_headless_cpu_and_native_fixture_flags(self):
        for guest in (False, True):
            command = trial.launch_command(REMOTE, NONCE, PORTS['device'], guest)
            script = shlex.split(command.split(' </dev/null', 1)[0])[3]
            self.assertIn('exec env -i ', script)
            self.assertIn('\nulimit -c 0\n', script)
            self.assertLess(script.index('ulimit -c 0'), script.index('exec env -i '))
            for flag in ('--ozone-platform=headless', '--disable-gpu', '--no-sandbox',
                         '--pen-diagnostics', '--remote-debugging-port=49232',
                         '--load-extension=' + REMOTE + '/fixtures/mv3-runtime',
                         '--user-data-dir=' + REMOTE + '/work/profile'):
                self.assertIn(flag, script)
            self.assertEqual('--guest' in script, guest)
            self.assertNotIn('install', script)
            self.assertNotIn('killall', script)
            self.assertNotIn('force-stop', script)
            self.assertNotIn('browser-supervisor', script)
            self.assertNotIn('/miniapp/', script)
            self.assertIn('starttime=%s', script)
            subprocess.run(['sh', '-n'], input=command, text=True, check=True, timeout=3)

    def test_native_helper_disables_only_owned_child_core_dumps(self):
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        identity = ('version=1\npid=33\npgid=33\nstarttime=124\nruntime=' + REMOTE +
                    '\nworkdir=' + REMOTE + '/bridge\n')
        device.sh = Mock(side_effect=[identity, 'READY 33 49231'])
        device.sample = Mock(return_value=[dict(pid=33, pgid=33, birth=124, pss_kib=100, swap_pss_kib=0)])
        with patch.object(trial.subprocess, 'check_output') as adb:
            device.start_fixture(PORTS['http'], 'a' * 32)
        adb.assert_not_called()
        command = device.sh.call_args_list[0].args[0]
        script = shlex.split(command.split(' </dev/null', 1)[0])[3]
        self.assertIn('\nulimit -c 0\n', script)
        self.assertLess(script.index('ulimit -c 0'), script.index('exec env -i '))
        self.assertIn('starttime=%s', script)
        self.assertIn('fixture.log', command)
        self.assertNotIn('core_pattern', command)
        self.assertNotIn('sysctl', command)
        subprocess.run(['sh', '-n'], input=command, text=True, check=True, timeout=3)

    def test_nonroot_launch_only_changes_fresh_owned_directories(self):
        command=trial.launch_command(REMOTE,NONCE,PORTS['device'],False,58973)
        script=shlex.split(command.split(' </dev/null',1)[0])[3]
        self.assertIn('chown -R 58973:58973 work tmp',script)
        self.assertIn('--pen-runtime',script)
        self.assertIn('--pen-process-uid=58973',script)
        self.assertNotIn('chown -R 58973:58973 /',script)
        subprocess.run(['sh','-n'],input=command,text=True,check=True,timeout=3)
        for uid in (0,1000,49999,60000,'58973',True):
            with self.subTest(uid=uid),self.assertRaises(ValueError):
                trial.launch_command(REMOTE,NONCE,PORTS['device'],False,uid)

    def test_nonroot_observation_requires_all_uid_gid_and_capability_facts(self):
        raw='Uid:\t58973 58973 58973 58973\nGid:\t58973 58973 58973 58973\nGroups:\n'
        raw+=''.join(key+':\t0000000000000000\n' for key in ('CapInh','CapPrm','CapEff','CapBnd','CapAmb'))
        raw+='NoNewPrivs:\t1\n'
        self.assertTrue(trial.inspect_process_identity(raw,58973)['no_new_privileges'])
        for broken in (raw.replace('58973 58973 58973 58973','58973 0 58973 58973',1),
                       raw.replace('Groups:\n','Groups:\t0\n'),
                       raw.replace('NoNewPrivs:\t1','NoNewPrivs:\t0'),
                       raw.replace('CapEff:\t0000000000000000','CapEff:\t0000000000000001'),
                       raw+'Uid:\t58973 58973 58973 58973\n'):
            with self.assertRaises(ValueError):trial.inspect_process_identity(broken,58973)
    def test_constructor_rejects_unknown_device_or_unowned_root_without_adb(self):
        with patch.object(trial.subprocess, 'check_output') as adb:
            for serial, root, nonce in (('unknown', REMOTE, NONCE),
                                       (SERIAL, '/userdisk/secondary', NONCE),
                                       (SERIAL, REMOTE, 'bad')):
                with self.subTest(serial=serial, root=root), self.assertRaises(ValueError):
                    trial.Device(serial, root, nonce, time.monotonic() + 120)
            adb.assert_not_called()

    def test_gate_failure_precedes_all_adb_and_device_construction(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, receipt = root / 'old.amr', root / 'receipt.json'
            archive.write_bytes(b'old AMR without standalone contract')
            receipt.write_text('{}')
            with patch.object(trial, 'Device') as device, \
                 patch.object(trial.subprocess, 'check_output') as adb:
                with self.assertRaises(ValueError):
                    trial.main(['--serial', SERIAL, '--archive', str(archive),
                        '--receipt', str(receipt), '--output', str(root / 'result.json'),
                        '--http-device-port', '49231', '--cdp-device-port', '49232',
                        '--cdp-host-port', '49233', '--ack-no-sandbox'])
                adb.assert_not_called()
                device.assert_not_called()
                self.assertFalse((root / 'result.json').exists())

    def test_unsafe_paths_are_rejected(self):
        for name in ('/etc/passwd', '../outside', 'a/../b', 'a//b', './a',
                     'a/', '.', '', 'a\\b', 'a\nline'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                trial.relative(name)

    def test_memory_guard_counts_swap_and_cleanup_can_read_over_limit(self):
        good = 'owned|22|123|22|655350|10\nbrowsers|2'
        self.assertEqual(1, len(trial.sample_rows(good, '22')))
        bad = good.replace('|10\n', '|11\n')
        with self.assertRaisesRegex(ValueError, '640 MiB'):
            trial.sample_rows(bad, '22')
        self.assertEqual(1, len(trial.sample_rows(bad, '22', enforce_limits=False)))
        with self.assertRaisesRegex(ValueError, 'two browsers'):
            trial.sample_rows(good.replace('browsers|2', 'browsers|3'), '22')
        for malformed in ('owned|1|123|22|0|0\nbrowsers|1',
                          'owned|22|0|22|0|0\nbrowsers|1',
                          'owned|22|123|99|0|0\nbrowsers|1',
                          'owned|22|123|22|0|0', good + '\n' + good):
            with self.subTest(malformed=malformed), self.assertRaises(ValueError):
                trial.sample_rows(malformed, '22')

    def test_forward_inventory_preserves_other_serials_and_socket_kinds(self):
        self.assertEqual([], trial.mapping_rows('\n \t\n'))
        raw = 'foreign tcp:1111 localabstract:webview\n' + SERIAL + ' tcp:49233 tcp:49232\n'
        self.assertEqual([('tcp:49233', 'tcp:49232')], trial.mapping_rows(raw, SERIAL))
        self.assertEqual(2, len(trial.mapping_rows(raw)))
        self.assertEqual([('tcp:49231', 'tcp:12345')],
            trial.mapping_rows('UsbFfs tcp:49231 tcp:12345\n'))

    def test_transfer_and_explicit_io_budgets_still_respect_deadline(self):
        device = trial.Device(SERIAL, REMOTE, NONCE, 200)
        with patch.object(trial.time, 'monotonic', return_value=100), \
             patch.object(trial.subprocess, 'check_output', return_value='') as run:
            device.adb('push', '/host/runtime', REMOTE + '/runtime')
            self.assertEqual(100, run.call_args.kwargs['timeout'])
            device.adb('shell', 'true')
            self.assertEqual(8, run.call_args.kwargs['timeout'])
            device.deadline=500
            device.adb('push','/host/payload.tar.gz',REMOTE+'/payload.tar.gz')
            self.assertEqual(180,run.call_args.kwargs['timeout'])
            device.adb('shell','true',budget=120)
            self.assertEqual(120,run.call_args.kwargs['timeout'])
            device.adb('shell','true',budget=120,cleanup=True)
            self.assertEqual(8,run.call_args.kwargs['timeout'])
            device.deadline = 103
            device.adb('push', '/host/runtime', REMOTE + '/runtime')
            self.assertEqual(3, run.call_args.kwargs['timeout'])
            for budget in (0,181,True,'120'):
                with self.subTest(budget=budget),self.assertRaises(ValueError):device.adb('shell','true',budget=budget)

    def test_reverse_unsupported_is_pending_before_mutation(self):
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        device.sh = Mock(side_effect=['aarch64\n' + 'a' * 36 + '\n300000', '', '999999'])
        def adb(*args):
            if args == ('get-state',):
                return 'device'
            if args == ('forward', '--list'):
                return '\n'
            if args == ('reverse', '--list'):
                raise subprocess.CalledProcessError(1, ['adb'], stderr='error: closed')
            raise AssertionError(args)
        device.adb = Mock(side_effect=adb)
        with self.assertRaisesRegex(trial.PendingDeviceError, 'reverse unsupported'):
            device.preflight(PORTS, 100)
        self.assertFalse(device.created)
        report = {}
        trial.cleanup(device, PORTS, None, report)
        self.assertTrue(report['cleanup_complete'])
        self.assertEqual(3, device.adb.call_count)

    def test_native_transport_preflight_never_queries_reverse(self):
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        device.sh = Mock(side_effect=['aarch64\n' + 'a' * 36 + '\n300000', '', '999999', '', '0'])
        device.adb = Mock(side_effect=['device', '\n'])
        device.preflight(PORTS, 100, native_http=True)
        self.assertEqual([('get-state',), ('forward', '--list')],
                         [call.args for call in device.adb.call_args_list])

    def test_unresolved_native_fixture_prevents_candidate_removal(self):
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        device.created = device.fixture_launch_attempted = True
        device.sh = Mock(side_effect=RuntimeError('offline'))
        report = {}
        trial.cleanup(device, PORTS, None, report)
        self.assertFalse(report['cleanup_complete'])
        self.assertTrue(report['candidate_retained'])
        self.assertTrue(all('rm -rf' not in call.args[0] for call in device.sh.call_args_list))

    def test_browser_retirement_does_not_wait_for_still_owned_fixture(self):
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        device.created = device.launch_attempted = device.fixture_launch_attempted = True
        device.owner = dict(pid='22', pgid='22', starttime='123')
        device.fixture_owner = dict(pid='33', pgid='33', starttime='124')
        device.terminate = Mock()
        device.stop_fixture = Mock()
        device.sample = Mock(return_value=[dict(pid=33, pgid=33, birth=124, pss_kib=100, swap_pss_kib=0)])
        device.sh = Mock(return_value='')
        report = {}
        trial.cleanup(device, PORTS, None, report)
        self.assertTrue(report['cleanup_complete'])
        self.assertFalse(report['candidate_retained'])
        device.terminate.assert_called_once()
        device.stop_fixture.assert_called_once()
        self.assertIn('rm -rf', device.sh.call_args.args[0])

    def test_live_leader_wrong_executable_is_never_signalled(self):
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        device.owner = dict(version='1', pid='22', pgid='22', starttime='123',
                            runtime=REMOTE + '/runtime', workdir=REMOTE + '/work')
        device.sh = Mock(return_value='123\n/usr/bin/foreign-program')
        with self.assertRaisesRegex(ValueError, 'refuse signal'):
            device.terminate()
        self.assertEqual(1, device.sh.call_count)
        self.assertNotIn('kill -', device.sh.call_args.args[0])

    def test_offline_preflight_is_pending_without_mutation(self):
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        device.adb = Mock(side_effect=subprocess.CalledProcessError(1, ['adb']))
        with self.assertRaises(trial.PendingDeviceError):
            device.preflight(PORTS, 100)
        self.assertEqual(('get-state',), device.adb.call_args.args)
        self.assertFalse(device.created)

    def test_cleanup_only_removes_acknowledged_unchanged_mapping(self):
        for owned, changed in ((True, False), (False, False), (True, True)):
            with self.subTest(owned=owned, changed=changed):
                device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
                device.forward_attempted, device.forward_owned = True, owned
                lines = [SERIAL + ' tcp:49233 tcp:' + ('49999' if changed else '49232'),
                         'foreign tcp:5555 localabstract:other']
                calls = []

                def adb(*args, **kwargs):
                    calls.append(args)
                    if args[1] == '--list':
                        return '\n'.join(lines)
                    self.assertEqual(('forward', '--remove', 'tcp:49233'), args)
                    lines.pop(0)
                    return ''

                device.adb = adb
                report = {}
                trial.cleanup(device, PORTS, 12345, report)
                self.assertEqual(owned and not changed, report['cleanup_complete'])
                self.assertEqual(owned and not changed,
                                 ('forward', '--remove', 'tcp:49233') in calls)
                self.assertIn('foreign tcp:5555 localabstract:other', lines)

    def test_uncertain_launch_retains_candidate_and_cleanup_pending(self):
        device = trial.Device(SERIAL, REMOTE, NONCE, time.monotonic() + 120)
        device.created = device.launch_attempted = True
        device.sh = Mock(side_effect=RuntimeError('offline'))
        report = {}
        trial.cleanup(device, PORTS, None, report)
        self.assertFalse(report['cleanup_complete'])
        self.assertTrue(report['candidate_retained'])
        self.assertTrue(all('rm -rf' not in call.args[0] for call in device.sh.call_args_list))


class ArchiveAdmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='headless-admission-host-')
        cls.root = Path(cls.temporary.name)
        cls.project = snapshot_project(cls.root / 'project')

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(dir=self.root))
        self.addCleanup(__import__('shutil').rmtree, self.directory)
        self.replacement = patch.object(trial.launch, 'PROJECT', self.project)
        self.replacement.start()
        self.addCleanup(self.replacement.stop)
        self.archive = self.directory / 'diagnostic.amr'
        elf = bytearray(64)
        elf[:6] = b'\x7fELF\x02\x01'
        elf[16:20] = b'\x03\x00\xb7\x00'
        write_entries(self.archive, {'assets/browser-runtime/pen_browser': bytes(elf)})
        self.receipt = seal_launch_fixture(self.archive,
            dict(diagnostics=True, diagnostic_timeout_seconds=120),
            manifest=dict(props=dict(browser_diagnostics=True, browser_diagnostic_timeout_seconds=120)))
        self.rewrite_modes(False)

    def rewrite_modes(self, symlink):
        temporary = self.archive.with_suffix('.rewritten')
        with zipfile.ZipFile(self.archive) as source, zipfile.ZipFile(temporary, 'w') as target:
            for info in source.infolist():
                entry = copy.copy(info)
                if entry.filename == 'assets/browser-runtime/pen_browser':
                    entry.external_attr = ((stat.S_IFLNK if symlink else stat.S_IFREG) | 0o755) << 16
                target.writestr(entry, source.read(info))
        temporary.replace(self.archive)
        self.receipt['archive_sha256'] = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.receipt_path = self.directory / 'package-receipt.json'
        self.receipt_path.write_text(json.dumps(self.receipt))

    def test_real_launch_gate_and_exact_runtime_fixture_copy_without_adb(self):
        stage = self.directory / 'stage'
        stage.mkdir()
        with patch.object(trial.subprocess, 'check_output', side_effect=AssertionError('No ADB in host tests')):
            payload = trial.admit(self.archive, self.receipt_path, stage, 120)
        self.assertEqual(self.receipt['archive_sha256'], payload['evidence']['archive_sha256'])
        self.assertEqual(trial.launch.current_source_inputs(), payload['evidence']['source_inputs'])
        for name, expected in payload['hashes'].items():
            self.assertEqual(expected, trial.digest(payload['stage'] / name))
        self.assertTrue((payload['stage'] / 'fixtures/mv3-runtime/background.js').is_file())
        self.assertTrue((payload['stage'] / 'runtime/pen_browser').stat().st_mode & 0o111)
        self.assertFalse((payload['stage'] / 'assets/browser-log-upload.json').exists())

    def test_archive_tampering_fails_before_any_device_object(self):
        self.archive.write_bytes(self.archive.read_bytes() + b'tampered')
        stage = self.directory / 'stage'
        stage.mkdir()
        with patch.object(trial, 'Device') as device, self.assertRaisesRegex(ValueError, 'receipt'):
            trial.admit(self.archive, self.receipt_path, stage, 120)
        device.assert_not_called()

    @unittest.skipUnless(shutil.which('clang-18') and shutil.which('ld.lld-18') and
        Path('/srv/Pb-build/sdk/debian12-arm64').is_dir(), 'ARM64 host SDK unavailable')
    def test_post_admission_arm64_helper_compile_and_abi(self):
        stage = self.directory / 'arm64-stage'
        stage.mkdir()
        payload = trial.admit(self.archive, self.receipt_path, stage, 120)
        with patch.object(trial, 'Device') as device:
            evidence = trial.fixture_bridge.build_helper(payload['stage'])
        device.assert_not_called()
        binary = payload['stage'] / 'extension-fixture-http'
        self.assertTrue(trial.is_aarch64_elf(binary.read_bytes()[:64]))
        self.assertEqual(evidence['binary_sha256'], trial.digest(binary))
        self.assertEqual(evidence['source_sha256'], trial.digest(trial.fixture_bridge.SOURCE))
        self.assertIn('closure=true', evidence['abi_receipt'])

    def test_historical_source_mismatch_is_not_retrofitted(self):
        source = self.project / 'chromium/embedder/pen_browser_client.cc'
        original = source.read_bytes()
        try:
            source.write_bytes(original + b'\n// host-only stale-source control\n')
            stage = self.directory / 'stage'
            stage.mkdir()
            with self.assertRaisesRegex(ValueError, 'stale'):
                trial.admit(self.archive, self.receipt_path, stage, 120)
        finally:
            source.write_bytes(original)

    def test_hash_bound_runtime_symlink_is_still_refused(self):
        self.rewrite_modes(True)
        stage = self.directory / 'stage'
        stage.mkdir()
        with self.assertRaisesRegex(ValueError, 'regular files'):
            trial.admit(self.archive, self.receipt_path, stage, 120)

    def test_diagnostic_intent_and_timeout_cannot_be_inferred(self):
        for changes in (dict(diagnostics=False), dict(diagnostic_timeout_seconds=60)):
            receipt = dict(self.receipt, **changes)
            self.receipt_path.write_text(json.dumps(receipt))
            stage = self.directory / ('stage' + str(len(changes)) + str(receipt['diagnostics']))
            stage.mkdir(exist_ok=True)
            with self.assertRaisesRegex(ValueError, 'diagnostic|Diagnostic'):
                trial.admit(self.archive, self.receipt_path, stage, 120)


if __name__ == '__main__':
    unittest.main()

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
import contextlib
import copy
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import unittest

from native_process_sample import stat_identity
from native_task_pressure import command, decode, validate


class TaskPressureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='task-pressure-tests-')
        cls.root = Path(cls.temporary.name)
        project = Path(__file__).resolve().parents[2]
        cls.probe = cls.root/'task-pressure'; cls.target = cls.root/'pen_browser'
        flags = ['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-fno-pie', '-no-pie']
        sanitizer = ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        subprocess.run([*flags, *sanitizer, str(project/'tools/diagnostics/pen_task_pressure.c'), '-o', str(cls.probe)], check=True)
        subprocess.run([*flags, str(Path(__file__).with_name('task_pressure_owner_test.c')), '-pthread', '-o', str(cls.target)], check=True)
        parser = cls.root/'parser'
        subprocess.run([*flags, *sanitizer, str(Path(__file__).with_name('task_pressure_test.c')), '-o', str(parser)], check=True)
        cls.env = dict(os.environ, ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1')
        subprocess.run([str(parser)], check=True, env=cls.env, timeout=10)

    @classmethod
    def tearDownClass(cls): cls.temporary.cleanup()

    @contextlib.contextmanager
    def owner(self, *, busy=False):
        session = self.root/'session'; session.write_text('a'*32+'\n')
        target = subprocess.Popen([str(self.target), *(['busy'] if busy else [])], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(target.stdout.readline().strip(), 'ready')
            identity = stat_identity(Path(f'/proc/{target.pid}/stat').read_text())
            owners = [dict(role='browser', pid=target.pid, birth=identity['birth'])]
            args = [str(self.probe), '1000', '100', str(session), 'a'*32, str(self.root), 'owners',
                'browser', str(target.pid), identity['birth']]
            yield target, session, owners, args
        finally:
            if target.poll() is None:
                target.send_signal(signal.SIGCONT); target.terminate()
            target.communicate(timeout=3)

    def test_real_sampler_under_asan_ubsan_and_strict_wire_validation(self):
        with self.owner() as (target, session, owners, args):
            completed = subprocess.run(args, text=True, capture_output=True, env=self.env, timeout=5, check=True)
            self.assertEqual(completed.stderr, '')
            value = decode(completed.stdout); summary = validate(value, 'a'*32, owners, 1000, 100)
            self.assertTrue(summary['complete']); self.assertFalse(summary['performance_accepted'])
            self.assertGreaterEqual(summary['elapsed_ns'], 1_000_000_000)
            self.assertIn('Compositor', [task['kind'] for task in value['tasks']])
            self.assertEqual(target.poll(), None)
            for row in value['samples']:
                self.assertEqual(row['owners'][0]['state'], 'S')
                self.assertIsNotNone(row['memory_kb'])
                self.assertIsNotNone(row['vm_counters'])
            for mutate in (
                lambda v: v.update(session='b'*32),
                lambda v: v.update(complete=1),
                lambda v: v.update(extra=True),
                lambda v: v['owners'][0].update(pid=42),
                lambda v: v['tasks'][0].update(birth='1'),
                lambda v: v['samples'][0]['owners'][0].update(minor_faults=True),
                lambda v: v['samples'][0].update(memory_kb=[-1, 0]),
                lambda v: v['samples'][-1]['owners'][0].update(ticks=-1),
                lambda v: v['samples'][0]['tasks'][0].update(wchan='unsafe"symbol'),
                lambda v: v.update(finished_ns=v['started_ns']),
            ):
                bad = copy.deepcopy(value); mutate(bad)
                with self.assertRaises(AssertionError): validate(bad, 'a'*32, owners, 1000, 100)
            nullable = copy.deepcopy(value)
            for row in nullable['samples']:
                row.update(memory_kb=None, vm_counters=None, memory_psi_us=None)
                for task in row['tasks']:
                    if task: task.update(sched=None, wchan=None)
            validate(nullable, 'a'*32, owners, 1000, 100)
            with self.assertRaises(AssertionError): decode(completed.stdout[:-2]+',"version":1}')

    def test_invalid_initial_identity_and_arguments_never_emit_samples(self):
        with self.owner() as (_, session, owners, args):
            for index, bad in ((1, '0'), (2, '99'), (4, 'z'*32), (5, '/wrong'),
                               (7, 'unknown'), (8, '1'), (9, str(int(owners[0]['birth'])+1))):
                changed = args.copy(); changed[index] = bad
                result = subprocess.run(changed, text=True, capture_output=True, env=self.env, timeout=3)
                self.assertNotEqual(result.returncode, 0); self.assertEqual(result.stdout, '')
            session.write_text('b'*32)
            result = subprocess.run(args, text=True, capture_output=True, env=self.env, timeout=3)
            self.assertNotEqual(result.returncode, 0); self.assertEqual(result.stdout, '')

    def test_process_totals_are_not_reported_as_sleeping_main_thread_cpu(self):
        with self.owner(busy=True) as (_, _, owners, args):
            result = subprocess.run(args, text=True, capture_output=True, env=self.env, timeout=5, check=True)
            value = decode(result.stdout)
            validate(value, 'a'*32, owners, 1000, 100)
            main = next(i for i, t in enumerate(value['tasks']) if t['kind'] == 'main')
            compositor = next(i for i, t in enumerate(value['tasks']) if t['kind'] == 'Compositor')
            first, last = value['samples'][0], value['samples'][-1]
            process_ticks = last['owners'][0]['ticks']-first['owners'][0]['ticks']
            main_ticks = last['tasks'][main]['counts']['ticks']-first['tasks'][main]['counts']['ticks']
            worker_ticks = last['tasks'][compositor]['counts']['ticks']-first['tasks'][compositor]['counts']['ticks']
            self.assertGreater(process_ticks, 5)
            self.assertGreater(worker_ticks, 5)
            self.assertLess(main_ticks, process_ticks/4)

    def test_session_change_cancels_without_replacement_or_peer_mutation(self):
        with self.owner() as (target, session, owners, args):
            probe = subprocess.Popen(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env)
            time.sleep(.3)
            replacement = session.with_suffix('.new'); replacement.write_text('b'*32)
            replacement.replace(session)
            raw, errors = probe.communicate(timeout=3)
            self.assertEqual(probe.returncode, 5); self.assertEqual(errors, '')
            value = decode(raw); self.assertEqual(value['reason'], 'session_changed')
            self.assertFalse(validate(value, 'a'*32, owners, 1000, 100)['complete'])
            self.assertIsNone(target.poll())

    def test_owner_exit_and_signal_are_terminal_bounded_partial_diagnostics(self):
        for outcome in ('owner_changed_or_stopped', 'cancelled'):
            with self.subTest(outcome=outcome), self.owner() as (target, _, owners, args):
                probe = subprocess.Popen(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env)
                time.sleep(.3)
                if outcome == 'cancelled': probe.terminate()
                else:
                    target.terminate(); target.wait(timeout=2)
                raw, errors = probe.communicate(timeout=3)
                self.assertEqual(probe.returncode, 5); self.assertEqual(errors, '')
                value = decode(raw); self.assertEqual(value['reason'], outcome)
                self.assertFalse(validate(value, 'a'*32, owners, 1000, 100)['complete'])

    def test_command_has_fixed_budget_validated_ownership_and_no_shell_injection(self):
        owners = [dict(role='renderer', pid=42, birth='900')]
        args = ('/userdisk/pen-owned/task-pressure', 30000, 100,
            '/userdisk/owned/session', 'a'*32, '/userdisk/owned/runtime', owners)
        result = command(*args)
        self.assertTrue(result.startswith('/bin/timeout -s TERM -k 3 35 '))
        self.assertTrue(result.endswith('owners renderer 42 900'))
        for index, bad in ((0, '/tmp/probe'), (1, 61000), (2, 10), (3, '/userdisk/../session'),
                           (4, 'bad'), (5, '/userdisk/runtime\nunsafe')):
            changed = list(args); changed[index] = bad
            with self.assertRaises(AssertionError): command(*changed)
        with self.assertRaises(AssertionError): command(*args[:-1], owners+owners)


if __name__ == '__main__': unittest.main()

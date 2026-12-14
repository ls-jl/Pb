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
"""Actual RTLD_NEXT interposition, bounded output and diagnostic admission."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'chromium'))
from gbm_allocation_trace import LIBRARY, MARKER, MODE, SOURCE, verify_launch, verify_runtime


class AllocationTrace(unittest.TestCase):
    def test_actual_dynamic_loader_functions_and_threads(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            sdk = Path(os.environ.get('CHROMIUM_SDK_ROOT', '/srv/Pb-build/sdk')) / 'debian12-arm64'
            flags = ['cc', '-std=c11', '-g', '-O1', '-Wall', '-Wextra', '-Werror',
                     '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                     '-idirafter', str(sdk / 'usr/include')]
            fixture = PROJECT / 'chromium/tests/gbm-allocation-trace-test.c'
            subprocess.run([*flags, '-shared', '-fPIC', '-DPEN_TRACE_VENDOR', str(fixture),
                '-o', str(root / 'libvendor.so')], check=True)
            subprocess.run([*flags, '-shared', '-fPIC', str(PROJECT / SOURCE), '-ldl', '-pthread',
                '-o', str(root / 'trace.so')], check=True)
            subprocess.run([*flags, '-fno-pie', '-no-pie', str(fixture), '-L'+name,
                '-Wl,-rpath,'+name, '-lvendor', '-pthread', '-o', str(root / 'test')], check=True)
            asan = subprocess.check_output(['cc', '-print-file-name=libasan.so'], text=True).strip()
            env = dict(os.environ, LD_PRELOAD=asan+':'+str(root/'trace.so'),
                ASAN_OPTIONS='detect_leaks=1:abort_on_error=1', UBSAN_OPTIONS='halt_on_error=1')
            for arguments in ([], ['threads']):
                run = subprocess.run([str(root/'test'), *arguments], env=env, capture_output=True, text=True, timeout=15)
                self.assertEqual(run.returncode, 0, run.stderr)
                rows = [json.loads(s.removeprefix('Pen GBM allocation: ')) for s in run.stderr.splitlines()]
                self.assertEqual(len(rows), 64)
                self.assertEqual(sorted(r['sequence'] for r in rows), list(range(1, 65)))
                self.assertTrue(all(r['pid']>0 and r['time_ns']>0 for r in rows))
                if not arguments:
                    self.assertEqual([r['api'] for r in rows[:7]], ['create','modifiers','import','import','create','import','modifiers'])
                    self.assertEqual(rows[1]['modifiers'], [0, 0x00ffffffffffffff])
                    self.assertFalse(rows[1]['flags_known'])
                    self.assertEqual(rows[1]['modifier'], 0x00ffffffffffffff)
                    self.assertEqual((rows[1]['actual_width'], rows[1]['actual_height']), (568,1210))
                    self.assertFalse(rows[4]['success']);self.assertFalse(rows[5]['success'])
                    self.assertEqual(len(rows[6]['modifiers']), 8)
                    self.assertEqual(rows[6]['modifier_count'], 12)

    def test_payload_and_finite_gpu_launch_admission(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            verify_runtime(root, {})
            manifest = dict(gbm_allocation_trace=MODE, engine='pen_browser',
                distribution_variant='gpu-private', platform=dict(available='cooperative'),
                helper_inputs={SOURCE:'a'*64})
            with self.assertRaises(AssertionError):verify_runtime(root, manifest)
            (root/LIBRARY).parent.mkdir(parents=True)
            (root/LIBRARY).touch();(root/MARKER).write_text(MODE+'\n');(root/MARKER).chmod(0o644)
            verify_runtime(root, manifest)
            with self.assertRaises(AssertionError):verify_runtime(root, {})
            (root/MARKER).chmod(0o666)
            with self.assertRaises(AssertionError):verify_runtime(root, manifest)
            (root/MARKER).unlink();(root/MARKER).symlink_to(root/LIBRARY)
            with self.assertRaises(AssertionError):verify_runtime(root, manifest)
            for mode, diagnostic, timeout, override in [('off',True,60,''),('auto',False,60,''),('auto',True,0,''),('auto',True,3601,''),('auto',True,60,'off')]:
                with self.assertRaises(AssertionError):verify_launch(manifest,mode,diagnostic,timeout,override)
            verify_launch(manifest,'required',True,60)

    def test_actual_gpu_wrapper_diagnostic_is_fail_closed(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name);(root/'runtime').mkdir();(root/LIBRARY).parent.mkdir(parents=True)
            (root/'gpu/mali/lib').mkdir(parents=True)
            shutil.copy2(PROJECT/'chromium/runtime/gpu-launcher.sh',root/'runtime/gpu-launcher.sh')
            (root/'gpu/mali/lib/libmali.so.1').touch()
            exe=root/'pen_browser';exe.write_text('#!/bin/sh\nexit 0\n');exe.chmod(0o755)
            command=['sh',str(root/'runtime/gpu-launcher.sh'),str(exe),'--type=gpu-process']
            self.assertEqual(subprocess.run(command,capture_output=True).returncode,0)
            (root/MARKER).write_text(MODE+'\n')
            self.assertEqual(subprocess.run(command,capture_output=True).returncode,2)
            (root/LIBRARY).symlink_to(exe)
            self.assertEqual(subprocess.run(command,capture_output=True).returncode,2)


if __name__ == '__main__':unittest.main()

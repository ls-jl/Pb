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
import ast
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import native_profile_display as display


class ProfileDisplayTests(unittest.TestCase):
    def test_measured_oracles_keep_the_framework_keyboard_separate(self):
        expected = {'native': (568,1210,180,80), 'rotate90': (1210,568,270,44),
                    'rotate180': (568,1210,0,80), 'rotate270': (1210,568,90,44)}
        for mode, values in expected.items():
            geometry=display.profile_geometry(mode)
            self.assertEqual((geometry.width,geometry.height,geometry.rotation,geometry.toolbar),values)
        for mode in ('last','rotate45','',None,True):
            with self.assertRaises(AssertionError):display.profile_geometry(mode)
        # Execute the actual actor's keyboard assignment and tap body. A change
        # to use the rotated browser geometry here must fail this regression.
        source=Path(__file__).with_name('second_sku_platform_trial.py')
        method=next(node for node in ast.walk(ast.parse(source.read_text()))
                    if isinstance(node,ast.FunctionDef) and node.name=='check_profile_rounds')
        setup=[node for node in method.body if isinstance(node,ast.Assign) and
               any(isinstance(target,ast.Name) and target.id=='system_geometry' for target in node.targets)]
        tap=next(node for node in method.body if isinstance(node,ast.FunctionDef) and node.name=='system_tap')
        self.assertEqual(len(setup),1)
        code=compile(ast.fix_missing_locations(ast.Module(body=setup+[tap],type_ignores=[])),str(source),'exec')
        for mode in expected:
            calls=[]
            scope=dict(profile_geometry=display.profile_geometry,geometry=display.profile_geometry(mode),raw_inject=calls.append)
            exec(code,scope)
            scope['system_tap'](426,24)
            self.assertEqual(calls,['tap 141 1186'])

    def test_actual_stopped_setup_and_reentry_replace_only_the_owned_mode(self):
        with tempfile.TemporaryDirectory(prefix='profile display ') as directory:
            root=Path(directory);package=root/'8001237796221269'
            (package/'a/assets/browser-runtime').mkdir(parents=True)
            work=package/'data/browser/chromium';output=root/'evidence';output.mkdir()
            binary=root/'bin';binary.mkdir()
            pidof=binary/'pidof';pidof.write_text('#!/bin/sh\n[ -z "$TEST_ACTIVE_BROWSER" ] || printf "123\\n"\n')
            pidof.chmod(0o755)
            calls=[];active=False
            def shell(command):
                calls.append(command)
                return subprocess.check_output(['sh','-c',command],text=True,
                    env=dict(os.environ,PATH=str(binary)+os.pathsep+os.environ['PATH'],
                             TEST_ACTIVE_BROWSER='1' if active else '')).strip()
            def adb(operation,source,target):
                self.assertEqual(operation,'push');shutil.copyfile(source,target)
            with patch.object(display,'PROFILE_TEST_PACKAGE',str(package)):
                first=display.seed_stopped_display(shell,adb,output,str(work),'rotate90','start')
                self.assertEqual((work/'display-mode').read_text(),'rotate90\n')
                self.assertEqual(first['permissions'],'600');self.assertFalse(first['native_menu_selection'])
                unrelated=work/'browser.sqlite3';unrelated.write_bytes(b'retain user data')
                before=unrelated.stat()
                second=display.seed_stopped_display(shell,adb,output,str(work),'native','reentry','rotate90')
                self.assertEqual((work/'display-mode').read_text(),'native\n')
                self.assertEqual(second['previous'],'rotate90')
                self.assertEqual(unrelated.read_bytes(),b'retain user data')
                self.assertEqual((before.st_ino,before.st_size,before.st_mtime_ns),
                                 (unrelated.stat().st_ino,unrelated.stat().st_size,unrelated.stat().st_mtime_ns))
                with self.assertRaises(AssertionError):
                    display.seed_stopped_display(shell,adb,output,str(work),'rotate270','start','rotate90')
                active=True
                with self.assertRaises(subprocess.CalledProcessError):
                    display.seed_stopped_display(shell,adb,output,str(work),'rotate180','start','native')
                active=False
                (work/'display-mode').chmod(0o644)
                with self.assertRaises(AssertionError):
                    display.seed_stopped_display(shell,adb,output,str(work),'rotate180','start','native')
                (work/'display-mode').unlink();(work/'display-mode').symlink_to(unrelated)
                with self.assertRaises(subprocess.CalledProcessError):
                    display.seed_stopped_display(shell,adb,output,str(work),'rotate180','start')
                self.assertEqual(unrelated.read_bytes(),b'retain user data')
                self.assertFalse(list(work.glob('*.fixture-*')))
                for mode,label,previous,path in (('last','start',None,str(work)),
                    ('native','unknown',None,str(work)),('native','start','bad',str(work)),
                    ('native','start',None,str(root/'not-owned'))):
                    prior=len(calls)
                    with self.assertRaises(AssertionError):
                        display.seed_stopped_display(shell,adb,output,path,mode,label,previous)
                    self.assertEqual(len(calls),prior)

    def test_actor_refuses_display_modes_outside_the_profile_trial_before_adb(self):
        actor=Path(__file__).with_name('second_sku_platform_trial.py')
        for option in ('--profile-display-mode','--profile-reentry-mode'):
            done=subprocess.run([sys.executable,str(actor),'--serial','never-use-a-device',
                '--archive','/missing','--injector','/missing','--output','/missing',option,'rotate90'],
                text=True,capture_output=True,timeout=10)
            self.assertNotEqual(done.returncode,0)
            self.assertIn('isolated Profile/privacy trial',done.stderr)


if __name__=='__main__':unittest.main()

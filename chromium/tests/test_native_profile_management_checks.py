# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import ast
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

import native_profile_management_checks as checks


class ProfileManagementTests(unittest.TestCase):
    def test_direct_word_probe_uses_only_the_explicit_terminal_key(self):
        path=Path(__file__).with_name('native_profile_management_checks.py');tree=ast.parse(path.read_text())
        editor=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='edit')
        guard=next(n for n in editor.body if isinstance(n,ast.Assert) and ast.unparse(n.test).startswith('commit_word or'))
        assignment=next(n for n in editor.body if isinstance(n,ast.Assign) and any(
            isinstance(t,ast.Name) and t.id=='points' for t in n.targets))
        code=compile(ast.Module(body=[guard,assignment],type_ignores=[]),str(path),'exec')
        for system in (False,True):
            scope=dict(direct_word=True,commit_word=False,system_confirm=system,kind='new_profile',initial='',text='qa',KEYS=checks.KEYS)
            exec(code,scope)
            self.assertEqual(scope['points'],[checks.KEYS['q'],checks.KEYS['a'],(494,1050) if system else (426,24)])
            self.assertNotIn((280,1050),scope['points'])
            for key,value in [('direct_word',False),('kind','rename_profile'),('initial','q'),('text','q')]:
                with self.assertRaises(AssertionError):exec(code,{**scope,key:value})

    def test_word_commit_separator_is_not_assumed_to_be_a_literal_space(self):
        self.assertTrue(checks.valid_committed_units('qa',2))
        self.assertTrue(checks.valid_committed_units('qa',3))
        self.assertTrue(checks.valid_committed_units('',0))
        self.assertTrue(checks.valid_committed_units(checks.TWENTY,20))
        self.assertFalse(checks.valid_committed_units(checks.TWENTY,21))
        for text,units in [('qa',0),('qa',1),('qa',4),('',1),('q',True),('q','1')]:
            self.assertFalse(checks.valid_committed_units(text,units))

    def test_actual_key_plan_commits_words_without_claiming_preedit_support(self):
        points=checks.profile_key_points('DEFAULT','qa')
        self.assertEqual(points[:7],[(530,962)]*7)
        self.assertEqual(points[7:],[checks.KEYS['q'],checks.KEYS['a'],(280,1050),(426,24)])
        self.assertEqual(checks.profile_key_points(checks.TWENTY,''),[(530,962)]*20+[(426,24)])
        self.assertEqual(len(checks.profile_key_points(checks.TWENTY,checks.TWENTY+'q')),63)
        self.assertEqual(checks.profile_key_points('',checks.TWENTY)[:-1],
            [point for _ in range(20) for point in (checks.KEYS['q'],(280,1050))])
        for initial,text in [('中','q'),('q'*21,'q'),('','z'),('',True),('', 'q'*22)]:
            with self.assertRaises(AssertionError):checks.profile_key_points(initial,text)

    def test_panel_numbers_match_the_actual_production_cpp_enum(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'panels.cc';binary=root/'panels'
            source.write_text('#include "pen_ui_model.h"\n#include <iostream>\nint main(){'
                'std::cout<<int(pen::Panel::kProfiles)<<" "<<int(pen::Panel::kManageProfile)'
                '<<" "<<int(pen::Panel::kEdit);}\n')
            subprocess.run(['c++','-std=c++20','-I'+str(Path(__file__).resolve().parents[1]/'embedder'),
                str(source),'-o',str(binary)],check=True,timeout=20)
            self.assertEqual(subprocess.check_output([str(binary)],text=True),
                f'{checks.PROFILES_PANEL} {checks.MANAGE_PANEL} {checks.EDIT_PANEL}')

    def test_actual_reader_and_post_home_audit_never_write_and_reject_wrong_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory);data=work/'chromium';data.mkdir();db=data/'browser.sqlite3'
            with sqlite3.connect(db) as connection:
                connection.execute('CREATE TABLE profiles(id INTEGER PRIMARY KEY,name TEXT,is_default INTEGER)')
                connection.executemany('INSERT INTO profiles VALUES(?,?,?)',
                    [(row['id'],row['name'],row['is_default']) for row in checks.expected_rows()])
            db.chmod(0o600);calls=[]
            def shell(command):
                calls.append(command)
                if command.startswith('pidof '):return ''
                return subprocess.check_output(['sh','-c',command],text=True)
            before=db.read_bytes()
            self.assertEqual(checks.profile_rows(str(work),shell),checks.expected_rows())
            self.assertEqual(checks.audit_management(str(work),shell)['profiles'],8)
            self.assertEqual(db.read_bytes(),before)
            self.assertTrue(all('-readonly' in value for value in calls if value.startswith('sqlite3 ')))
            with sqlite3.connect(db) as connection:connection.execute('DELETE FROM profiles WHERE id=8')
            with self.assertRaises(AssertionError):checks.audit_management(str(work),shell)
            with self.assertRaises(AssertionError):checks.profile_rows(str(work),lambda command:'PROFILE_STATUS:5')
            with self.assertRaises(AssertionError):checks.audit_management(str(work),lambda command:'99')

    def test_actual_preflight_refuses_other_modes_before_device_access(self):
        source=Path(__file__).with_name('second_sku_platform_trial.py')
        tree=ast.parse(source.read_text())
        node=next(node for node in ast.walk(tree) if isinstance(node,ast.Assert) and
            ast.unparse(node.test).startswith('not args.profile_management_actions'))
        code=compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec')
        good=dict(profile_management_actions=True,profile_actions=True,gpu_actions=True,
            profile_first_party_cookie_actions=False,profile_display_mode=None,profile_reentry_mode=None)
        exec(code,dict(args=SimpleNamespace(**good)))
        for changes in ({'profile_actions':False},{'gpu_actions':False},
                {'profile_first_party_cookie_actions':True},{'profile_display_mode':'rotate90'},
                {'profile_reentry_mode':'native'}):
            with self.subTest(changes=changes),self.assertRaises(AssertionError):
                exec(code,dict(args=SimpleNamespace(**{**good,**changes})))


if __name__=='__main__':unittest.main()

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import unittest
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from native_ime_controls_checks import validate_control, validate_cancel, has_keyboard_hide_evidence
from native_ime_controls_checks import official_handoff_observation, official_handoff_finished
from native_ime_home_checks import arm_home_keyboard, check_home_keyboard
from native_ime_literal_checks import CASES as LITERALS, verify_unchanged


class ImeControlTests(unittest.TestCase):
    def test_official_same_page_terminal_and_release_are_independent(self):
        request = 'owned'
        panel = 'keyboard textarea panel observed id=owned'
        response = 'keyboard confirmed id=owned backend=textarea kind=web_input sequence=1'
        ack = 'keyboard completion id=owned status=confirmed detail=verified'
        rows = '\n'.join((panel, response, ack))
        sample = lambda log, current='', gate='1': official_handoff_observation(log, request, current, gate)
        visible = sample(panel, request, '0')
        self.assertTrue(visible['panel_seen'])
        self.assertIsNone(visible['page_hide'])
        self.assertTrue(official_handoff_finished(sample(rows), 'confirmed'))
        for invalid in (sample(panel), sample(response), sample(ack), sample(rows, 'next'),
                        sample(rows, None), sample(rows, request), sample(rows, '', '0'),
                        sample(rows, '', ''), sample(rows.replace('status=confirmed','status=cancelled')),
                        sample(rows.replace('id=owned','id=owned-next'))):
            self.assertFalse(official_handoff_finished(invalid, 'confirmed'), invalid)

    def test_literal_mode_rejects_incompatible_trials_before_touching_adb(self):
        actor=Path(__file__).with_name('miniapp_session_trial.py')
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);marker=root/'contacted-adb'
            adb=root/'adb';adb.write_text('#!/bin/sh\ntouch "'+str(marker)+'"\nexit 99\n');adb.chmod(0o755)
            base=[sys.executable,str(actor),'--serial','not-a-device','--archive',str(root/'missing.amr'),
                  '--output',str(root/'evidence'),'--ime-literal-actions']
            for extra in ([],['--ime-controls-actions','--rounds','1','--ime-backend','textarea'],
                    ['--ime-controls-actions','--rounds','1','--ime-limits-actions']):
                result=subprocess.run(base+extra,capture_output=True,text=True,timeout=5,
                    env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH']))
                self.assertNotEqual(result.returncode,0)
                self.assertIn('AssertionError',result.stderr)
                self.assertFalse(marker.exists())
                self.assertFalse((root/'evidence').exists())

    def test_unchanged_literal_requires_exact_text_and_no_native_mutation(self):
        for kind,text in LITERALS:
            before=dict(kind=kind,value=text,inputs=0,width=960,height=222)
            verify_unchanged(before,dict(before),kind,text)
            for key,wrong in (('value','inner'),('inputs',1),('height',266),('kind','other')):
                with self.subTest(kind=kind,key=key),self.assertRaises(AssertionError):
                    verify_unchanged(before,dict(before,**{key:wrong}),kind,text)

    def test_real_home_injector_refuses_non_key_targets_without_writing(self):
        source=Path(__file__).resolve().parents[2]/'tools/diagnostics/evdev_touch_injector.c'
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);binary=root/'injector';ordinary=root/'not-an-input-device'
            ordinary.write_bytes(b'unchanged')
            subprocess.run([os.environ.get('HOST_CC','cc'),'-std=c11','-O1','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-fno-omit-frame-pointer',str(source),'-o',str(binary)],check=True)
            for target,extra,expected in ((str(ordinary),[],1),('/dev/null',[],1),
                (str(root/'missing'),[],1),(str(ordinary),['extra'],2)):
                result=subprocess.run([str(binary),target,'home',*extra],capture_output=True,text=True,timeout=5,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                self.assertEqual(result.returncode,expected,result.stderr)
                self.assertNotIn('Sanitizer',result.stderr)
                self.assertEqual(ordinary.read_bytes(),b'unchanged')
                self.assertFalse((root/'missing').exists())

    def test_home_arming_requires_request_specific_real_keyboard_evidence(self):
        request={'id':'current','session':'a'*32,'kind':'web_input','text':'shadowq'}
        reads=0;injected=[];evidence={}
        def shell(command):
            nonlocal reads
            if command.endswith('/chromium.log'):
                reads+=1
                return '' if reads==1 else 'Pen keyboard request id=current'
            if '/requests/current.json' in command:return json.dumps(request)
            if '/input-enabled' in command:return '0'
            if 'YD_PEN_APP.log' in command:return 'keyboard backend ready backend=global evidence=page_hide id=current'
            raise AssertionError(command)
        pending=arm_home_keyboard(shell,injected.append,'/owned','a'*32,evidence)
        self.assertEqual(injected,['tap 257 510'])
        self.assertNotIn('text',pending)
        self.assertTrue(pending['real_keyboard_page_hide'])

    def test_home_rejects_duplicate_successful_or_uncleared_terminal(self):
        def run(line,clear='clear'):
            pending={'id':'current'}
            check_home_keyboard(lambda command:line if command.endswith('/chromium.log') else clear,'/owned',pending)
            return pending
        good='Pen keyboard completion id=current status=cancelled reason=window_destroyed'
        self.assertTrue(run(good)['request_cleared'])
        for bad in (good+'\n'+good,good.replace('cancelled','confirmed'),good.replace('current','old-owner')):
            with self.subTest(bad=bad),self.assertRaises(AssertionError):run(bad)
        with self.assertRaises(AssertionError):run(good,clear='still-present')

    def test_display_evidence_belongs_to_the_current_request_and_backend(self):
        line='keyboard backend ready backend=global evidence=page_hide id=current-owner\n'
        self.assertTrue(has_keyboard_hide_evidence(line,'current-owner','global'))
        for changed in ('keyboard backend ready backend=global evidence=page_hide',
            line.replace('current-owner','current-owner-extra'),line.replace('global','textarea'),
            line.replace('page_hide','input'),line.replace('current-owner','old-owner')):
            self.assertFalse(has_keyboard_hide_evidence(changed,'current-owner','global'))

    def test_native_result_requires_exact_text_trusted_edit_and_selection(self):
        value = dict(kind='password',value='alphaq',inputs=1,trusted=True,selected=True,width=960,height=222)
        validate_control(value,'password','alpha')
        for key, wrong in (('value','alpha'),('inputs',0),('trusted',False),('selected',False),('height',266)):
            altered = dict(value); altered[key] = wrong
            with self.subTest(key=key), self.assertRaises(AssertionError): validate_control(altered,'password','alpha')

    def test_cancel_cannot_change_text_or_dispatch_input(self):
        value = dict(kind='textarea',value='one\ntwoq',inputs=3,trusted=True,width=960,height=222)
        validate_cancel(value,dict(value))
        for key, wrong in (('value','one\ntwoqq'),('inputs',4),('kind','password'),('trusted',False)):
            altered = dict(value);altered[key] = wrong
            with self.subTest(key=key), self.assertRaises(AssertionError):validate_cancel(value,altered)

    def test_complete_text_equality_is_not_enough_for_rich_text(self):
        value=dict(kind='contenteditable',value='first secondq',inputs=1,trusted=True,
                   richPreserved=True,width=960,height=222)
        validate_control(value,'contenteditable','first second')
        value['richPreserved']=False
        with self.assertRaises(AssertionError):validate_control(value,'contenteditable','first second')
        before=dict(value,richPreserved=True)
        with self.assertRaises(AssertionError):validate_cancel(before,value)


if __name__ == '__main__': unittest.main()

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
import os
import json
from pathlib import Path
import shutil
import subprocess
import shlex
import tempfile
import unittest
from native_renderer_evidence import WIRE,decode_renderer,validate_renderer,observe_renderer,renderer_summary

ROOT=Path(__file__).resolve().parents[2]


class RendererEvidenceTests(unittest.TestCase):
    def test_rotated_log_shell_handles_missing_regular_and_linked_predecessors(self):
        session='a'*32
        raw=WIRE.pack(b'PNRS',1,96,1,510,1,42,99,43,1,88,session.encode(),1,123)
        owner=dict(pid='43',starttime='88')
        scope=dict(processes=[dict(pid=42,birth='99',role='browser')])
        event='browser renderer observed session='+session+' status=gpu generation=1 epoch=1 sequence=1\n'
        with tempfile.TemporaryDirectory(prefix='renderer log ') as temporary:
            current=Path(temporary)/'current';current.write_text('unrelated current log\n')
            previous=Path(temporary)/'previous'
            def shell(command):
                if command=='cat /owned/browser-session':return session
                if command=='stat -c %a:%u:%s /owned/browser-renderer':return '600:0:96'
                if command=='od -An -tx1 -v /owned/browser-renderer':return raw.hex()
                command=command.replace('/userdata/applog/YD_PEN_APP.log.0',shlex.quote(str(previous)))
                command=command.replace('/userdata/applog/YD_PEN_APP.log',shlex.quote(str(current)))
                return subprocess.check_output(['sh','-c',command],text=True,timeout=5)
            self.assertIsNone(observe_renderer(shell,'/owned',session,owner,scope,'gpu'))
            previous.write_text(event)
            result=observe_renderer(shell,'/owned',session,owner,scope,'gpu')
            self.assertEqual(result['miniapp_log_source'],'previous')
            previous.write_text(event+'x'*1048576)
            self.assertIsNone(observe_renderer(shell,'/owned',session,owner,scope,'gpu'))
            previous.unlink();previous.symlink_to(current)
            with self.assertRaises(subprocess.CalledProcessError):
                observe_renderer(shell,'/owned',session,owner,scope,'gpu')
            previous.unlink();previous.mkdir()
            with self.assertRaises(subprocess.CalledProcessError):
                observe_renderer(shell,'/owned',session,owner,scope,'gpu')

    def test_observer_can_join_rotated_log_without_accepting_another_sequence(self):
        session='a'*32
        raw=WIRE.pack(b'PNRS',1,96,1,510,1,42,99,43,1,88,session.encode(),1,123)
        owner=dict(pid='43',starttime='88')
        scope=dict(processes=[dict(pid=42,birth='99',role='browser')])
        event='browser renderer observed session='+session+' status=gpu generation=1 epoch=1 sequence=1\n'
        previous=event
        def shell(command):
            if command=='cat /owned/browser-session':return session
            if command=='stat -c %a:%u:%s /owned/browser-renderer':return '600:0:96'
            if command=='od -An -tx1 -v /owned/browser-renderer':return raw.hex()
            if '/userdata/applog/YD_PEN_APP.log.0' in command:return previous
            self.assertTrue(command.startswith('tail -c 1048576 '))
            return ''
        observed=observe_renderer(shell,'/owned',session,owner,scope,'gpu')
        self.assertTrue(observed['miniapp_jsapi_observed'])
        self.assertEqual(observed['miniapp_log_source'],'previous')
        for previous in ('',event.replace('sequence=1','sequence=10'),event.replace(session,'b'*32)):
            self.assertIsNone(observe_renderer(shell,'/owned',session,owner,scope,'gpu'))

    def test_ordinary_observer_requires_native_wire_and_matching_live_host_observation(self):
        session='a'*32
        owner=dict(pid='43',starttime='88')
        scope=dict(processes=[dict(pid=42,birth='99',role='browser')])
        def wire(**changes):
            fields=dict(kind=1,flags=510,browser=42,birth=99,parent=43,parent_birth=88,sequence=1,session=session)
            fields.update(changes)
            return WIRE.pack(b'PNRS',1,96,fields['kind'],fields['flags'],1,fields['browser'],fields['birth'],
                fields['parent'],1,fields['parent_birth'],fields['session'].encode(),fields['sequence'],123)
        raw=wire()
        log='browser renderer observed session='+session+' status=gpu generation=1 epoch=1 sequence=1\n'
        calls=[]
        def shell(command):
            calls.append(command)
            if command=='cat /owned/browser-session':return session
            if command=='stat -c %a:%u:%s /owned/browser-renderer':return '600:0:96'
            if command=='od -An -tx1 -v /owned/browser-renderer':return raw.hex()
            if command.startswith('if ') and '/userdata/applog/YD_PEN_APP.log.0' in command:return ''
            self.assertTrue(command.startswith('tail -c 1048576 '))
            return log
        result=observe_renderer(shell,'/owned',session,owner,scope,'gpu')
        self.assertEqual(bytes.fromhex(result['wire_hex']),raw)
        self.assertEqual(renderer_summary(result),('gpu','1','1','enabled','1'))
        self.assertTrue(result['miniapp_jsapi_observed'])
        self.assertEqual(calls.count('cat /owned/browser-session'),2)
        for wrong in ('',log.replace('sequence=1','sequence=10'),log.replace('a'*32,'b'*32)):
            log=wrong
            self.assertIsNone(observe_renderer(shell,'/owned',session,owner,scope,'gpu'))
        for changed in (dict(session='b'*32),dict(birth=100),dict(parent_birth=89),
                        dict(kind=3,flags=257)):
            raw=wire(**changed)
            with self.subTest(changed=changed),self.assertRaises(AssertionError):
                observe_renderer(shell,'/owned',session,owner,scope,'gpu')
        raw=wire(kind=0,flags=256)
        self.assertIsNone(observe_renderer(shell,'/owned',session,owner,scope,'gpu'))
        raw=b'bad wire'
        with self.assertRaises(AssertionError):observe_renderer(shell,'/owned',session,owner,scope,'gpu')
        for status in ('644:0:96','600:1:96','600:0:95'):
            with self.subTest(status=status),self.assertRaisesRegex(AssertionError,'Unsafe renderer'):
                observe_renderer(lambda command:session if command.startswith('cat ') else status,
                    '/owned',session,owner,scope,'gpu')

    def test_c_wire_with_scoped_clang_bounds_annotations(self):
        with tempfile.TemporaryDirectory() as temporary:
            executable=Path(temporary)/'wire'
            subprocess.run(['clang-18','-std=c11','-Wall','-Wextra','-Werror','-Wunsafe-buffer-usage',
                '-I'+str(ROOT/'chromium/shared'),'-c',str(ROOT/'chromium/tests/renderer_wire_c_test.c'),
                '-o',str(Path(temporary)/'wire.o')],check=True,timeout=15)
            # The host provides GCC's sanitizer runtime, not Clang's runtime.
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-pie','-no-pie','-I'+str(ROOT/'chromium/shared'),
                str(ROOT/'chromium/tests/renderer_wire_c_test.c'),'-o',str(executable)],check=True,timeout=15)
            subprocess.run([str(executable)],check=True,timeout=5)

    def test_actual_native_producer_reader_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary);runtime=directory/'runtime';runtime.mkdir(mode=0o700)
            (runtime/'var').mkdir(mode=0o700)
            executable=runtime/'browser-supervisor'
            subprocess.run(['c++','-std=c++20','-O1','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                '-I'+str(ROOT/'chromium/embedder'),'-I'+str(ROOT/'chromium/shared'),
                '-I'+str(ROOT/'jsapi/src/jsapi_browser'),
                str(ROOT/'chromium/tests/renderer_evidence_test.cc'),
                str(ROOT/'chromium/embedder/pen_renderer_evidence.cc'),str(ROOT/'chromium/embedder/pen_exit.cc'),
                str(ROOT/'jsapi/src/jsapi_browser/BrowserRendererStatus.cpp'),
                str(ROOT/'jsapi/src/jsapi_browser/BrowserSpawn.cpp'),
                str(ROOT/'jsapi/src/jsapi_browser/BrowserProcessIdentity.cpp'),
                '-Wl,--wrap=fsync','-o',str(executable)],check=True,timeout=40)
            shutil.copy2(executable,runtime/'pen_browser')
            raw=subprocess.check_output([str(executable),'--wire'],timeout=5)
            decoded=decode_renderer(raw)
            self.assertEqual(decoded['status'],'gpu')
            owner=dict(pid='43',starttime='88')
            scope=dict(processes=[dict(pid=42,birth='99',role='browser')])
            log='browser renderer observed session='+'a'*32+' status=gpu generation=1 epoch=1 sequence=1\n'
            self.assertTrue(validate_renderer(decoded,'a'*32,owner,scope,'gpu',log)['miniapp_jsapi_observed'])
            for wrong in ('',log.replace('sequence=1','sequence=2'),log.replace('a'*32,'b'*32)):
                with self.assertRaises(AssertionError):validate_renderer(decoded,'a'*32,owner,scope,'gpu',wrong)
            for offset in (0,4,6,8,15,48):
                invalid=bytearray(raw);invalid[offset]=255
                with self.assertRaises(AssertionError):decode_renderer(invalid)
            result=subprocess.run([str(executable),str(runtime)],capture_output=True,text=True,timeout=15,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(result.returncode,0,(result.stdout,result.stderr))
            value=json.loads(next(line.removeprefix('RENDERER_JSON=') for line in result.stdout.splitlines()
                if line.startswith('RENDERER_JSON=')))
            self.assertTrue(value['presented'] and value['hardware'] and value['gpu_compositing_enabled'])
            self.assertEqual((value['status'],value['driver'],value['sequence']),('gpu','mali-g52','1'))
            self.assertTrue(value['observed_us'].isdecimal() and value['age_us'].isdecimal())


if __name__=='__main__':unittest.main()

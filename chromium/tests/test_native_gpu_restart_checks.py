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
import copy
import ast
from pathlib import Path
import shlex
import tempfile
from types import SimpleNamespace
import unittest
from native_gpu_restart_checks import generation_records,validate_transition,validate_renderer_identity,validate_webgl_scanout
from native_renderer_evidence import WIRE,decode_renderer
import second_sku_platform_trial


class NativeGpuRestartEvidenceTest(unittest.TestCase):
    session='a'*32

    def test_scanout_requires_the_real_fixture_color_and_geometry(self):
        image=SimpleNamespace(size=(568,1210),getpixel=lambda point:(40,102,179))
        self.assertEqual(len(validate_webgl_scanout(image)['points']),5)
        for pixel in ((40,245,245),(40,179,102),(40,102,179,255),(40,107,179)):
            with self.subTest(pixel=pixel),self.assertRaises(AssertionError):
                validate_webgl_scanout(SimpleNamespace(size=(568,1210),getpixel=lambda point:pixel))
        with self.assertRaisesRegex(AssertionError,'geometry'):
            validate_webgl_scanout(SimpleNamespace(size=(1210,568)))

    def test_renderer_must_match_current_generation_and_both_process_births(self):
        identity=dict(session=self.session,generation=2,browser=dict(pid='23',birth='100'),
            owner=dict(pid='20',starttime='80'))
        observed=dict(session=self.session,generation=2,browser_pid=23,browser_birth='100',
            supervisor_pid=20,supervisor_birth='80',miniapp_jsapi_observed=True)
        validate_renderer_identity(observed,identity)
        for key,value in (('session','b'*32),('generation',1),('browser_pid',24),
                ('browser_birth','99'),('supervisor_pid',21),('supervisor_birth','79'),
                ('miniapp_jsapi_observed',False)):
            with self.subTest(key=key),self.assertRaises(AssertionError):
                validate_renderer_identity({**observed,key:value},identity)

    def test_actual_collector_rechecks_new_sequence_until_the_real_log_matches(self):
        source=Path(second_sku_platform_trial.__file__)
        function=next(node for node in ast.walk(ast.parse(source.read_text()))
            if isinstance(node,ast.FunctionDef) and node.name=='renderer_observer')
        def packet(sequence):
            return WIRE.pack(b'PNRS',1,96,1,510,1,42,99,43,1,88,b'a'*32,sequence,10000)
        with tempfile.TemporaryDirectory() as directory:
            attempt=[0]
            def shell(command):
                if command.startswith('stat '):return '600:0:96'
                if command.startswith('od '):return packet(attempt[0]).hex()
                self.assertEqual(command,'tail -n 1000 /userdata/applog/YD_PEN_APP.log')
                return '' if attempt[0]==1 else 'browser renderer observed session='+'a'*32+' status=gpu generation=1 epoch=1 sequence=2\n'
            def wait(predicate,label,seconds):
                self.assertEqual(seconds,5)
                for index in (1,2):
                    attempt[0]=index;value=predicate()
                    if value:return value
                self.fail(label)
            namespace=dict(work='/owned',q=shlex.quote,shell=shell,wait=wait,
                capture=lambda name:None,Image=SimpleNamespace(open=lambda path:SimpleNamespace(convert=lambda mode:
                    SimpleNamespace(size=(568,1210),getpixel=lambda point:(40,102,179)))),
                args=SimpleNamespace(output=Path(directory)))
            exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec'),namespace)
            identity=dict(session='a'*32,generation=1,owner=dict(pid='43',starttime='88'))
            scope=dict(processes=[dict(pid=42,birth='99',role='browser')])
            value=namespace['renderer_observer'](identity,'gpu',scope)
            self.assertEqual(attempt[0],2)
            self.assertEqual(value['sequence'],'2');self.assertTrue(value['miniapp_jsapi_observed'])
            target=Path(directory)/'renderer-generation-1.bin'
            self.assertEqual(decode_renderer(target.read_bytes())['sequence'],'2')
            self.assertEqual(target.stat().st_mode&0o777,0o600)

    def test_exact_native_receipts_not_preference_text(self):
        prefix='Pen generation completed: session='+self.session
        line=prefix+' generation=1 browser_code=73 result=73 presented=1 released=1'
        record=generation_records('preference=off\n'+line+'\n',self.session)[0]
        self.assertEqual(record,dict(generation=1,browser_code=73,result=73,presented=True,released=True))
        for bad in (line+' extra',line+'\n'+line,line.replace('generation=1','generation=2')):
            with self.subTest(bad=bad),self.assertRaises(AssertionError):generation_records(bad,self.session)
        self.assertEqual(generation_records(line,'b'*32),[])

    def test_ready_with_same_session_is_not_sufficient_for_restart(self):
        before=dict(session=self.session,owner={'pid':'20','starttime':'80'},generation=1,
                    browser={'pid':'21','birth':'90'},weston={'pid':'22','birth':'91'})
        after={**before,'generation':2,'browser':{'pid':'23','birth':'100'},'weston':{'pid':'24','birth':'101'}}
        receipt=dict(generation=1,browser_code=73,result=73,presented=True,released=True)
        validate_transition(before,after,receipt)
        for key,value in (('session','b'*32),('owner',{'pid':'25','starttime':'80'}),
                          ('generation',1),('generation',3),('browser',before['browser']),('weston',before['weston'])):
            candidate=copy.deepcopy(after);candidate[key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):validate_transition(before,candidate,receipt)
        for key,value in (('browser_code',75),('result',93),('presented',False),('released',False)):
            candidate={**receipt,key:value}
            with self.subTest(key=key),self.assertRaises(AssertionError):validate_transition(before,after,candidate)


if __name__=='__main__':unittest.main()

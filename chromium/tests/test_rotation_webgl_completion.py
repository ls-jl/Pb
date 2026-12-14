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
"""Run the production checker against production JS with controlled GL/CDP IO."""
import ast
import copy
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import miniapp_rotation_trial as trial


class FixtureCDP:
    def __init__(self):
        self.process=subprocess.Popen(['node',str(Path(__file__).with_suffix('.mjs')),'--cdp'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)

    def exchange(self,request):
        self.process.stdin.write(json.dumps(request)+'\n');self.process.stdin.flush()
        return json.loads(self.process.stdout.readline())

    def call(self,method,params):return self.exchange(dict(method=method,params=params))

    def close(self):
        self.process.stdin.close();self.process.wait(timeout=5)
        error=self.process.stderr.read();self.process.stdout.close();self.process.stderr.close()
        assert self.process.returncode==0,error


class CompletionTests(unittest.TestCase):
    def setUp(self):
        self.client=FixtureCDP();self.addCleanup(self.client.close)

    def observe(self,previous=None,client=None):
        return trial.observe_webgl_completion(client or self.client,previous)

    def test_actual_js_completes_distinct_before_and_after_capture_and_new_session(self):
        before=self.observe();after=self.observe(before)
        self.assertNotEqual(before['completion']['nonce'],after['completion']['nonce'])
        self.assertEqual(after['completion']['sequence'],2)
        fresh=FixtureCDP()
        try:
            restarted=self.observe(client=fresh)
            self.assertEqual(restarted['completion']['sequence'],1)
            self.assertNotIn(restarted['completion']['nonce'],
                [before['completion']['nonce'],after['completion']['nonce']])
        finally:fresh.close()

    def test_missing_api_and_unverified_first_frame_are_rejected(self):
        for expression in ('delete window.rotationGPUChallenge','rotationGPU.verified=false'):
            with self.subTest(expression=expression):
                client=FixtureCDP()
                try:
                    client.call('Runtime.evaluate',dict(expression=expression,returnByValue=True))
                    with self.assertRaises(AssertionError):self.observe(client=client)
                finally:client.close()

    def test_actual_js_stale_readback_error_and_loss_fail_first_or_after_capture(self):
        for after_capture in (False,True):
            for fault in ('stale','badBlue','error','errorOnDraw','errorOnRestore','loss'):
                with self.subTest(after_capture=after_capture,fault=fault):
                    client=FixtureCDP()
                    try:
                        previous=self.observe(client=client) if after_capture else None
                        client.exchange(dict(fault=fault))
                        with self.assertRaises(AssertionError):self.observe(previous,client)
                    finally:client.close()

    def test_restored_context_is_still_rejected(self):
        self.client.exchange(dict(fault='loss'));self.client.exchange(dict(fault='restore'))
        with self.assertRaises(AssertionError):self.observe()

    def test_production_checker_rejects_missing_stale_wrong_and_malformed_cdp_values(self):
        baseline=self.observe()
        def mutated(change):
            class Client:
                def call(inner,method,params):
                    reply=self.client.call(method,params)
                    change(reply['result']['value'])
                    return reply
            return Client()
        changes=[
            lambda value:value.pop('completion'),
            lambda value:value['completion'].update(nonce='f'*32),
            lambda value:value['completion'].update(sequence=True),
            lambda value:value['completion'].update(sequence=1),
            lambda value:value['completion'].update(pixels=[[255,0,0,255]]*2),
            lambda value:value['completion'].update(pixels=[[True,0,0,255],[0,255,0,255]]),
            lambda value:value['completion'].update(restored=[255,0,0,255]),
            lambda value:value['gpu'].pop('contextLosses'),
            lambda value:value['gpu'].update(contextLosses=1),
            lambda value:value['gpu'].update(contextRestores=1),
            lambda value:value['gpu'].update(webglErrors=1),
            lambda value:value['gpu'].update(webglErrors=False),
            lambda value:value['gpu'].update(contextLost=True),
            lambda value:value['gpu'].update(error='failure'),
            lambda value:value['gpu'].update(renderer='softpipe'),
            lambda value:value['gpu'].update(verified=False),
        ]
        for change in changes:
            with self.subTest(change=change),self.assertRaises(AssertionError):
                self.observe(baseline,mutated(change))
        class Stale:
            def call(inner,method,params):return dict(result=dict(value=copy.deepcopy(baseline)))
        with self.assertRaises(AssertionError):self.observe(baseline,Stale())
        for reply in ({},{'result':None},{'result':{}},{'result':{'value':None}},
                {'exceptionDetails':{},'result':{'value':baseline}}):
            class Missing:
                def call(inner,method,params):return reply
            with self.subTest(reply=reply),self.assertRaises(AssertionError):self.observe(client=Missing())

    def test_actual_check_calls_fresh_witness_on_both_sides_of_capture(self):
        self.run_check_boundary()

    def test_actual_check_rejects_failure_before_capture_or_in_post_capture_observation(self):
        for after_capture in (False,True):
            with self.subTest(after_capture=after_capture):self.run_check_boundary(after_capture)

    def run_check_boundary(self,fail_after_capture=None):
        client=FixtureCDP();self.addCleanup(client.close)
        tree=ast.parse(Path(trial.__file__).read_text())
        main=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='main')
        check=copy.deepcopy(next(node for node in main.body if isinstance(node,ast.FunctionDef) and node.name=='check'))
        # Keep the production GPU witness blocks and capture boundary, replacing only IO.
        blocks=[node for node in check.body if isinstance(node,ast.If) and ast.unparse(node.test)=='args.gpu_actions']
        first=copy.deepcopy(blocks[0]);second=copy.deepcopy(blocks[1])
        second.body=second.body[:next(i for i,node in enumerate(second.body)
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='browser' for t in node.targets))]
        statements=[first,ast.Expr(ast.Call(ast.Name('capture',ast.Load()),[],[])),second]
        module=ast.fix_missing_locations(ast.Module(body=statements,type_ignores=[]))
        events=[]
        def witness(previous=None):
            events.append('witness')
            if fail_after_capture is not None and (previous is not None)==fail_after_capture:
                client.exchange(dict(fault='stale'))
            return self.observe(previous,client)
        def progress(read_page):
            events.append('progress')
            def frames(seconds):
                self.assertEqual(seconds,1)
                for _ in range(11):client.exchange(dict(fault='frame'))
            with patch.object(trial.time,'sleep',side_effect=frames):
                return trial.observe_webgl_progress(read_page)
        def read_page():
            return client.call('Runtime.evaluate',dict(expression='({gpu:window.rotationGPU})',returnByValue=True))['result']['value']
        from types import SimpleNamespace
        scope=dict(args=SimpleNamespace(gpu_actions=True),mode='native',current=dict(session='new-session'),
            evidence={},observe_webgl_progress=progress,read_page=read_page,gpu_completion=witness,
            capture=lambda:events.append('capture'),shell=lambda _: 'gpu',q=lambda x:x,WORK='/owned')
        code=compile(module,str(trial.__file__),'exec')
        if fail_after_capture is not None:
            with self.assertRaises(AssertionError):exec(code,scope)
            expected=['progress','witness','capture','progress','witness'] if fail_after_capture else ['progress','witness']
            self.assertEqual(events,expected)
            rows=scope['evidence'].get('webgl_observer_checks',[])
            self.assertEqual(len(rows),int(fail_after_capture))
            return
        exec(code,scope)
        self.assertEqual(events,['progress','witness','capture','progress','witness'])
        rows=scope['evidence']['webgl_observer_checks']
        self.assertEqual([row['completion']['completion']['sequence'] for row in rows],[1,2])


if __name__=='__main__':unittest.main()

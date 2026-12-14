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
import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import native_rtc_stats_iterator_checks as checks


def held(kind='exhausted'):
    return dict(version=1,kind=kind,count=400,phase='held',trusted=True,error='',reports=800,held=800,
        uniqueStamps=[400,400],peersClosed=True,mediaCaptureUsed=False,sent=8,echoed=8,
        visibleMin=3,visibleMax=4,width=568,height=1130,verified=False)


class StatsIteratorChecks(unittest.TestCase):
    def test_held_contract_rejects_cached_incomplete_untrusted_or_live_sources(self):
        checks.validate_held(held(),'exhausted',(568,1130))
        for key,value in [('version',True),('held',799),('reports',799),('uniqueStamps',[399,400]),
            ('peersClosed',False),('trusted','true'),('phase','collecting'),('mediaCaptureUsed',True),
            ('kind','partial'),('width',960),('error','cached'),('visibleMin',0)]:
            with self.subTest(key=key),self.assertRaises(AssertionError):checks.validate_held({**held(),key:value},'exhausted',(568,1130))

    def test_actual_preflight_is_exclusive_before_archive_or_device_access(self):
        path=Path(__file__).with_name('miniapp_rotation_trial.py');tree=ast.parse(path.read_text())
        node=next(n for n in ast.walk(tree) if isinstance(n,ast.Assert) and ast.unparse(n.test).startswith('not args.stats_iterator_kind'))
        flags={n.attr:False for n in ast.walk(node) if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id=='args'}
        good={**flags,'stats_iterator_kind':'exhausted','device_profile':'y07','gpu_actions':True,'fixture_directory':Path('/owned')}
        code=compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec');exec(code,dict(args=SimpleNamespace(**good)))
        for change in ({'device_profile':'x7-landscape'},{'gpu_actions':False},{'media_actions':True},{'chrome_actions':True},{'performance_actions':True}):
            with self.assertRaises(AssertionError):exec(code,dict(args=SimpleNamespace(**{**good,**change})))

    def test_actual_controller_collects_once_after_close_and_does_not_retry_failure(self):
        for kind in ('exhausted','partial'):
            for failure in (False,True):
                with self.subTest(kind=kind,failure=failure),tempfile.TemporaryDirectory() as directory:
                    state={**held(kind),'phase':'ready'};calls=[];result={};page_closed=[]
                    class Client:
                        def __init__(self,url):self.url=url
                        def close(self):page_closed.append(self.url)
                        def call(self,name,params=None):
                            calls.append((self.url,name,params))
                            if name=='Page.navigate':return {}
                            if name=='SystemInfo.getProcessInfo':return dict(processInfo=[dict(type='renderer',id=51)])
                            if name=='Runtime.getHeapUsage':return dict(usedSize=1000,totalSize=2000,embedderHeapUsedSize=500,backingStorageSize=100)
                            if name=='Memory.getAllTimeSamplingProfile' or name=='Memory.getSamplingProfile':return dict(profile=dict(samples=[],modules=[]))
                            if name in ('Memory.startSampling','Memory.stopSampling'):return {}
                            if name=='HeapProfiler.collectGarbage':
                                assert state['peersClosed'] and state['phase']=='held'
                                if failure:raise RuntimeError('queued, connection lost')
                                return {}
                            if name=='Runtime.evaluate':
                                expression=params['expression']
                                if expression=='window.verifyStatsIterators()':state['verified']=True;value=True
                                elif expression=='window.releaseStatsIterators()':state.update(phase='released',held=0);value=True
                                else:value=copy.deepcopy(state)
                                return dict(result=dict(value=value))
                            raise AssertionError(name)
                    def shell(command):
                        if '/browser-session' in command:return 'owned'
                        if '/gpu-profile' in command:return 'gpu'
                        if command.startswith('readlink '):return '/runtime/pen_browser'
                        if command.startswith('cat /proc/51/stat'):
                            fields=['S']+['0']*19;fields[19]='99';return '51 (pen_browser) '+' '.join(fields)
                        raise AssertionError(command)
                    def get_json(url):return [dict(type='page',webSocketDebuggerUrl='page')] if url.endswith('/json/list') else dict(webSocketDebuggerUrl='browser')
                    def inject(*args):state['phase']='held'
                    with patch('cdp_client.Client',Client),patch('cdp_client.get_json',get_json),\
                            patch('native_capture_frame_checks.capture_sources_idle',return_value=True),patch.object(checks.time,'sleep'):
                        action=lambda:checks.run_checks('http://owned',kind,shell,'/runtime','/work',
                            dict(session='owned',width=568,height=1210,toolbar=80),inject,Path(directory),result)
                        if failure:
                            with self.assertRaises(RuntimeError):action()
                        else:action()
                    native=result['rtc_stats_iterator']['native_samples']
                    self.assertEqual(sum(name=='HeapProfiler.collectGarbage' for _,name,_ in calls),1)
                    self.assertFalse(native['no_forced_gc']);self.assertTrue(native['stopped'])
                    self.assertTrue(native['collection_diagnostic']['requested'])
                    self.assertEqual(native['collection_diagnostic']['completed'],not failure)
                    self.assertIn('page',page_closed)
                    self.assertEqual(result['rtc_stats_iterator'].get('accepted'),None if failure else 'component-behavior-only')
                    self.assertFalse(result['rtc_stats_iterator']['memory_reduction_accepted'])


if __name__=='__main__':unittest.main()

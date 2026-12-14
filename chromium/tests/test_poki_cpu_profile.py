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
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch

from poki_cpu_profile import PokiCPUProfile,observer_script,sample_rows,sanitize,summarize

SESSION='a'*32


def node(identity,name,script='1',children=(),url='https://private.invalid/?secret=private-user-text'):
    return dict(id=identity,children=list(children),callFrame=dict(functionName=name,scriptId=script,url=url,
        lineNumber=0,columnNumber=0))


def profile():
    return dict(startTime=100,endTime=300,nodes=[node(1,'(root)','0',[2,4,5,6,7]),
        node(2,'private-user-text','42',[3]),node(3,'findByName','9'),node(4,'(garbage collector)','0'),
        node(5,'(program)','0'),node(6,'private-user-text','7',url='wasm://wasm/module'),
        node(7,'ordinary JS','9')],samples=[3,4,5,6,7],timeDeltas=[10,20,30,40,50])


class CPUProfileTests(unittest.TestCase):
    def test_function_binding_uses_retained_object_location_without_debugger_or_source_reads(self):
        client=Mock();client.call.return_value=dict(internalProperties=[dict(name='[[FunctionLocation]]',
            value=dict(type='object',subtype='internal#location',value=dict(scriptId='42',lineNumber=1,columnNumber=2)))])
        self.assertEqual(observer_script(client,'owned-object'),'42')
        client.call.assert_called_once_with('Runtime.getProperties',dict(objectId='owned-object',ownProperties=True,
            accessorPropertiesOnly=False,generatePreview=False))
        for location in ({},dict(scriptId='bad',lineNumber=0,columnNumber=0),
                         dict(scriptId='42',lineNumber=True,columnNumber=0)):
            client.call.return_value['internalProperties'][0]['value']['value']=location
            with self.assertRaises(AssertionError):observer_script(client,'owned-object')

    def test_frames_are_anonymized_and_helper_calls_are_charged_to_observer_ancestry(self):
        value=sanitize(profile(),SESSION,100,'42')
        text=json.dumps(value)
        for private in ('private-user-text','private.invalid','secret','findByName','ordinary JS'):
            self.assertNotIn(private,text)
        rows=sample_rows(value)
        self.assertEqual([r['at_us'] for r in rows],[110,130,160,200,250])
        self.assertEqual([r['kind'] for r in rows],['observer_chain','gc','unresolved_program','wasm_url_hint_chain','script_unclassified'])
        self.assertEqual(value['tail_unobserved_us'],50)
        self.assertEqual(summarize(value,125,200)['by_kind'],dict(gc=1,unresolved_program=1,wasm_url_hint_chain=1))
        self.assertTrue(summarize(value)['observer_nodes_present'])
        self.assertFalse(value['performance_accepted'])
        data=profile();data['nodes'][-1]['callFrame'].update(scriptId='0',functionName='')
        self.assertEqual(sample_rows(sanitize(data,SESSION,100,'42'))[-1]['kind'],'unresolved_frame')

    def test_signed_inspector_script_ids_remain_unresolved_and_protocol_double_clocks_stay_exact(self):
        for script in ('-1','-2',str(-2**31),'0'):
            data=profile();data['nodes'][-1]['callFrame'].update(scriptId=script,functionName='')
            data.update(startTime=100.0,endTime=300.0)
            value=sanitize(data,SESSION,100,'42')
            self.assertIs(type(value['start_us']),int)
            self.assertEqual(sample_rows(value)[-1]['kind'],'unresolved_frame')
        for script in ('-0','+1','1.0',str(-2**31-1),str(2**31)):
            data=profile();data['nodes'][-1]['callFrame']['scriptId']=script
            with self.assertRaises(AssertionError):sanitize(data,SESSION,100,'42')
        for stamp in (True,float('nan'),100.5):
            data=profile();data['startTime']=stamp
            with self.assertRaises(AssertionError):sanitize(data,SESSION,100,'42')

    def test_malformed_trees_clocks_samples_or_ids_are_not_repaired(self):
        for mutate in (
            lambda p:p.update(timeDeltas=[1]),lambda p:p.update(timeDeltas=[10,20,-1,40,50]),
            lambda p:p.update(timeDeltas=[100]*5),lambda p:p.update(endTime=True),
            lambda p:p['samples'].__setitem__(0,True),lambda p:p['samples'].__setitem__(0,999),
            lambda p:p['nodes'][0]['children'].append(2),lambda p:p['nodes'][2]['children'].append(1),
            lambda p:p['nodes'][2]['children'].append(4),lambda p:p['nodes'].append(node(9,'disconnected')),
            lambda p:p['nodes'][2]['callFrame'].update(scriptId='secret'),
        ):
            data=profile();mutate(data)
            with self.assertRaises(AssertionError):sanitize(data,SESSION,100,'42')
        with self.assertRaises(AssertionError):sanitize(profile(),SESSION,True,'42')

    def test_standard_name_hints_do_not_override_observer_ancestry_or_claim_api_binding(self):
        data=profile();data['nodes'][2]['callFrame']['functionName']='drawElements'
        data['nodes'][6]['callFrame']['functionName']='stepSimulation'
        value=sanitize(data,SESSION,100,'42')
        rows=sample_rows(value)
        self.assertEqual(rows[0]['kind'],'observer_chain')
        self.assertEqual(rows[-1]['kind'],'physics_name_hint_chain')
        self.assertNotIn('stepSimulation',json.dumps(value))

    def test_initial_profiler_enumeration_gap_is_not_weighted_as_the_first_sample_cpu(self):
        data=profile();data['endTime']=4_000_000
        data['timeDeltas'][0]=3_600_000
        value=sanitize(data,SESSION,100,'42');report=summarize(value)
        self.assertEqual(report['initial_unobserved_us'],3_600_000)
        self.assertEqual(report['max_post_first_interval_us'],50)
        self.assertEqual(report['by_kind']['observer_chain'],1)
        self.assertEqual(sum(report['by_kind'].values()),5)

    def make(self,path):
        client=Mock()
        client.call.side_effect=lambda method,params=None:dict(profile=profile()) if method=='Profiler.stop' else {}
        guard=Mock();clock=Mock(side_effect=[99000,111000,299000,311000])
        return PokiCPUProfile(client,path,SESSION,100,'42',guard,clock),client,guard

    def test_explicit_low_rate_capture_binds_native_clock_and_closes_its_profiler(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'profile.json';capture,client,guard=self.make(path)
            capture.start();receipt=capture.finish();capture.close()
            client.call.assert_any_call('Profiler.setSamplingInterval',dict(interval=10000))
            self.assertEqual([c.args[0] for c in client.call.call_args_list],
                ['Profiler.enable','Profiler.setSamplingInterval','Profiler.start','Profiler.stop','Profiler.disable'])
            stored=json.loads(path.read_text())
            self.assertEqual(stored['native_offset_bounds_ns'],[-1000,11000])
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            self.assertFalse(receipt['performance_accepted']);self.assertFalse(receipt['raw_retained'])
            self.assertEqual(guard.call_count,4);client.close.assert_called_once()

    def test_stale_owner_deadline_or_bad_stop_cannot_publish_or_keep_sampling(self):
        for mode in ('owner','deadline','stop'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/'profile.json';capture,client,guard=self.make(path)
                capture.start()
                if mode=='owner':guard.side_effect=RuntimeError('stale owner')
                if mode=='stop':
                    def reply(method,params=None):
                        if method=='Profiler.stop':raise RuntimeError('stop failed')
                        return {}
                    client.call.side_effect=reply
                with patch('poki_cpu_profile.time.monotonic',return_value=capture.started+(31 if mode=='deadline' else 20)):
                    with self.assertRaises((RuntimeError,AssertionError)):capture.finish()
                self.assertFalse(path.exists());client.call.assert_any_call('Profiler.disable')
                client.close.assert_called_once()


if __name__=='__main__':unittest.main()

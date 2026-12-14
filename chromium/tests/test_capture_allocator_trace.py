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
from capture_allocator_trace import CaptureAllocatorTrace,allocator_summaries


def event(pid=41,uid='0x0',size=4096,at=11):
    scalar=lambda number:dict(type='scalar',units='bytes',value=format(number,'x'))
    return dict(ph='v',pid=pid,id=uid,ts=at,args=dict(dumps=dict(allocators={
        'malloc':dict(attrs=dict(size=scalar(size))),
        'malloc/allocated_objects':dict(attrs=dict(size=scalar(size//2))),
        'malloc/partitions':dict(attrs=dict(size=scalar(size)))})))


def marked(rows,labels=('idle',)):
    markers=[dict(ts=index*20+at,args=dict(sync_id=f'pen-capture-memory-{label}-{edge}'))
        for index,label in enumerate(labels) for edge,at in [('begin',10),('end',20)]]
    return json.dumps(dict(traceEvents=markers+rows))


class AllocatorTests(unittest.TestCase):
    def test_real_parser_keeps_pid_guid_and_parent_child_counters_separate(self):
        rows=[event(pid=42,size=99999),event(),event(uid='0x1',size=8192,at=31)]
        result=allocator_summaries(marked(rows,('idle','end')),dict(idle='0x10',end='0x11'),'41')
        self.assertFalse(result['complete'])
        self.assertEqual(result['exported_dump_ids'],dict(idle='0x0',end='0x1'))
        self.assertEqual(result['dumps']['idle']['malloc']['size']['value'],4096)
        self.assertEqual(result['dumps']['idle']['malloc/allocated_objects']['size']['value'],2048)
        self.assertEqual(result['dumps']['idle']['malloc/partitions']['size']['value'],4096)
        for fault in ('missing','guid','pid','float-pid','duplicate','invalid','units'):
            bad=copy.deepcopy(rows)
            if fault=='missing':bad=bad[:1]
            elif fault=='guid':bad.append(event(uid='0x12'))
            elif fault=='pid':bad[1]['pid']=True
            elif fault=='float-pid':bad[1]['pid']=41.0
            elif fault=='duplicate':bad.append(event(size=8192))
            elif fault=='invalid':bad[1]['args']['dumps']['allocators']['malloc']['attrs']['size']['value']='nan'
            else:del bad[1]['args']['dumps']['allocators']['malloc']
            with self.subTest(fault=fault),self.assertRaises(AssertionError):
                allocator_summaries(marked(bad),dict(idle='0x10'),'41')
        for fault in ('missing','duplicate','outside'):
            data=json.loads(marked([event()]))
            if fault=='missing':data['traceEvents'].pop(0)
            elif fault=='duplicate':data['traceEvents'].append(copy.deepcopy(data['traceEvents'][0]))
            else:data['traceEvents'][-1]['ts']=21
            with self.subTest(marker_fault=fault),self.assertRaises(AssertionError):
                allocator_summaries(json.dumps(data),dict(idle='0x10'),'41')
        data=json.loads(marked(rows,('idle','end')))
        data['traceEvents'][2]['ts']=15
        with self.assertRaisesRegex(AssertionError,'Overlapping'):
            allocator_summaries(json.dumps(data),dict(idle='0x10',end='0x11'),'41')

    def test_trace_is_explicit_bounded_gc_free_and_closes_stream_before_export(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'allocator.json';browser=Mock()
            browser.call.side_effect=[{},{},dict(success=True,dumpGuid='0x10'),{}]
            trace=CaptureAllocatorTrace(browser,path,'41');trace.dump('idle')
            config=browser.call.call_args_list[0].args[1]['traceConfig']
            self.assertEqual(config['traceBufferSizeInKb'],4096)
            self.assertEqual(config['memoryDumpConfig'],dict(triggers=[]))
            self.assertFalse(browser.call.call_args_list[2].args[1]['deterministic'])
            self.assertEqual(browser.call.call_args_list[2].args[1]['levelOfDetail'],'light')
            with self.assertRaises(AssertionError):trace.dump('idle')
            data=marked([event()]).encode()
            with patch('capture_allocator_trace.read_trace_stream',return_value=data) as read:
                result=trace.finish()
            read.assert_called_once_with(browser,limit=16*1024*1024)
            self.assertEqual(path.read_bytes(),data);self.assertEqual(path.stat().st_mode&0o777,0o600)
            self.assertFalse(result['complete']);self.assertTrue(result['no_forced_gc'])
            browser.close.assert_called_once()
            with self.assertRaises(AssertionError):trace.finish()

    def test_failure_preserves_raw_evidence_but_never_reports_success_or_overwrites(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'allocator.json';browser=Mock();trace=CaptureAllocatorTrace(browser,path,'41')
            trace.dumps={'idle':'0x10'}
            with patch('capture_allocator_trace.read_trace_stream',return_value=b'{"traceEvents":[]}'),self.assertRaises(AssertionError):trace.finish()
            self.assertTrue(path.exists());browser.close.assert_called_once()
            other=Mock()
            with self.assertRaises(AssertionError):CaptureAllocatorTrace(other,path,'41')
            other.call.assert_not_called();other.close.assert_called_once()
            second=Mock();trace=CaptureAllocatorTrace(second,Path(root)/'lost.json','41')
            with patch('capture_allocator_trace.read_trace_stream',side_effect=RuntimeError('Trace reports lost events')),self.assertRaises(RuntimeError):trace.finish()
            self.assertFalse((Path(root)/'lost.json').exists());second.close.assert_called_once()
            self.assertEqual(trace.failure,dict(stage='export',kind='RuntimeError',reason='Trace reports lost events'))


if __name__=='__main__':unittest.main()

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
"""Parser refusal fixtures; real C serializer/worker is tested by the client suite."""
import copy
import json
import unittest
from native_alpha_trace import read_alpha_trace,analyze_alpha_trace


class AlphaTraceTests(unittest.TestCase):
    def fixture(self):
        meta=dict(version=2,trace_ns=1000,stopped_ns=200000000,count=2,dropped=0,invalid=0)
        rows=[]
        for index,(seq,sent,observed,cpu) in enumerate(((1,2000,12000,1000),(2,20000,40000000,None))):
            rows.append(dict(trace_ns=1000,index=index,sequence=seq,sent_ns=sent,observed_ns=observed,
                expired=int(seq==2),received_ns=sent+100,mapped_ns=sent+200,synced_ns=sent+300,
                scanned_ns=sent+4000,ended_ns=sent+4100,completed_ns=sent+4200,cpu_ns=cpu))
        return meta,rows

    def encode(self,meta,rows):
        return 'Pen alpha timing meta: '+json.dumps(meta)+'\n'+''.join(
            'Pen alpha timing row: '+json.dumps(r)+'\n' for r in rows)

    def test_partition_and_unknown_cpu(self):
        m,r=self.fixture();t=read_alpha_trace(self.encode(m,r),1000,200000000);v=analyze_alpha_trace(t)
        self.assertEqual((v['samples'],v['expired'],v['cpu_known'],v['cpu_unknown']),(2,1,1,1))
        self.assertIsNotNone(v['phases']['reply_to_parent'])
        self.assertIsNone(read_alpha_trace('old uninstrumented log',1000,200000000))
        m['count']=0;self.assertEqual(analyze_alpha_trace(read_alpha_trace(self.encode(m,[])))['samples'],0)

    def test_bad_or_mixed_data_refused(self):
        meta,rows=self.fixture()
        for key,value in (('version',1),('count',3),('dropped',1),('invalid',1),('stopped_ns',100)):
            bad={**meta,key:value}
            with self.subTest(meta=key),self.assertRaises(AssertionError):read_alpha_trace(self.encode(bad,rows))
        for key,value in (('mapped_ns',0),('received_ns',1),('scanned_ns',2**64),('sequence',True),
                          ('cpu_ns',2**64-1),('cpu_ns',50000),('expired',1),('observed_ns',999)):
            bad=copy.deepcopy(rows);bad[0][key]=value
            with self.subTest(row=key,value=value),self.assertRaises(AssertionError):read_alpha_trace(self.encode(meta,bad))
        with self.assertRaises(AssertionError):read_alpha_trace(self.encode(meta,rows)+self.encode(meta,rows))
        with self.assertRaises(AssertionError):read_alpha_trace('Pen alpha timing row: '+json.dumps(rows[0])+'\n')
        with self.assertRaises(AssertionError):read_alpha_trace(self.encode(meta,rows),1000,200000001)


if __name__=='__main__':unittest.main()

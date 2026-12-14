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
import unittest
from native_input_pipeline import join_input_presentations,POST,FINISH
from analyze_physical_scroll_trace import decode_graphics,decode_inputs,optional_id


class InputPipelineTests(unittest.TestCase):
    def test_real_trace_decoders_preserve_ids_absence_and_active_window(self):
        self.assertEqual(optional_id('-1'),str((1<<64)-1))
        self.assertIsNone(optional_id('[NULL]'));self.assertIsNone(optional_id(''))
        for value in ('1.0','1e3',str(1<<64)):
            with self.subTest(value=value),self.assertRaises(AssertionError):optional_id(value)
        rows=[dict(ts='100',step=POST,display='4294967296',backend='4294967300'),
              dict(ts='200',step=FINISH,display='4294967296',backend='[NULL]')]
        decoded=decode_graphics(rows)
        self.assertEqual(decoded[0],dict(ts=100,step=POST,display='4294967296',backend=4294967300))
        self.assertNotIn('backend',decoded[1])
        events=[dict(id=str(i),ts=str(i*100),type='FIRST_GESTURE_SCROLL_UPDATE',display='[NULL]') for i in range(1,5)]
        self.assertEqual(decode_inputs(events,150,300),[
            dict(id=i,ts=i*100,type='FIRST_GESTURE_SCROLL_UPDATE',display=None) for i in (2,3)])
        events[1]['type']='[NULL]'
        with self.assertRaisesRegex(AssertionError,'recorded type'):decode_inputs(events,150,300)

    def data(self):
        graphics=[];records=[];inputs=[]
        for i in range(8):
            for step,at in ((POST,100+i*100),(FINISH,300+i*100)):
                graphics.append(dict(display=str(i),backend=i+100,step=step,ts=at))
            records.append(dict(serial=i+1,client_serial=i+10,client_ns=150+i*100,atomic_done_ns=200+i*100))
            inputs.append(dict(id=i,display=str(i),type='FIRST_GESTURE_SCROLL_UPDATE',ts=50+i*100))
        return graphics,records,inputs

    def test_explicit_flow_and_constant_serial_relation_not_nearest_time(self):
        graphics,records,inputs=self.data()
        # A later post overlaps this native receipt. Full serial consistency,
        # not the nearest prior post timestamp, selects the correct frame.
        graphics[2]['ts']=140
        result=join_input_presentations(graphics,records,inputs)
        self.assertEqual(result['serial_offset'],90)
        self.assertEqual(result['coverage']['FIRST_GESTURE_SCROLL_UPDATE']['matched'],8)
        self.assertEqual(result['generated_to_kms']['FIRST_GESTURE_SCROLL_UPDATE']['p95_ms'],.00015)

    def test_unlinked_and_outside_events_remain_explicit(self):
        graphics,records,inputs=self.data()
        inputs += [dict(id=20,display=None,type='GESTURE_SCROLL_UPDATE',ts=400),
            dict(id=21,display='outside',type='GESTURE_SCROLL_UPDATE',ts=400)]
        result=join_input_presentations(graphics,records,inputs)
        self.assertEqual(result['coverage']['GESTURE_SCROLL_UPDATE'],dict(total=2,no_display_id=1,outside_native_trace=1,matched=0))
        self.assertNotIn('GESTURE_SCROLL_UPDATE',result['generated_to_kms'])

    def test_missing_duplicate_ambiguous_and_nonchronological_evidence_fail(self):
        data=self.data();cases=[]
        g,r,i=copy.deepcopy(data);g.pop();cases.append((g,r,i))
        g,r,i=copy.deepcopy(data);g.append(g[0]);cases.append((g,r,i))
        g,r,i=copy.deepcopy(data);r[3]['client_serial']+=100;cases.append((g,r,i))
        g,r,i=copy.deepcopy(data);i[0]['ts']=999999;cases.append((g,r,i))
        g,r,i=copy.deepcopy(data);i.append(i[0]);cases.append((g,r,i))
        for case in cases:
            with self.assertRaises(AssertionError):join_input_presentations(*case)

    def test_more_than_one_serial_offset_is_not_guessed(self):
        _,records,inputs=self.data()
        graphics=[dict(display=str(i),backend=i+100,step=step,ts=at)
            for i in range(9) for step,at in ((POST,1),(FINISH,10000))]
        with self.assertRaisesRegex(AssertionError,'ambiguous'):
            join_input_presentations(graphics,records,inputs)


if __name__=='__main__':unittest.main()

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
"""Host checks for the strict cross-site results reader."""
import copy
import unittest
from summarize_renderer_uid import summarize


def fixture(mode):
    uids = [58720,58721,58722] if mode in ('split','warm') else [58720]*3
    data = dict(visible='visible', width=981, height=272, fps=50, score=9, p95=30)
    procs = {}
    for i,uid in enumerate(uids,1):
        ids = ' '.join([str(uid)]*4)
        exe = 'pen_seed' if mode=='warm' else 'pen_browser'
        procs[str(i)] = (f'/runtime/{exe}\nUid: {ids}\nGid: {ids}\nGroups:\nNoNewPrivs: 1\n'
                         'CapBnd: 0\nCapPrm: 0\nCapEff: 0\nCapInh: 0')
    return dict(mode=mode, inputs={'fixture':'test','runtime/pen_seed':'test'}, proof=[1,2], browser=1,
                marks={'pb-uid-top':2,'pb-uid-child':3}, proc=procs, uids=uids,
                scroll=data, game=dict(data), pss='1\n2\n3', pss_kib=6,
                status='workload-pass', cleaned=True)


class ReportTest(unittest.TestCase):
    def test_prewarm_requires_actual_seed(self):
        for mode in ('base','split'):
            result=summarize([fixture(mode)]*3,[fixture('warm')]*3)
            self.assertIn('warm',result['memory_mib'])
        wrong=fixture('warm')
        wrong['proc']['3']=fixture('split')['proc']['3']
        with self.assertRaises(ValueError):
            summarize([fixture('base')]*3,[fixture('warm'),wrong,fixture('warm')])

    def test_controls(self):
        for mode in ('base','direct'):
            result=summarize([fixture(mode)]*3,[fixture('split')]*3)
            self.assertEqual(result['memory_mib']['median_change_percent'],0)

    def test_bad_samples(self):
        for change in (dict(cleaned=False), dict(inputs={}), dict(proof=[1,3]),
                       dict(marks={'pb-uid-top':2,'pb-uid-child':2}),
                       dict(proc=fixture('base')['proc'],uids=[58720]*3),
                       dict(pss_kib=7), dict(status='identity-pass')):
            candidate=copy.deepcopy(fixture('split'))
            candidate.update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                summarize([fixture('base')]*3,[candidate]+[fixture('split')]*2)


if __name__=='__main__':
    unittest.main()

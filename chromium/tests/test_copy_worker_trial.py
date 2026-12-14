#!/usr/bin/env python3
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
"""Evidence parser tests; synthetic rows are not hardware acceptance."""
import copy
import json
import unittest
from copy_worker_trial import summarize,idle_rga


class CopyEvidence(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(kind='worker_pattern',sequence=i+1,width=w,height=h,transparent=bool(i%2),
            version=2,completion='readiness' if i%2 else 'sync-compat',single_completion=True,
            all_pixel_words_equal=True,source_unchanged=True,worker_pid=123,mali_absent=True,
            direct_scan_sync_ns=8_000_000,copy_ipc_ns=2_000_000,cached_scan_sync_ns=1_000_000)
            for i,(w,h) in enumerate([g for g in ((568,1210),(1210,568),(960,266)) for _ in range(6)])]
        self.retirement=dict(kind='worker_retirement',version=2,worker_pid=123,pending_callbacks=20,
            fixed_deadline=True,stopped_before_request=True,exit_confirmed=True,pins_released_after_exit=True,no_respawn=True)

    def text(self,rows,retirement=None):
        return '\n'.join(json.dumps(row,separators=(',',':')) for row in [*rows,self.retirement if retirement is None else retirement])

    def test_complete(self):
        result=summarize(self.text(self.rows))
        self.assertEqual(result['native_direct_mean_ms'],8)
        self.assertEqual(result['native_worker_and_cached_mean_ms'],3)

    def test_reject(self):
        for field,value in (('sequence',1),('worker_pid',456),('width',266),('all_pixel_words_equal',False),
            ('source_unchanged',False),('mali_absent',False),('transparent','false'),('copy_ipc_ns',0),('cached_scan_sync_ns',True),
            ('completion','sync-compat'),('single_completion',False),('version',1)):
            with self.subTest(field=field):
                rows=copy.deepcopy(self.rows);rows[1][field]=value
                with self.assertRaises(AssertionError):summarize(self.text(rows))
        for rows in (self.rows[:-1],self.rows+self.rows[:1],[]):
            with self.assertRaises(AssertionError):summarize(self.text(rows))
        for key,value in (('version',1),('worker_pid',124),('pending_callbacks',True),('fixed_deadline',False),
            ('stopped_before_request',False),('exit_confirmed',False),('pins_released_after_exit',False),('no_respawn',False)):
            with self.subTest(key=key),self.assertRaises(AssertionError):
                summarize(self.text(self.rows,{**self.retirement,key:value}))

    def test_resources(self):
        mm='rga_mm dump:\nbuffer count = 0\n====';work='rga internal request dump:\nrequest count = 0\n===='
        self.assertEqual(idle_rga(mm,work),dict(buffers=0,requests=0))
        for a,b in (('',work),(mm,''),(mm.replace('= 0','= 1'),work),(mm,work.replace('= 0','= 3'))):
            with self.assertRaises(AssertionError):idle_rga(a,b)


if __name__=='__main__':unittest.main()

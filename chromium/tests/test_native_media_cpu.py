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
from native_media_cpu import parse_threads,summarize_cpu,shared_region_backing,summarize_video_intervals


class CpuSnapshots(unittest.TestCase):
    def test_presented_intervals_are_bounded_and_include_slow_frames(self):
        value={'capacity':2048,'overflow':False,'intervals_ms':[1000/30]*600}
        self.assertAlmostEqual(summarize_video_intervals(value)['fps'],30)
        value['intervals_ms'][-100:]=[100]*100
        self.assertEqual(summarize_video_intervals(value)['interval_p95_ms'],100)
        for bad in ({**value,'overflow':True},{**value,'intervals_ms':[0]*600},
                {**value,'intervals_ms':[33]*20},{**value,'intervals_ms':[float('nan')]*600}):
            with self.assertRaises(AssertionError):summarize_video_intervals(bad)
    def test_shared_regions_report_flash_and_ram_without_leaking_names(self):
        raw='100-200 rw-s 0 1:1 1 /dev/shm/.org.chromium.Chromium.abc (deleted)\n'
        raw+='200-300 rw-s 0 2:2 2 /userdisk/private/tmp/.org.chromium.Chromium.def (deleted)\n'
        raw+='300-400 rw-s 0 3:3 3 /userdisk/private/cookies.sqlite\n'
        self.assertEqual(shared_region_backing(raw),{'tmpfs_regions':1,'other_regions':1})
        raw=b'100-200 rw-s 0 1:1 1 /dev/shm/.org.chromium.Chromium.\xaa (deleted)\n'.decode('utf-8','surrogateescape')
        self.assertEqual(shared_region_backing(raw),{'tmpfs_regions':1,'other_regions':0})
    def stat(self,tid,name,birth,ticks):
        fields=['S']+['0']*21;fields[19]=birth;fields[11]=str(ticks)
        return str(tid)+' ('+name+') '+' '.join(fields)

    def test_thread_identity_and_spaces_are_preserved(self):
        row=parse_threads(self.stat(10,'Media worker)', '99',100))['10']
        self.assertEqual(row['name'],'Media worker)');self.assertEqual(row['ticks'],100)
        for bad in ('','10 (incomplete)',self.stat(10,'worker','99',1)+'\n'+self.stat(10,'worker','99',2)):
            with self.assertRaises(AssertionError):parse_threads(bad)

    def test_retained_process_totals_and_reused_threads(self):
        before={'at':1,'processes':{},'threads':{}}
        for index,role in enumerate(('renderer','gpu','weston')):
            pid=str(index);before['processes'][pid]={'birth':'99','ticks':10,'role':role}
            before['threads'][pid]={pid:{'birth':'99','ticks':5,'name':role+' main'}}
        after=copy.deepcopy(before);after['at']=3
        for pid in after['processes']:
            after['processes'][pid]['ticks']+=100;after['threads'][pid][pid]['ticks']+=80
        result=summarize_cpu([before,after],100)
        self.assertEqual([row['cpu_one_core_percent'] for row in result['processes']],[50]*3)
        self.assertEqual(result['top_threads'][0]['cpu_one_core_percent'],40)
        after['threads']['0']['0']['birth']='100'
        self.assertEqual(len(summarize_cpu([before,after],100)['top_threads']),2)
        after['processes']['1']['birth']='100'
        with self.assertRaises(AssertionError):summarize_cpu([before,after],100)
        with self.assertRaises(AssertionError):summarize_cpu([before,after],0)


if __name__=='__main__':unittest.main()

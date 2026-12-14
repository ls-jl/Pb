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
from native_memory_residency import summarize_residency


class ResidencyTests(unittest.TestCase):
    def process(self,role,pss,anon,file,shmem):
        return dict(role=role,Pss=pss,Rss=pss*2,Pss_Anon=anon,Pss_File=file,Pss_Shmem=shmem,
            Private_Clean=pss,Private_Dirty=pss,Anonymous=anon*2)

    def sample(self,at,processes):
        return {'at':at,'processes':{str(i):p for i,p in enumerate(processes)},
            'pss_kb':sum(p['Pss'] for p in processes)}

    def test_disjoint_classes_and_overlapping_counters_are_not_double_counted(self):
        a=self.process('browser',1024,512,256,256)
        b=self.process('renderer',2048,1024,768,256)
        report=summarize_residency([self.sample(1,[a,b]),self.sample(2,[b,a])])
        self.assertTrue(report['available'])
        self.assertEqual(report['group']['median_mib']['Pss'],3)
        self.assertEqual(report['group']['median_mib']['Private_Clean'],3)
        self.assertEqual(report['group']['median_mib']['Private_Dirty'],3)
        self.assertEqual(report['roles']['renderer']['median_mib']['Pss'],2)

    def test_same_sample_sums_not_sums_of_independent_medians(self):
        samples=[self.sample(at,[self.process('browser',a,a,0,0),self.process('renderer',b,b,0,0)])
            for at,a,b in ((1,1024,1024),(2,1024,4096),(3,4096,1024))]
        report=summarize_residency(samples)
        self.assertEqual(report['group']['median_mib']['Pss'],5)
        self.assertEqual(sum(r['median_mib']['Pss'] for r in report['roles'].values()),2)
        self.assertEqual(report['group']['first_mib']['Pss'],2)

    def test_missing_kernel_counters_are_unavailable_not_zero(self):
        sample=self.sample(1,[self.process('browser',1024,512,512,0)])
        del sample['processes']['0']['Pss_Shmem']
        report=summarize_residency([sample])
        self.assertFalse(report['available']);self.assertEqual(report['missing_fields'],['Pss_Shmem'])
        self.assertNotIn('group',report)

    def test_invalid_values_accounting_clocks_and_roles_fail_closed(self):
        base=self.sample(1,[self.process('browser',1024,512,512,0)])
        for key,value in (('Pss_File',-1),('Rss',True),('Pss_Anon',0),('role','https://private.invalid'),('role',None)):
            sample=copy.deepcopy(base);sample['processes']['0'][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):summarize_residency([sample])
        for samples in ([],[base,base],[{**base,'at':float('nan')}],[{**base,'processes':{}}],[{**base,'pss_kb':2}]):
            with self.assertRaises(ValueError):summarize_residency(samples)
        missing=copy.deepcopy(base);del missing['processes']['0']['Pss']
        with self.assertRaises(ValueError):summarize_residency([missing])

    def test_process_role_absence_is_reported_not_zero_filled(self):
        a=self.process('browser',1024,512,512,0)
        b=self.process('utility',2048,1024,1024,0)
        report=summarize_residency([self.sample(1,[a,b]),self.sample(2,[a])])
        self.assertEqual(report['roles']['utility']['samples_present'],1)
        self.assertEqual(report['roles']['utility']['median_mib']['Pss'],2)

    def test_kernel_rounding_tolerance_is_bounded(self):
        for difference in (4,5):
            sample=self.sample(1,[self.process('browser',1024,512,512-difference,0)])
            if difference==4:
                self.assertEqual(summarize_residency([sample])['group']['median_mib']['Pss'],1)
            else:
                with self.assertRaises(ValueError):summarize_residency([sample])


if __name__=='__main__':unittest.main()

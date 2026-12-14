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
from compare_sync_file_performance import validate_inputs,compare_values,FLAG

class SyncFileComparison(unittest.TestCase):
    def inputs(self):
        old=dict(archive_sha256='old',runtime_manifest_sha256='old',gpu_mode='auto')
        new=dict(old,archive_sha256='new',runtime_manifest_sha256='new')
        path='/tmp/pen-m150-'+('a'*12)+'-control.staging/'
        a=dict(distribution_variant='gpu-private',engine='pen_browser',unstripped_content_sha256='a'*64,
            release_accepted=False,sandbox_accepted=False,wayland_sync_file=False,
            files=[],launcher_inputs=dict(wayland_sync_file=False,source='fixed'),
            helper_toolchain=dict(commands=[['cc','-o',path+'gpu/mali/lib/libpen-mali-gbm-compat.so'],
                ['c++','/p/chromium/runtime/pen-supervisor.cc','-o',path+'browser-supervisor']]))
        b=copy.deepcopy(a);b['wayland_sync_file']=True;b['launcher_inputs']['wayland_sync_file']=True
        b['helper_toolchain']['commands'][1].insert(1,FLAG)
        af=dict(pen_browser='same',**{'browser-supervisor':'old','lib/mali':'same'})
        bf=dict(af,**{'browser-supervisor':'new'})
        return old,new,a,b,af,bf

    def test_only_the_supervisor_opt_in_may_differ(self):
        values=self.inputs();validate_inputs(*values)
        cases=[]
        for index,path,value in ((1,('gpu_mode',),'off'),(3,('wayland_sync_file',),False),
                (3,('unstripped_content_sha256',),'b'*64),(5,('lib/mali',),'changed')):
            bad=copy.deepcopy(values);target=bad[index]
            for key in path[:-1]:target=target[key]
            target[path[-1]]=value;cases.append(bad)
        bad=copy.deepcopy(values);bad[3]['helper_toolchain']['commands'][1].append('-DOTHER');cases.append(bad)
        bad=copy.deepcopy(values);bad[3]['helper_toolchain']['commands'][0].insert(1,FLAG);cases.append(bad)
        for bad in cases:
            with self.subTest(bad=bad),self.assertRaises(AssertionError):validate_inputs(*bad)

    def test_native_only_gates_never_accept_the_whole_migration(self):
        old=dict(page_fps=30,page_p95_ms=35,kms_fps=29,kms_p95_ms=67,
            stable_pss_swap_mib=300,peak_pss_swap_mib=330,cpu_one_core_percent=150)
        result=compare_values(old,old)
        self.assertTrue(result['native_warm_screen_passed'])
        self.assertFalse(result['absolute_frame_p95_passed']);self.assertFalse(result['migration_accepted'])
        for key,value in (('kms_fps',26),('page_fps',26),('kms_p95_ms',71),('peak_pss_swap_mib',350)):
            changed=dict(old,**{key:value})
            self.assertFalse(compare_values(old,changed)['native_warm_screen_passed'])
        for value in (float('nan'),float('inf'),0):
            with self.assertRaises(AssertionError):compare_values(old,dict(old,kms_fps=value))

if __name__=='__main__':unittest.main()

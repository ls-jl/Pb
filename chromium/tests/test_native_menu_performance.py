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

from native_menu_performance_checks import active_commits, summarize_round
from compare_menu_performance import compare_metrics, validate_inputs, summarize_receipt


class MenuPerformanceTests(unittest.TestCase):
    def test_traced_menu_can_never_be_promoted_by_untraced_comparison(self):
        receipt=dict(archive_sha256='a',device_profile='y07',restored=True,test_app_absent=True,
            owned_modules_remaining='',kernel_taint='0',outcome='verified-four-direction-native-cpu',
            modes=[{'mode':mode,'menu_performance':{}} for mode in ('native','rotate90','rotate180','rotate270')])
        for trial in ({'native_trace_enabled':True,'rounds':[]},
                {'rounds':[{'frame_trace':{}}]},{'rounds':[{'trace_summary':{}}]}):
            receipt['modes'][0]['menu_performance']=trial
            with self.subTest(trial=trial),self.assertRaisesRegex(AssertionError,'Traced diagnostic'):
                summarize_receipt(receipt,dict(archive_sha256='a',gpu_mode='off'))

    def fixture(self):
        before = dict(commits=3, sampled_ns=1_900_000_000, last_ns=1_500_000_000, clock_errors=0)
        completions = [1_950_000_000]+list(range(2_010_000_000, 3_111_000_000, 30_000_000))
        intervals = [end-start for start, end in zip([before['last_ns']]+completions, completions)]
        after = dict(commits=before['commits']+len(completions), sampled_ns=3_500_000_000,
            last_ns=completions[-1], clock_errors=0, intervals_ns=intervals)
        timing = dict(reverse_swipe_status=0, clock='CLOCK_MONOTONIC',
            windows_ns=[[2_000_000_000, 2_480_000_000], [2_485_000_000, 2_965_000_000]])
        return before, after, timing

    def test_idle_gaps_and_snap_frames_do_not_inflate_active_fps(self):
        before, after, timing = self.fixture()
        rows = active_commits(before, after, timing)
        self.assertEqual([row['completed'] for row in rows], [16, 16])
        self.assertEqual(rows[0]['first_completion_delay_ms'], 10)
        self.assertEqual(rows[1]['first_completion_delay_ms'], 5)
        self.assertTrue(all(value == 30_000_000 for row in rows for value in row['intervals_ns']))
        self.assertGreater(after['commits']-before['commits'], sum(row['completed'] for row in rows))

    def test_invalid_timing_or_lost_ring_never_becomes_a_valid_measurement(self):
        for mutate in (
                lambda b,a,t: a.update(clock_errors=1),
                lambda b,a,t: a.update(last_ns=a['last_ns']+1),
                lambda b,a,t: a.update(commits=a['commits']+1),
                lambda b,a,t: a.update(intervals_ns=a['intervals_ns'][1:]),
                lambda b,a,t: a['intervals_ns'].__setitem__(-1,0),
                lambda b,a,t: t.update(reverse_swipe_status=1),
                lambda b,a,t: t.update(clock='host clock'),
                lambda b,a,t: t['windows_ns'][0].__setitem__(1,2_200_000_000),
                lambda b,a,t: t['windows_ns'][1].__setitem__(0,2_400_000_000),
                lambda b,a,t: b.update(sampled_ns=2_100_000_000)):
            before, after, timing = self.fixture()
            mutate(before, after, timing)
            with self.subTest(mutate=mutate), self.assertRaises(AssertionError):
                active_commits(before, after, timing)

    def test_round_requires_stable_owners_and_same_time_pss_plus_swap(self):
        before, after, timing = self.fixture()
        sample = {'pss_kb':100*1024,'swap_pss_kb':20*1024,'sampling_seconds':.1,
            'system':{'MemAvailable':300*1024},'processes':{
                str(i):{'birth':'91','role':role} for i,role in enumerate(('browser','renderer','weston'))}}
        round_ = {'bursts':[dict(before=before,after=after,timing=timing)]*6,
            'samples':[copy.deepcopy(sample) for _ in range(7)]}
        summary = summarize_round(round_)
        self.assertAlmostEqual(summary['kms_fps'], 32/.96)
        self.assertEqual(summary['interburst_median_pss_swap_mib'],120)
        self.assertEqual(summary['sampled_peak_pss_swap_mib'],120)
        for mutate in (
                lambda value: value['samples'][2]['processes']['1'].update(birth='92'),
                lambda value: value['samples'][2]['system'].update(MemAvailable=1),
                lambda value: value['samples'][2].update(pss_kb=650*1024),
                lambda value: value['bursts'].pop()):
            bad=copy.deepcopy(round_);mutate(bad)
            with self.assertRaises(AssertionError):summarize_round(bad)

    def test_comparison_keeps_five_percent_limits_and_twenty_fps_floor(self):
        metrics = dict(kms_fps=30, kms_interval_p95_ms=40,
            interburst_median_pss_swap_mib=200, sampled_peak_pss_swap_mib=210)
        old = {mode:dict(metrics) for mode in ('native','rotate90')}
        self.assertTrue(compare_metrics(old,copy.deepcopy(old))['passed'])
        for key, value in (('kms_fps',28),('kms_interval_p95_ms',43),
                ('interburst_median_pss_swap_mib',211),('sampled_peak_pss_swap_mib',222)):
            new=copy.deepcopy(old);new['native'][key]=value
            with self.subTest(key=key):self.assertFalse(compare_metrics(old,new)['passed'])
        low=copy.deepcopy(old);low['native']['kms_fps']=19
        self.assertFalse(compare_metrics(low,copy.deepcopy(low))['passed'])

    def test_sealed_input_gate_allows_only_layer_source_and_generated_stage_root(self):
        package=dict(source_inputs={'frame.vue':'unchanged'},archive_sha256='old',runtime_manifest_sha256='old')
        runtime=dict(distribution_variant='cpu-clean',unstripped_content_sha256='a'*64,
            helper_toolchain={'commands':[['clang-18','-Os','-o','/owned/pen-cpu-m150-'+('a'*12)+'-id.staging/libexec/browser-spawn']]},
            build=dict(state='completed',exit_code=0,command=['ninja','-j','6'],cwd='/owned'),
            embedder_inputs={'pen_browser/pen_window.cc':'old','other':'same'},files=[],source={'revision':'same'})
        new=copy.deepcopy(runtime);new['unstripped_content_sha256']='b'*64
        new['helper_toolchain']['commands'][0][-1]=new['helper_toolchain']['commands'][0][-1].replace('a'*12,'b'*12)
        new['embedder_inputs']['pen_browser/pen_window.cc']='new'
        files={'pen_browser':'old','lib/needed.so':'same'};new_files={**files,'pen_browser':'new'}
        validate_inputs(package,package,runtime,new,files,new_files)
        for mutate in (
                lambda value:value['helper_toolchain']['commands'][0].__setitem__(1,'-O0'),
                lambda value:value['source'].update(revision='different'),
                lambda value:value['build'].update(command=['ninja','-j','72']),
                lambda value:value['embedder_inputs'].update(other='different')):
            invalid=copy.deepcopy(new);mutate(invalid)
            with self.assertRaises(AssertionError):validate_inputs(package,package,runtime,invalid,files,new_files)
        runtime['embedder_inputs']['pen_browser/pen_window_menus.cc']='old'
        new['embedder_inputs']=dict(runtime['embedder_inputs'])
        new['embedder_inputs']['pen_browser/pen_window_menus.cc']='new'
        with self.assertRaises(AssertionError):validate_inputs(package,package,runtime,new,files,new_files)
        validate_inputs(package,package,runtime,new,files,new_files,'menu-pages')
        new['embedder_inputs']['pen_browser/pen_window.cc']='also changed'
        with self.assertRaises(AssertionError):validate_inputs(package,package,runtime,new,files,new_files,'menu-pages')


if __name__=='__main__':unittest.main()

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
import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest
import zipfile

from compare_native_performance import compare_metrics,summarize_trial,package_inputs,normalized_helper_toolchain


class ComparisonTests(unittest.TestCase):
    def test_only_generated_runtime_staging_paths_are_normalized(self):
        def runtime(sha):
            stage='/srv/build/runtimes/pen-m150-'+sha[:12]+'-12345678.staging/'
            return {'unstripped_content_sha256':sha,'helper_toolchain':{'clang_sha256':'same compiler',
                'commands':[['clang-18','-Os','--sysroot=/sdk','source.c','-L'+stage+'lib','-o',
                    stage+'gpu/mali/lib/libpen-mali-gbm-compat.so']]}}
        old=runtime('a'*64);new=runtime('b'*64)
        self.assertEqual(normalized_helper_toolchain(old),normalized_helper_toolchain(new))
        for token in ('-O0','--sysroot=/different-sdk','different.c'):
            changed=copy.deepcopy(new);changed['helper_toolchain']['commands'][0].insert(1,token)
            self.assertNotEqual(normalized_helper_toolchain(old),normalized_helper_toolchain(changed))
        changed=copy.deepcopy(new);changed['helper_toolchain']['clang_sha256']='different compiler'
        self.assertNotEqual(normalized_helper_toolchain(old),normalized_helper_toolchain(changed))

    def test_sealed_package_rejects_changed_archive_manifest_and_engine(self):
        with tempfile.TemporaryDirectory() as root:
            archive=Path(root)/'app.amr'
            def write(engine=b'engine',manifest_hash=None,engine_hash=None):
                manifest=json.dumps({'files':[{'path':'pen_browser','sha256':engine_hash or hashlib.sha256(engine).hexdigest()}]}).encode()
                with zipfile.ZipFile(archive,'w') as sealed:
                    sealed.writestr('assets/browser-runtime/runtime-manifest.json',manifest)
                    sealed.writestr('assets/browser-runtime/pen_browser',engine)
                receipt={'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
                    'runtime_manifest_sha256':manifest_hash or hashlib.sha256(manifest).hexdigest()}
                archive.with_name('package-receipt.json').write_text(json.dumps(receipt))
            write();package_inputs(archive)
            with archive.open('ab') as stream:stream.write(b'changed')
            with self.assertRaises(AssertionError):package_inputs(archive)
            write(manifest_hash='0'*64)
            with self.assertRaises(AssertionError):package_inputs(archive)
            write(engine_hash='0'*64)
            with self.assertRaises(AssertionError):package_inputs(archive)

    def trial(self):
        def sample(at):
            return {'at':at,'pss_kb':256*1024,'swap_pss_kb':0,'sampling_seconds':.2,
                'system':{'MemAvailable':300*1024},'processes':{str(i):{'birth':'99','role':role,'ticks':int(at*20)}
                    for i,role in enumerate(('browser','renderer','weston','gpu'))}}
        workload={'kind':'webgl-mixed','durationMs':60000,'drawCalls':64,'textureBytes':16384,'canvas2d':True}
        return {'round':0,'sampling':'full','manual_start':True,'workload':workload,
            'result':{'workload':workload,'elapsedMs':60010,'dpr':1,'updateFps':30,'intervalP95':34},
            'samples':[sample(i*2) for i in range(31)],'edge_samples':[
                {'phase':phase,'sample':sample(at)} for phase,at in (('before',-1),('after',61))],
            'commit_snapshots':[{'clock_ticks':100,'commits':i*30,'sampled_ns':(i+1)*1000000000,
                'clock_errors':0,'commit_total_ns':i*30000000,'commit_max_ns':2000000,
                'intervals_ns':[33333333]*min(128,i*30)} for i in range(61)],
            'renderer':{'compositing':'enabled','gl_renderer':'Mali-G52','features':{'rasterization':'enabled_force'}},
            'mali_scope':{'processes':[{'role':role,'mali_maps':['mali'] if role in ('gpu','weston') else []}
                for role in ('browser','renderer','weston','gpu')]},
            'webgl_pixels':{'error':0},'webgl_scanout':{'error':0},
            'memory':{'peak_pss_plus_swap_pss_mib':1},'presentation':{'kms_commit_fps':999}}

    def test_recomputes_memory_and_presentation_instead_of_trusting_summaries(self):
        measured=summarize_trial(self.trial())
        self.assertEqual(measured['peak_pss_swap_mib'],256)
        self.assertEqual(measured['stable_pss_swap_mib'],256)
        self.assertAlmostEqual(measured['kms_fps'],30)

    def test_same_time_memory_sum_does_not_add_independent_peaks(self):
        trial=self.trial()
        trial['samples'][0].update(pss_kb=280*1024)
        trial['samples'][1].update(swap_pss_kb=20*1024)
        self.assertEqual(summarize_trial(trial)['peak_pss_swap_mib'],280)

    def test_invalid_active_observations_are_not_accepted(self):
        original=self.trial()
        cases=[]
        traced=copy.deepcopy(original);traced['frame_trace']={};cases.append(traced)
        sparse=copy.deepcopy(original);sparse['samples']=sparse['samples'][:10];cases.append(sparse)
        restarted=copy.deepcopy(original);restarted['samples'][10]['processes']['1']['birth']='100';cases.append(restarted)
        leaked=copy.deepcopy(original);leaked['mali_scope']['processes'][0]['mali_maps']=['mali'];cases.append(leaked)
        bad_pixels=copy.deepcopy(original);bad_pixels['webgl_scanout']['error']=1;cases.append(bad_pixels)
        for value in cases:
            with self.subTest(value=value.keys()),self.assertRaises((AssertionError,ValueError)):summarize_trial(value)

    def test_relative_gate_does_not_relax_to_hide_regressions(self):
        values=summarize_trial(self.trial())
        old={mode:dict(values) for mode in ('native','rotate90')}
        new=copy.deepcopy(old)
        self.assertTrue(compare_metrics(old,new)['passed'])
        for key,value in (('page_fps',28),('kms_p95_ms',40),('peak_pss_swap_mib',280)):
            changed=copy.deepcopy(new);changed['rotate90'][key]=value
            self.assertFalse(compare_metrics(old,changed)['passed'])
        invalid=copy.deepcopy(new);invalid['native']['page_fps']=math.nan
        with self.assertRaises(AssertionError):compare_metrics(old,invalid)


if __name__=='__main__':unittest.main()

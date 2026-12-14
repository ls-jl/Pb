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

from native_performance_checks import GameExperimentWindow, summarize_game_updates


class WindowMetricsTests(unittest.TestCase):
    def fixture(self, seconds=60):
        owner=dict(session='1'*32,browser_pid=20,browser_birth='30',renderer='Mali-G52',
            geometry=(936,280,270),engine_sha256='a'*64,driver_sha256='b'*64,
            context_generation=1,renderer_processes={'42':'900'},target_id='target',
            context_unique_id='unique-context')
        window=GameExperimentWindow(owner);samples=[]
        for at in range(seconds+1):
            window.observe(dict(owner=owner,at=100+at,visible=True,phase='active',
                game_context_alive=True,tutorial_active=False,running=True))
            samples.append(dict(at=at,frame=at*2,runner=dict(move=2),tutorial=dict(active=False)))
        return samples,window

    def test_real_window_excludes_every_post_window_memory_observation(self):
        samples,window=self.fixture()
        samples.append(dict(at=61,frame=999,runner=dict(move=3),tutorial=dict(active=True)))
        result=summarize_game_updates(samples,0,60,window)
        self.assertEqual(result,dict(first_sample_index=0,last_sample_index=60,seconds=60,
            first_frame=0,last_frame=120,updates=120,updates_per_second=2))

    def test_partial_or_changed_phase_window_cannot_get_an_official_rate(self):
        samples,window=self.fixture(30)
        with self.assertRaises(AssertionError):summarize_game_updates(samples,0,30,window)
        samples,window=self.fixture()
        for mutate in (lambda v:v[40]['runner'].update(move=3),
                       lambda v:v[40]['tutorial'].update(active=None),
                       lambda v:v[40].update(frame=-1),
                       lambda v:v[40].update(at=v[39]['at'])):
            altered=copy.deepcopy(samples);mutate(altered)
            with self.assertRaises(AssertionError):summarize_game_updates(altered,0,60,window)

    def test_wrong_endpoints_cannot_smuggle_an_extra_sampling_second(self):
        samples,window=self.fixture()
        samples.append(dict(at=61,frame=122,runner=dict(move=2),tutorial=dict(active=False)))
        for first,last in ((0,61),(1,60),(True,60),(0,99)):
            with self.subTest(first=first,last=last),self.assertRaises(AssertionError):
                summarize_game_updates(samples,first,last,window)

    def test_opt_in_observer_timing_is_never_an_official_performance_window(self):
        samples,window=self.fixture()
        for key in ('observerBreakdown','observer_breakdown'):
            altered=copy.deepcopy(samples);altered[30][key]={'version':1}
            with self.assertRaises(AssertionError):summarize_game_updates(altered,0,60,window)


if __name__=='__main__':unittest.main()

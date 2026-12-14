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
import unittest

from native_performance_checks import GameExperimentWindow


class GameWindows(unittest.TestCase):
    def owner(self):
        return dict(session='1'*32,browser_pid=20,browser_birth='30',renderer='Mali-G52',
            geometry=(936,280,270),engine_sha256='a'*64,driver_sha256='b'*64,
            context_generation=1,renderer_processes={'42':'900'},target_id='target',
            context_unique_id='unique-context')

    def sample(self, at, **extra):
        return dict(dict(owner=self.owner(),at=at,visible=True,phase='active',
                         game_context_alive=True,tutorial_active=False,running=True),**extra)

    def test_one_uninterrupted_running_minute_is_required(self):
        window=GameExperimentWindow(self.owner())
        for at in range(60):self.assertFalse(window.observe(self.sample(at)))
        self.assertTrue(window.observe(self.sample(60)))
        self.assertEqual(window.result()['active_seconds'],60)

    def test_tutorial_pulse_collision_unknown_and_context_loss_never_resume(self):
        for change in (dict(tutorial_active=True),dict(tutorial_active=None),
                dict(tutorial_active=0),dict(game_context_alive=False),
                dict(game_context_alive=None),dict(running=False),dict(running=None),
                dict(phase='revive'),dict(phase='game_over'),dict(visible=False)):
            with self.subTest(change=change):
                window=GameExperimentWindow(self.owner())
                window.observe(self.sample(0))
                self.assertFalse(window.observe(self.sample(1,**change)))
                for at in range(2,70):self.assertFalse(window.observe(self.sample(at)))
                self.assertFalse(window.result()['accepted'])

    def test_renderer_birth_target_and_unique_context_are_bound(self):
        for key,value in (('renderer_processes',{'42':'901'}),('renderer_processes',{'43':'900'}),
                          ('target_id','new-target'),('context_unique_id','new-context')):
            window=GameExperimentWindow(self.owner())
            window.observe(self.sample(0));owner=self.owner();owner[key]=value
            self.assertFalse(window.observe(self.sample(1,owner=owner)))
            self.assertEqual(window.result()['reason'],'owner_changed')
        owner=self.owner();window=GameExperimentWindow(owner)
        owner['renderer_processes']['42']='901'
        self.assertTrue(window.owner['renderer_processes']=={'42':'900'})

    def test_incomplete_identity_or_short_duration_is_rejected(self):
        for value in ({},{'42':''},{42:'900'},{'42':'0'},{'x':'900'}):
            owner=self.owner();owner['renderer_processes']=value
            with self.assertRaises(ValueError):GameExperimentWindow(owner)
        for key in ('target_id','context_unique_id'):
            for value in ('',None,5):
                owner=self.owner();owner[key]=value
                with self.assertRaises(ValueError):GameExperimentWindow(owner)
        with self.assertRaises(ValueError):GameExperimentWindow(self.owner(),20)

    def test_frozen_distance_is_not_silently_dropped_as_a_tutorial(self):
        window=GameExperimentWindow(self.owner())
        for at in range(61):window.observe(self.sample(at,distance=10))
        self.assertTrue(window.result()['accepted'])


if __name__=='__main__':unittest.main()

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
from native_capture_audio_checks import owned_mic_route,crash_browser_with_live_route


class MicRouteChecks(unittest.TestCase):
    def test_y07_uses_its_measured_card_without_mixer_writes(self):
        from capture_trial_profile import capture_trial_profile
        profile=capture_trial_profile('y07');calls=[]
        def shell(command):
            calls.append(command)
            return {'amixer -c 1 sget "Capture MIC Path"':"Item0: 'MIC OFF'",
                'cat '+profile.status:'closed',
                'amixer -D hw:0 cget name="Master Playback Volume"':'unchanged-master',
                'cat /proc/asound/pcm':profile.pcm_line,
                'pidof pen_browser weston browser-supervisor || true':''}[command]
        evidence={}
        with owned_mic_route(shell,evidence,profile):pass
        self.assertTrue(evidence['capture_audio_route']['restored'])
        self.assertFalse(any('sset' in call or 'cset' in call for call in calls))

    def test_browser_fault_requires_live_pcm_journal_and_exact_session_identity(self):
        for mismatch in ('','pcm','journal','session','kind','birth','exe'):
            kills=[];stats=[0];exes=[0]
            def shell(command):
                if command.startswith('amixer'):return "Item0: 'Main Mic'"
                if command.startswith('cat /proc/asound'):return 'closed' if mismatch=='pcm' else 'RUNNING'
                if command.startswith('stat -c'):return '644:80' if mismatch=='journal' else '600:80'
                if command=='pidof pen_browser':return '12'
                if command.startswith('readlink'):
                    exes[0]+=1
                    return '/unowned/pen_browser' if mismatch=='exe' and exes[0]==2 else '/owned/pen_browser'
                if command.startswith("tr "):
                    return '/owned/pen_browser --pen-session='+('b' if mismatch=='session' else 'a')*32+(' --type=renderer' if mismatch=='kind' else '')
                if command=='cat /proc/12/stat':
                    stats[0]+=1
                    fields=['S']+['0']*19;fields[19]='100' if mismatch=='birth' and stats[0]==2 else '99'
                    return '12 (pen_browser) '+' '.join(fields)
                if command=='kill -KILL 12':kills.append(12);return ''
                raise AssertionError(command)
            evidence={'capture_audio':{'steps':[{'kind':'pending-home'}]}}
            if mismatch:
                with self.subTest(mismatch=mismatch),self.assertRaises(AssertionError):
                    crash_browser_with_live_route(shell,'/work','/owned','a'*32,evidence)
                self.assertEqual(kills,[])
            else:
                crash_browser_with_live_route(shell,'/work','/owned','a'*32,evidence)
                self.assertEqual(kills,[12])
                self.assertTrue(evidence['capture_audio']['browser_loss']['journal_present'])

    def shell(self):
        state={'route':'MIC OFF','pcm':'closed','browser':'','writes':[]}
        def run(command):
            if command=='amixer -c 0 sget "Capture MIC Path"':return "Item0: '"+state['route']+"'"
            if command.startswith('amixer -c 0 sset'):
                value='Main Mic' if '"Main Mic"' in command else 'MIC OFF'
                state['route']=value;state['writes'].append(value);return ''
            if command.startswith('cat /proc/asound/card0/pcm1c'):return state['pcm']
            if command.startswith('amixer -D'):return 'unchanged-master'
            if command=='cat /proc/asound/pcm':return '00-01: ff830000.pdm-rk817-hifi rk817-hifi-1 : ff830000.pdm-rk817-hifi rk817-hifi-1 : capture 1'
            if command.startswith('pidof'):return state['browser']
            raise AssertionError(command)
        return state,run

    def test_route_checks_are_read_only(self):
        state,shell=self.shell();evidence={}
        with owned_mic_route(shell,evidence):
            self.assertEqual(state['writes'],[])
        self.assertEqual(state['writes'],[])
        self.assertTrue(evidence['capture_audio_route']['restored'])
        state,shell=self.shell()
        with self.assertRaises(AssertionError):
            with owned_mic_route(shell,{}):state['route']='Main Mic'
        self.assertEqual(state['writes'],[])

    def test_does_not_mutate_an_existing_route_or_open_pcm(self):
        for field,value in (('route','Main Mic'),('pcm','RUNNING')):
            state,shell=self.shell();state[field]=value
            with self.assertRaises(AssertionError):
                with owned_mic_route(shell,{}):self.fail('Existing capture was admitted')
            self.assertEqual(state['writes'],[])

    def test_does_not_overwrite_an_active_browser_or_foreign_recorder_during_cleanup(self):
        for field,value in (('pcm','RUNNING'),('browser','44')):
            state,shell=self.shell()
            with self.assertRaises(AssertionError):
                with owned_mic_route(shell,{}):state[field]=value
            self.assertEqual(state['writes'],[])


if __name__=='__main__':unittest.main()

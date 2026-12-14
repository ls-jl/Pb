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
"""Execute the diagnostic's real ownership and GUI restoration paths."""
import hashlib
import unittest
from unittest.mock import patch

import native_y07_volume_checks as checks


class OutputTest(unittest.TestCase):
    def sample(self, change=None):
        runtime='/owned/runtime';calls=[];stat_reads=0;status_reads=0
        values={
            'cat /proc/asound/card0/pcm0p/sub0/status':'state: RUNNING\nowner_pid   : 259',
            'cat /proc/259/status':'Tgid:\t257',
            'readlink /proc/257/exe':runtime+'/pen_browser',
            "tr '\\000' ' ' < /proc/257/cmdline":'pen_browser --type=utility --utility-sub-type=audio.mojom.AudioService --pen-runtime --pen-audio-library=firmware',
            'cat /proc/257/maps':'0-1 r-xp 0 00:00 0 /usr/lib/libasound.so.2.0.0',
            'ls -l /proc/257/fd':'lrwx 1 root root 0 date 65 -> /dev/snd/pcmC0D0p',
        }
        def shell(command):
            nonlocal stat_reads,status_reads
            calls.append(command)
            if command=='cat /proc/257/stat':
                stat_reads+=1;fields=['S']+['0']*19;fields[19]='101' if change=='birth' and stat_reads>1 else '100'
                return '257 (pen_browser) '+' '.join(fields)
            value=values[command]
            if command=='cat /proc/asound/card0/pcm0p/sub0/status':
                status_reads+=1
                if change=='owner' and status_reads>1:return value.replace('259','260')
            if change=='foreign' and command.startswith('readlink '):return '/foreign/pen_browser'
            if change=='role' and '/cmdline' in command:return value.replace('audio.mojom.AudioService','network.mojom.NetworkService')
            if change=='closed' and '/sub0/status' in command:return 'closed'
            if change=='no-library' and command.endswith('/maps'):return '0-1 r-xp 0 00:00 0 '+runtime+'/lib/libasound.so.2'
            if change=='mixed' and command.endswith('/maps'):return value+'\n0-1 r-xp 0 00:00 0 '+runtime+'/lib/libasound.so.2'
            if change=='profile' and '/cmdline' in command:return value.replace('--pen-audio-library=firmware','')
            if change=='two-fds' and command.endswith('/fd'):return value+'\n'+value.replace('65 ->','66 ->')
            return value
        result=checks.sample_y07_output(shell,runtime)
        self.assertTrue(all(c.startswith(('cat ','readlink ','tr ','ls ')) for c in calls))
        return result

    def test_actual_sampler_accepts_owned_playback_thread_and_flat_process_title(self):
        row=self.sample()
        self.assertEqual((row['pid'],row['playback_tid'],row['birth']),(257,259,'100'))
        self.assertEqual(row['physical_pcm_fds'],1)

    def test_actual_sampler_rejects_foreign_missing_changed_or_split_ownership(self):
        for change in ('birth','owner','foreign','role','closed','no-library','mixed','profile','two-fds'):
            with self.subTest(change=change),self.assertRaises(AssertionError):self.sample(change)


class VolumeTest(unittest.TestCase):
    def run_trial(self, failure=None):
        class Fixture:
            volume=(134,134);state=1;sequence=1;events=7;observations=0;closed=False
            touches=[];commands=[];clock=0
            def shell(self,command):
                self.commands.append(command)
                if command=='cat /etc/asound.conf':return 'known configuration'
                if command.startswith('amixer ') and ' cget ' in command:
                    return 'min=0,max=255\n: values='+','.join(map(str,self.volume))
                if command=='amixer -D hw:0 cset name="Master Playback Volume" 134,134':
                    self.volume=(134,134);return ''
                raise AssertionError(command)
            def touch(self,kind,*points):
                self.touches.append((kind,points))
                if kind=='swipe':
                    assert points in (((284,5),(284,430)),((284,1208),(284,400)))
                    self.state=0 if points[0]==(284,5) else 1
                    self.closed=self.state==1
                    if failure=='partial-open' and self.state==0:raise RuntimeError('partial open')
                elif points==((352,883),):
                    self.volume=(109,109)
                    if failure=='leak':self.events+=1
                elif failure!='restore':self.volume=(134,134)
            def scene(self):
                self.sequence+=1
                return {'state':self.state,'observed_us':self.sequence}
            def permission(self):return '1'  # Same-page control center does not hide the Page.
            def gate(self):return '1' if failure=='gate-stuck' else str(self.state)
            def observe(self):
                self.observations+=1
                if failure=='media' and self.observations>1:raise RuntimeError('media failed')
                return {'inputAudit':True,'inputEvents':self.events,'audioContext':'running',
                    'finished':False,'error':'','audioPackets':self.observations*10,'frames':self.observations*5}
            def now(self):self.clock+=.1;return self.clock
        fixture=Fixture();evidence={}
        owner={'pid':257,'birth':'100'}
        with patch.object(checks,'ASOUND_SHA256',hashlib.sha256(b'known configuration').hexdigest()), \
                patch.object(checks,'sample_y07_output',return_value=owner), \
                patch.object(checks.time,'sleep'),patch.object(checks.time,'monotonic',side_effect=fixture.now):
            error=None
            try:checks.system_volume_trial_y07(fixture.shell,fixture.observe,evidence,
                fixture.touch,fixture.scene,fixture.permission,fixture.gate,'/owned/runtime')
            except Exception as caught:error=caught
        return fixture,evidence,error

    def test_gui_decreases_and_restores_without_direct_mixer_write(self):
        fixture,evidence,error=self.run_trial()
        self.assertIsNone(error)
        self.assertEqual(fixture.volume,(134,134));self.assertTrue(fixture.closed)
        self.assertTrue(evidence['system_volume']['input_arbitration_verified'])
        self.assertEqual([s['control_values'] for s in evidence['system_volume']['steps']],[(109,109),(134,134)])
        self.assertFalse(any(' cset ' in c for c in fixture.commands))

    def test_failure_after_lowering_or_partial_open_always_restores_and_closes(self):
        for reason in ('media','leak','partial-open','gate-stuck'):
            with self.subTest(reason=reason):
                fixture,evidence,error=self.run_trial(reason)
                self.assertIsNotNone(error)
                self.assertEqual(fixture.volume,(134,134));self.assertTrue(fixture.closed)
                self.assertTrue(evidence['system_volume']['restored'])
                self.assertNotIn('input_arbitration_verified',evidence['system_volume'])
                self.assertFalse(any(' cset ' in c for c in fixture.commands))

    def test_emergency_restoration_does_not_turn_failed_gui_gate_into_success(self):
        fixture,evidence,error=self.run_trial('restore')
        self.assertIsNotNone(error)
        self.assertEqual(fixture.volume,(134,134));self.assertTrue(fixture.closed)
        self.assertTrue(evidence['system_volume']['emergency_mixer_restore'])
        self.assertNotIn('input_arbitration_verified',evidence['system_volume'])

    def test_unknown_firmware_is_rejected_before_any_system_touch(self):
        with patch.object(checks,'volume_values') as volume:
            with self.assertRaisesRegex(AssertionError,'Unverified Y07 ALSA'):
                checks.system_volume_trial_y07(lambda _:'other firmware',None,{},None,None,None,None,None)
            volume.assert_not_called()


if __name__=='__main__':unittest.main()

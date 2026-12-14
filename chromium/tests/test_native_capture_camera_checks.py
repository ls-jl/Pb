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
from dataclasses import replace
import unittest
from native_capture_camera_checks import owned_camera_format,crash_camera_service
from capture_trial_profile import capture_trial_profile,current_camera_profile


class CameraFormatChecks(unittest.TestCase):
    def current_format(self,width=960,height=720,stride=None,size=None,pixel='NV12',planes=1):
        stride=width if stride is None else stride
        size=stride*height*3//2 if size is None else size
        return f"Format Video Capture Multiplanar:\nWidth/Height : {width}/{height}\nPixel Format : '{pixel}'\nNumber of planes : {planes}\nBytes per Line : {stride}\nSize Image : {size}"

    def test_native_current_format_changes_only_the_camera_oracle_not_device_or_touch(self):
        original=capture_trial_profile('y07')
        for width,height in ((960,720),(3264,2448)):
            calls=[];raw=self.current_format(width,height)
            def shell(command):calls.append(command);return raw
            profile,record=current_camera_profile(shell,original)
            self.assertEqual(profile.size,(width,height))
            self.assertEqual(original.size,(3264,2448))
            self.assertEqual((profile.serial,profile.screen,profile.crop,profile.card,profile.camera),
                (original.serial,original.screen,original.crop,original.card,original.camera))
            self.assertEqual(calls,['timeout 5 v4l2-ctl -d /dev/video30 --get-fmt-video'])
            self.assertEqual(record['format'],raw);self.assertTrue(record['query_only'])
            evidence={}
            with owned_camera_format(lambda command:'' if command.startswith('pidof') else raw,evidence,profile):pass
            self.assertTrue(evidence['capture_camera_format']['restored'])

    def test_current_camera_oracle_rejects_unknown_ambiguous_and_invalid_storage(self):
        for changes in (dict(width=0),dict(width=961),dict(height=4098),dict(pixel='NV21'),
                        dict(planes=2),dict(stride=959),dict(size=1024),dict(size=128*1024*1024)):
            with self.subTest(changes=changes),self.assertRaises(AssertionError):
                current_camera_profile(lambda _:self.current_format(**changes),capture_trial_profile('y07'))
        for raw in ('',self.current_format()+'\nWidth/Height : 960/720',self.current_format().replace('Number of planes','unknown')):
            with self.subTest(raw=raw),self.assertRaises(AssertionError):
                current_camera_profile(lambda _:raw,capture_trial_profile('y07'))

    def test_measured_profiles_do_not_accept_a_phone_or_the_other_pen(self):
        for name in ('meb','y07','y02'):
            profile=capture_trial_profile(name)
            screen=dict(zip(('width','height','direction'),profile.screen))
            screen.update(tp_direction=profile.screen[2],tp_xoffset=113 if name=='meb' else 0,tp_yoffset=0)
            profile.validate(profile.serial,screen)
            for serial in ('93542fd2',capture_trial_profile('y07' if name=='meb' else 'meb').serial):
                with self.assertRaises(AssertionError):profile.validate(serial,screen)
            with self.assertRaises(AssertionError):profile.validate(profile.serial,dict(screen,direction=90))
        with self.assertRaises(AssertionError):capture_trial_profile('android')

    def test_audio_topology_does_not_change_measured_touch_offsets(self):
        for name in ('meb','y07'):
            profile=capture_trial_profile(name)
            screen=dict(zip(('width','height','direction'),profile.screen))
            screen.update(tp_direction=profile.screen[2],tp_xoffset=113 if name=='meb' else 0,tp_yoffset=0)
            replace(profile,card=1-profile.card).validate(profile.serial,screen)

    def test_y02_profile_is_its_own_geometry_and_audio_oracle(self):
        profile=capture_trial_profile('y02')
        self.assertEqual((profile.serial,profile.screen,profile.crop,profile.inset),
            ('MEA2300009007113',(936,280,270),(0,279,0,935),44))
        self.assertEqual((profile.endpoint,profile.camera,profile.size),('plughw:1,0','/dev/video30',(960,720)))

    def test_y07_preserves_its_current_idle_camera_format(self):
        value,calls,shell=self.state();value['format']="Width/Height : 3264/2448\nPixel Format : 'NV12'"
        evidence={}
        with owned_camera_format(shell,evidence,capture_trial_profile('y07')):pass
        self.assertEqual(evidence['capture_camera_format']['node'],'/dev/video30')
        self.assertTrue(evidence['capture_camera_format']['restored'])
        self.assertTrue(all('video30' in call for call in calls if 'v4l2-ctl' in call))
        self.assertFalse(any('--set' in call or '--stream' in call for call in calls))

    def test_camera_fault_checks_exact_process_group_birth_executable_and_fd(self):
        for mismatch in ('','scope','group','fd','birth','exe','session'):
            kills=[];stats=0;exes=0
            def shell(command):
                nonlocal stats,exes
                if command=='pidof pen_browser':return '12 13'
                if command.startswith('readlink'):
                    exes+=1
                    return '/foreign/pen_browser' if mismatch=='exe' and exes==3 else '/owned/pen_browser'
                if command.startswith("tr "):
                    if '/12/' in command:return '/owned/pen_browser --pen-session='+('b' if mismatch=='session' else 'a')*32
                    return '/owned/pen_browser --type=utility --utility-sub-type=video_capture.mojom.VideoCaptureService'+(
                        '' if mismatch=='scope' else ' --pen-camera-current-format=/dev/video30')
                if command.startswith('cat /proc/'):
                    stats+=1;fields=['S']+['0']*19;fields[2]='8' if mismatch=='group' and '/13/' in command else '7'
                    fields[19]='100' if mismatch=='birth' and stats==3 else '99'
                    return '13 (pen_browser) '+' '.join(fields)
                if command.startswith('for f in /proc/13/fd/'):
                    return '/dev/video31' if mismatch=='fd' else '/dev/video30'
                if command=='kill -KILL 13':kills.append(13);return ''
                raise AssertionError(command)
            if mismatch:
                with self.subTest(mismatch=mismatch),self.assertRaises(AssertionError):crash_camera_service(shell,'/owned','a'*32)
                self.assertEqual(kills,[])
            else:
                result=crash_camera_service(shell,'/owned','a'*32)
                self.assertEqual(kills,[13]);self.assertTrue(result['actual_camera_fd'])

    def state(self):
        value={'format':"Width/Height : 960/720\nPixel Format : 'NV12'",'browser':''}
        calls=[]
        def shell(command):
            calls.append(command)
            if command.startswith('timeout 5 v4l2-ctl'):return value['format']
            if command.startswith('pidof'):return value['browser']
            raise AssertionError(command)
        return value,calls,shell

    def test_checks_do_not_reconfigure_or_repair_a_changed_format(self):
        value,calls,shell=self.state();evidence={}
        with owned_camera_format(shell,evidence):pass
        self.assertTrue(evidence['capture_camera_format']['restored'])
        self.assertFalse(any('--set' in call or '--stream' in call for call in calls))
        with self.assertRaises(AssertionError):
            with owned_camera_format(shell,{}):value['format']='different format'
        self.assertFalse(any('--set' in call or '--stream' in call for call in calls))

    def test_requires_the_explicit_measured_format(self):
        for invalid in ('',"Width/Height : 640/480\nPixel Format : 'NV12'", "Width/Height : 960/720\nPixel Format : 'RGB3'"):
            value,calls,shell=self.state();value['format']=invalid
            with self.subTest(invalid=invalid),self.assertRaises(AssertionError):
                with owned_camera_format(shell,{}):self.fail('Unverified format admitted')

    def test_does_not_claim_restoration_with_a_live_browser(self):
        value,calls,shell=self.state()
        with self.assertRaises(AssertionError):
            with owned_camera_format(shell,{}):value['browser']='123'


if __name__=='__main__':unittest.main()

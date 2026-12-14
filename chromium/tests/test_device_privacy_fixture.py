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
from pathlib import Path
import unittest
from device_privacy_fixture import DevicePrivacyFixture


class FixtureOwnershipChecks(unittest.TestCase):
    def test_media_bundles_are_explicit_and_forwarding_is_opt_in(self):
        rtc=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),
            ('remote-rtc-seat.html',),deadline_seconds=1800,rtc_session='a'*32)
        self.assertEqual(rtc.deadline_seconds,1800)
        for files in (
            ('rotation-seat.html','rotation-webgl.js','media-seat.html','test-720p30.mp4'),
            ('rotation-seat.html','rotation-webgl.js','mse-seat.html','mse-720.mp4','mse-360.mp4')):
            fixture=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),files,host_forward=True)
            self.assertEqual(fixture.files,files)
            self.assertTrue(fixture.host_forward)
        for files in (('rotation-seat.html','rotation-webgl.js','mse-seat.html','mse-720.mp4','settings-seat.html'),
                      ('media-seat.html','media-seat.html')):
            with self.assertRaises(AssertionError):
                DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),files)

    def test_forward_never_replaces_or_removes_another_devices_port(self):
        calls=[];routes=['foreign tcp:49153 tcp:49153']
        def adb(*parts):
            calls.append(parts)
            if parts==('forward','--list'):return '\n'.join(routes)
            raise AssertionError(parts)
        fixture=DevicePrivacyFixture('fixture',adb,None,Path('/unused'),'/owned',Path('/unused'),host_forward=True)
        with self.assertRaises(AssertionError):fixture._start_host_forward()
        fixture._close_host_forward()
        self.assertTrue(all(command==('forward','--list') for command in calls))

    def test_forward_handles_uncertain_creation_and_changed_mapping(self):
        for uncertain,foreign in ((False,False),(True,False),(False,True)):
            calls=[];routes=[]
            def adb(*parts):
                calls.append(parts)
                if parts==('forward','--list'):return '\n'.join(routes)
                if parts==('forward','--no-rebind','tcp:49153','tcp:49153'):
                    routes.append('fixture tcp:49153 tcp:49153')
                    if uncertain:raise RuntimeError('lost forward response')
                    return ''
                if parts==('forward','--remove','tcp:49153'):routes.clear();return ''
                raise AssertionError(parts)
            fixture=DevicePrivacyFixture('fixture',adb,None,Path('/unused'),'/owned',Path('/unused'),host_forward=True)
            if uncertain:
                with self.assertRaises(RuntimeError):fixture._start_host_forward()
            else:fixture._start_host_forward()
            if foreign:
                routes[:]=['foreign tcp:49153 tcp:8123']
                with self.assertRaises(AssertionError):fixture._close_host_forward()
                self.assertNotIn(('forward','--remove','tcp:49153'),calls)
            else:
                fixture._close_host_forward();fixture._close_host_forward()
                self.assertEqual(calls.count(('forward','--remove','tcp:49153')),1)

    def test_ime_fixture_is_explicitly_allowlisted_not_an_arbitrary_file_server(self):
        fixture=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),('ime-controls.html',))
        self.assertEqual(fixture.files,('ime-controls.html',))
        camera=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),('capture-camera.html',))
        self.assertEqual(camera.files,('capture-camera.html',))
        av=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),('capture-av.html','capture-encode.js'))
        self.assertEqual(av.files,('capture-av.html','capture-encode.js'))
        hevc=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),
            ('hevc-seat.html','hevc-main8.mp4','hevc-fragmented.mp4','hevc-packets.json'))
        self.assertEqual(len(hevc.files),4)
        rotation=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),
            ('rotation-seat.html','rotation-webgl.js'))
        self.assertEqual(rotation.files,('rotation-seat.html','rotation-webgl.js'))
        reset=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),
            ('rotation-seat.html','rotation-webgl.js','gpu-kernel-reset.html'))
        self.assertEqual(reset.files[-1],'gpu-kernel-reset.html')
        integrity=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),
            ('rotation-seat.html','rotation-webgl.js','gpu-frame-integrity.html'))
        self.assertEqual(integrity.files[-1],'gpu-frame-integrity.html')
        settings=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),('settings-seat.html',))
        self.assertEqual(settings.files,('settings-seat.html',))
        stats=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),
            ('rotation-seat.html','rotation-webgl.js','rtc-stats-seat.html','rtc-stats-iterator.js'))
        self.assertEqual(stats.files[-2:],('rtc-stats-seat.html','rtc-stats-iterator.js'))
        for name in ('compare-scroll.html','native-webgl-performance.html'):
            benchmark=DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),
                ('rotation-seat.html','rotation-webgl.js',name),deadline_seconds=1800)
            self.assertIn(name,benchmark.files)
            self.assertEqual(benchmark.deadline_seconds,1800)
        for lifetime in (0,True,601,3600,'1800'):
            with self.assertRaises(AssertionError):
                DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),deadline_seconds=lifetime)
        for files in ((),('../private',),('unreviewed.html',)):
            with self.subTest(files=files),self.assertRaises(AssertionError):
                DevicePrivacyFixture('fixture',None,None,Path('/unused'),'/owned',Path('/unused'),files)

    def test_close_only_signals_the_recorded_executable_and_birth(self):
        for executable,birth,killed in (('/owned/privacy-http','12',True),('/foreign/server','12',False)):
            calls=[];alive=[True]
            def shell(command):
                calls.append(command)
                if command.startswith('readlink'):return executable if alive[0] else ''
                if command.startswith('awk'):return birth
                if command=='kill -TERM 21':alive[0]=False;return ''
                raise AssertionError(command)
            fixture=DevicePrivacyFixture('fixture',None,shell,Path('/unused'),'/owned',Path('/unused'))
            fixture.pid='21';fixture.birth='12'
            fixture.close()
            self.assertEqual('kill -TERM 21' in calls,killed)

    def test_reused_pid_is_not_signalled_or_misreported_as_clean(self):
        calls=[]
        def shell(command):
            calls.append(command)
            if command.startswith('readlink'):return '/owned/privacy-http'
            if command.startswith('awk'):return '13'
            raise AssertionError(command)
        fixture=DevicePrivacyFixture('fixture',None,shell,Path('/unused'),'/owned',Path('/unused'))
        fixture.pid='21';fixture.birth='12'
        with self.assertRaises(AssertionError):fixture.close()
        self.assertNotIn('kill -TERM 21',calls)


if __name__=='__main__':unittest.main()

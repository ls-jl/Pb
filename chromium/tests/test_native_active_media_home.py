#!/usr/bin/env python3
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
"""Exercise the actual read-only Home observer, including failure paths."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from native_active_media_home import browser_pids, run_active_media_home
import miniapp_rotation_trial
import native_rotated_media_checks as media


SESSION='a'*32
WORK='/userdisk/pen-home/data'
RUNTIME='/userdisk/pen-home/runtime'
OWNER=dict(version='1',pid='42',pgid='42',starttime='123',runtime=RUNTIME,workdir=WORK)


def state(index):
    return dict(mode='webrtc',homeDiagnostic=True,limitMs=90000,trusted=True,started=True,
        finished=False,error='',paused=False,audioContext='running',connection='connected',
        remoteConnection='connected',videoCodec='video/H264',audioCodec='audio/opus',
        received=8,echoed=8,audioRms=.1,frames=60+index,decoded=58+index,audioPackets=100+index)


class HomeFixture:
    def __init__(self):
        self.now=0.;self.commands=[];self.home_at=None;self.stop_after=.6
        self.observe_count=0;self.reads={};self.initial_log='browser started\n'
        self.reply='start:\n{"ret":0}\n';self.restart=False
        self.exit=dict(session=SESSION,reason='host_stop',code=143,shutdown='orderly')
        self.barrier='browser database barrier and storage callbacks completed\n'

    def clock(self):return self.now
    def sleep(self,seconds):self.now+=seconds
    def observe(self):
        self.observe_count+=1
        return state(self.observe_count)

    def shell(self,command):
        self.commands.append(command)
        if command in self.reads:return self.reads[command]
        if command=='readlink /proc/42/exe':return RUNTIME+'/browser-supervisor'
        if command=='cat /proc/42/stat':
            fields=['S']+['0']*18+['123']
            return '42 (browser-supervisor) '+' '.join(fields)
        if command=='cat '+WORK+'/browser-session':return SESSION
        if command=='cat '+WORK+'/input-enabled':return '1'
        if command=='cat '+WORK+'/chromium.log':
            if self.home_at is None:return self.initial_log
            return self.initial_log+self.barrier+'Pen exit receipt: '+json.dumps(self.exit)+'\n'
        if command.startswith('pids=$(pidof '):
            stopped=self.home_at is not None and self.now-self.home_at>=self.stop_after
            restarted=self.restart and self.home_at is not None and self.now-self.home_at>=self.stop_after+.5
            return 'PEN_HOME_PIDS='+('99' if restarted else '' if stopped else '42 43 44')+'\n'
        if command=='miniapp_cli start 8001779591038499 index':
            self.home_at=self.now
            return self.reply
        raise AssertionError('Unexpected command: '+command)

    def run(self,result=None,**kwargs):
        if result is None:result={}
        run_active_media_home(self.shell,WORK,RUNTIME,dict(session=SESSION,owner=OWNER),
            '8001779591038499',self.observe,result,clock=self.clock,sleep=self.sleep,**kwargs)
        return result


class ActiveHomeTests(unittest.TestCase):
    def test_actual_observer_waits_for_home_alone_then_orderly_receipt_and_no_restart(self):
        fixture=HomeFixture();result=fixture.run()
        self.assertTrue(result['verified'])
        self.assertGreaterEqual(result['stop_seconds'],.6)
        self.assertLess(result['stop_seconds'],.8)
        self.assertGreaterEqual(result['quiet_seconds'],2)
        self.assertGreaterEqual(result['quiet_polls'],19)
        self.assertEqual(result['test_agent_signals'],0)
        self.assertFalse(result['page_stop_or_navigation'])
        self.assertEqual([c for c in fixture.commands if c.startswith('miniapp_cli ')],
                         ['miniapp_cli start 8001779591038499 index'])
        self.assertFalse(any(word in c for c in fixture.commands for word in ('kill ','Runtime.evaluate','Page.navigate')))
        self.assertGreater(result['media_at_home']['decoded'],result['media_before']['decoded'])

    def test_timeout_fails_without_signalling_or_claiming_cleanup(self):
        fixture=HomeFixture();fixture.stop_after=100;result={}
        with self.assertRaisesRegex(AssertionError,'Home alone did not stop'):fixture.run(result)
        self.assertFalse(result['verified']);self.assertTrue(result['emergency_stop_needed'])
        self.assertEqual(result['remaining_pids'],['42','43','44'])
        self.assertLess(fixture.now,15.7)
        self.assertFalse(any('kill ' in c for c in fixture.commands))

    def test_bad_start_replies_fail_after_one_home_and_never_signal(self):
        for reply in ('{"ret":1}','{"ret":false}','{"ret":0,"ret":1}','not json'):
            with self.subTest(reply=reply):
                fixture=HomeFixture();fixture.reply=reply;result={}
                with self.assertRaises((AssertionError,ValueError)):fixture.run(result)
                self.assertFalse(result['verified']);self.assertFalse(any('kill ' in c for c in fixture.commands))

    def test_unscoped_stale_or_blocked_identity_cannot_request_home(self):
        for command,bad in (
                ('readlink /proc/42/exe','/other/browser-supervisor'),
                ('cat /proc/42/stat','42 (reused) '+' '.join(['S']+['0']*18+['456'])),
                ('cat '+WORK+'/browser-session','b'*32),('cat '+WORK+'/input-enabled','0')):
            with self.subTest(command=command):
                fixture=HomeFixture();fixture.reads[command]=bad
                with self.assertRaises(AssertionError):fixture.run()
                self.assertIsNone(fixture.home_at)
        for field,bad in (('version','2'),('pid','1'),('pgid','99'),('runtime','/foreign'),('workdir','/foreign')):
            fixture=HomeFixture();result={};owner={**OWNER,field:bad}
            with self.subTest(field=field),self.assertRaisesRegex(AssertionError,'Unscoped'):
                run_active_media_home(fixture.shell,WORK,RUNTIME,dict(session=SESSION,owner=owner),
                    '8001779591038499',fixture.observe,result,clock=fixture.clock,sleep=fixture.sleep)
            self.assertIsNone(fixture.home_at)

    def test_no_media_progress_or_inactive_state_cannot_request_home(self):
        for key,bad in (('finished',True),('paused',True),('error','decoder failed'),('homeDiagnostic',False),
                ('trusted',False),('limitMs',40000),('audioRms',0),('connection','disconnected'),
                ('received',7),('videoCodec','video/VP8'),('mode','local')):
            fixture=HomeFixture();fixture.observe=lambda:{**state(1),key:bad}
            with self.subTest(key=key),self.assertRaises(AssertionError):fixture.run()
            self.assertIsNone(fixture.home_at)
        for key in ('frames','decoded','audioPackets'):
            fixture=HomeFixture();original=fixture.observe
            fixture.observe=lambda:{**original(),key:100}
            with self.subTest(key=key),self.assertRaisesRegex(AssertionError,'Media stalled'):fixture.run()
            self.assertIsNone(fixture.home_at)

    def test_wrong_missing_ambiguous_or_unfinished_native_exit_cannot_pass(self):
        for change in (dict(session='b'*32),dict(reason='timeout'),dict(code=0),dict(shutdown='forced')):
            fixture=HomeFixture();fixture.exit.update(change);result={}
            with self.subTest(change=change),self.assertRaises(AssertionError):fixture.run(result)
            self.assertFalse(result['verified'])
        fixture=HomeFixture();fixture.barrier='';result={}
        with self.assertRaises(AssertionError):fixture.run(result)
        self.assertFalse(result['verified'])
        fixture=HomeFixture();original=fixture.shell
        def duplicate(command):
            raw=original(command)
            if command=='cat '+WORK+'/chromium.log' and fixture.home_at is not None:
                raw+='Pen exit receipt: '+json.dumps(fixture.exit)+'\n'
            return raw
        fixture.shell=duplicate
        with self.assertRaisesRegex(AssertionError,'ambiguous'):fixture.run()

    def test_process_restart_or_session_replacement_fails_quiet_window(self):
        fixture=HomeFixture();fixture.restart=True;result={}
        with self.assertRaisesRegex(AssertionError,'unexpected browser restart'):fixture.run(result)
        self.assertFalse(result['verified'])
        fixture=HomeFixture();original=fixture.shell
        def replace(command):
            if command=='cat '+WORK+'/browser-session' and fixture.home_at is not None:return 'b'*32
            return original(command)
        fixture.shell=replace
        with self.assertRaisesRegex(AssertionError,'changed the native session'):fixture.run()

    def test_replaced_log_and_missing_live_owner_do_not_count_as_home_success(self):
        fixture=HomeFixture();original=fixture.shell
        def replaced(command):
            if command=='cat '+WORK+'/chromium.log' and fixture.home_at is not None:return 'replacement\n'
            return original(command)
        fixture.shell=replaced
        with self.assertRaisesRegex(AssertionError,'replaced its session log'):fixture.run()
        fixture=HomeFixture();original=fixture.shell
        def absent(command):
            if command.startswith('pids='):return 'PEN_HOME_PIDS=43 44\n'
            return original(command)
        fixture.shell=absent
        with self.assertRaises(AssertionError):fixture.run()
        self.assertIsNone(fixture.home_at)

    def test_process_observer_requires_complete_well_formed_io(self):
        self.assertEqual(browser_pids(lambda _: 'PEN_HOME_PIDS=\n'),[])
        for raw in ('','42','PEN_HOME_PIDS=0','PEN_HOME_PIDS=42 42','PEN_HOME_PIDS=not-a-pid','warning\nPEN_HOME_PIDS='):
            with self.subTest(raw=raw),self.assertRaises(AssertionError):browser_pids(lambda _:raw)
        def failed(_):raise subprocess.CalledProcessError(1,['adb'])
        with self.assertRaises(subprocess.CalledProcessError):browser_pids(failed)
        fixture=HomeFixture();original=fixture.shell
        def lost(command):
            if command.startswith('pids=') and fixture.home_at is not None:return ''
            return original(command)
        fixture.shell=lost;result={}
        with self.assertRaises(AssertionError):fixture.run(result)
        self.assertFalse(result['verified'])

    def test_shell_census_distinguishes_real_absence_from_failed_pidof(self):
        def invoke(body):
            return browser_pids(lambda command:subprocess.check_output(
                ['sh','-c','pidof() { '+body+'; }; '+command],text=True,stderr=subprocess.STDOUT))
        self.assertEqual(invoke('return 1'),[])
        self.assertEqual(invoke('echo "42 43"; return 0'),['42','43'])
        for body in ('return 2','return 0','echo 42; return 1'):
            with self.subTest(body=body),self.assertRaises(subprocess.CalledProcessError):invoke(body)

    def test_cli_rejects_nonisolated_home_before_package_or_device_work(self):
        base=['trial','--serial','fixture','--archive','missing.amr','--output','unused','--media-home-actions']
        valid=['--media-actions','--media-native-only','--fixture-directory','unused']
        for extra in ([],valid[:-2],valid+['--chrome-actions'],valid+['--hevc-mse-actions'],
                valid+['--capture-frame-actions'],valid+['--retained-gpu-ownership','unused']):
            with self.subTest(extra=extra),patch.object(sys,'argv',base+extra), \
                    patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Active media Home'):miniapp_rotation_trial.main()
                adb.assert_not_called()
        with patch.object(sys,'argv',base+valid),patch.object(Path,'read_text',side_effect=RuntimeError('package preflight')), \
                patch('miniapp_rotation_trial.subprocess.check_output') as adb:
            with self.assertRaisesRegex(RuntimeError,'package preflight'):miniapp_rotation_trial.main()
            adb.assert_not_called()

    def test_actual_media_runner_preserves_live_rtc_until_home_without_navigation(self):
        # Exercise the real runner's control flow; only external observations are mocked.
        for home in (False,True,'failure'):
            with self.subTest(home=home),tempfile.TemporaryDirectory() as directory:
                navigations=[];active={};evidence={};clients=[]
                class Client:
                    def __init__(self,_):clients.append(self)
                    def call(self,method,params):
                        if method=='Page.navigate':navigations.append(params['url']);return {}
                        if method!='Runtime.evaluate':raise AssertionError(method)
                        return dict(result=dict(value=dict(url=navigations[-1],ready=True)))
                    def close(self):pass
                def checks(endpoint,mode,accelerated,inject,sample,result,**kwargs):
                    result['media_checks']=dict(samples=[dict(page={})],color=dict(frame={},source=[]),media_events=[])
                def callback(url,result):
                    self.assertEqual(url,navigations[-1]);self.assertIn('mode=webrtc&color=1&home=1',url)
                    active.update(url=url)
                    if home=='failure':raise RuntimeError('Home failed')
                    result['verified']=True
                with patch.object(media,'Client',Client),patch.object(media,'get_json',return_value=[dict(type='page',webSocketDebuggerUrl='ws://fixture')]), \
                        patch.object(media,'run_media_checks',side_effect=checks), \
                        patch.object(media,'local_frame_evidence',return_value={}),patch.object(media,'validate_mpp',return_value={}), \
                        patch.object(media,'validate_cpu_output',return_value={}),patch.object(media,'validate_media_scanout',return_value={}), \
                        patch('PIL.Image.open') as image,patch.object(media.subprocess,'check_output',return_value='{}'):
                    arguments=('fixture','http://localhost','http://localhost/rotation-seat.html',False,
                        lambda command:SESSION if command.startswith('cat '+WORK+'/browser-session') else 'log',
                        RUNTIME,WORK,dict(width=960,height=266,toolbar=44,mode='native',session=SESSION),
                        Mock(),Mock(),Path(directory),Path(directory),evidence)
                    if home=='failure':
                        with self.assertRaisesRegex(RuntimeError,'Home failed'):
                            media.run_rotated_media_checks(*arguments,device_probe='/userdisk/pen-probe',active_home=callback)
                    else:
                        media.run_rotated_media_checks(*arguments,device_probe='/userdisk/pen-probe',active_home=callback if home else None)
                if home:
                    self.assertEqual(len(navigations),2)
                    self.assertIn('home=1',navigations[-1]);self.assertTrue(active)
                else:
                    self.assertEqual(len(navigations),3)
                    self.assertEqual(navigations[-1],'http://localhost/rotation-seat.html')
                self.assertNotIn('home=1',navigations[0])


if __name__=='__main__':unittest.main()

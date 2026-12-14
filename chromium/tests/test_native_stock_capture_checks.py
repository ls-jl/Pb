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
"""Real wrapper/CDP-boundary tests; no ADB, device capture or media is performed."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from capture_trial_profile import capture_trial_profile
import native_stock_capture_checks as checks


class RawCaptureCommandTests(unittest.TestCase):
    def test_measured_crop_edges_and_exact_command_classifications(self):
        for name in ('meb', 'y02'):
            profile = capture_trial_profile(name)
            xmin, xmax, ymin, ymax = profile.crop
            for x in (xmin, xmax):
                for y in (ymin, ymax):
                    self.assertEqual(checks.validate_raw_command(f'tap {x} {y}', profile), 'tap')
        for name, opened, closed in (
                ('y02','drag 1 467 190 467 12 500','drag 278 467 100 467 12 500'),
                ('meb','drag 114 480 304 480 12 500','drag 376 480 114 480 12 500')):
            profile = capture_trial_profile(name)
            self.assertEqual(checks.validate_raw_command(opened, profile), 'system-open')
            self.assertEqual(checks.validate_raw_command(closed, profile, system_close=True), 'system-close')
            with self.assertRaises(AssertionError):checks.validate_raw_command(closed, profile)
            with self.assertRaises(AssertionError):checks.validate_raw_command(opened, profile, system_close=True)

    def test_only_the_exact_measured_drag_is_a_system_close_exception(self):
        profile = capture_trial_profile('y02')
        for command in ('tap 100 100', 'drag 1 467 190 467 12 500',
                'drag 278 467 100 467 12 500 ', 'drag 278 467 100 467 12 499'):
            with self.subTest(command=command), self.assertRaises(AssertionError):
                checks.validate_raw_command(command, profile, system_close=True)
        for command in ('tap 113 0', 'drag 278 467 100 467 12 500',
                'drag 114 480 304 480 12 500','drag 376 480 114 480 12 500\n'):
            with self.assertRaises(AssertionError):
                checks.validate_raw_command(command, capture_trial_profile('meb'), system_close=True)
        for name in ('y02','meb'):
            profile=capture_trial_profile(name)
            other=capture_trial_profile('meb' if name=='y02' else 'y02')
            for opened in (False,True):
                with self.assertRaises(AssertionError):
                    checks.validate_raw_command(checks.control_center_command(other,opened),profile,
                        system_close=not opened)

    def test_control_characters_suffixes_alternate_spacing_and_other_operations_fail(self):
        profile = capture_trial_profile('y02')
        commands = ('tap 1 2\n', 'tap 1 2\x00', 'tap 1 2\r', 'tap\t1 2', ' tap 1 2',
            'tap 1  2', 'tap +1 2', 'tap -1 2', 'tap 01 2', 'tap 1.0 2',
            'tap １ 2', 'tap 1 2; true', 'tap 1 2 && true', 'tap 1 2 #ignored',
            'tap 1 2 extra', 'tap 1 $(id)', 'swipe 1 467 190 467 12 500',
            'drag 1 467 190 467 13 500', 'drag 1 467 190 467 12 500\n',
            'drag 1 467 190 467 12 500; true', 'home', 'info', '', None, b'tap 1 2')
        for command in commands:
            with self.subTest(command=command), self.assertRaises(AssertionError):
                checks.validate_raw_command(command, profile)
        for value in (None, 0, 1, 'false'):
            with self.assertRaises(AssertionError):checks.validate_raw_command('tap 1 2', profile, value)

    def test_outside_crop_or_unknown_rotated_geometry_fails_without_input(self):
        for name in ('meb', 'y02'):
            profile = capture_trial_profile(name)
            xmin, xmax, ymin, ymax = profile.crop
            for x, y in ((xmin-1, ymin), (xmax+1, ymin), (xmin, ymin-1), (xmin, ymax+1)):
                with self.subTest(name=name, x=x, y=y), self.assertRaises(AssertionError):
                    checks.validate_raw_command(f'tap {x} {y}', profile)
        profile = capture_trial_profile('y02')
        bad = (replace(profile, serial='phone'), replace(profile, screen=(280,936,0)),
            replace(profile, crop=(0,280,0,935)), replace(profile, inset=80),
            replace(profile, touch_offsets=(113,0)), replace(profile, touch_offsets=(False,0)),
            replace(profile, crop=(0.,279,0,935)), replace(profile, inset=44.),
            capture_trial_profile('y07'), SimpleNamespace())
        for value in bad:
            with self.subTest(profile=value), self.assertRaises(AssertionError):
                checks.validate_raw_command('tap 1 2', value)
        # ALSA numbering/current camera format are not touch geometry authority.
        self.assertEqual(checks.validate_raw_command('tap 1 2', replace(profile, card=0,
            size=(2592,1944))), 'tap')


class CaptureCDPBoundary:
    """Navigation and actor are explicit mocked boundaries; wrapper is real."""
    def __init__(self, fault=None, *, snapshots=None):
        self.fault = fault
        self.profile = capture_trial_profile('y02')
        self.evidence = {}
        self.shell, self.inject = Mock(), Mock()
        self.phase = 'root'
        self.calls, self.connections, self.target_reads = [], [], 0
        self.actor_returned = False
        self.clock = 0
        self.order = []
        self.before_home = Mock(side_effect=self.check_before_home)
        self.snapshots = deepcopy(snapshots)
        self.current_snapshot = None
        self.navigation_observations, self.ready_observations = [], []

    @staticmethod
    def snapshot(target_url=checks.CAPTURE_URL, frame_url=checks.CAPTURE_URL, loader='new', frame_id='frame-1'):
        return dict(target_url=target_url,frame_url=frame_url,loader=loader,frame_id=frame_id)

    def check_before_home(self):
        assert not self.actor_returned and self.order == ['last-native-stop']
        self.order.append('main-before-home')
        if self.fault in ('callback-error', 'swallowed-callback-error'):
            raise RuntimeError('Main GPU scope check failed')

    def now(self):
        self.clock += 1
        return self.clock

    def target(self, url=None):
        return dict(type='page', id='page-1', webSocketDebuggerUrl='ws://127.0.0.1:19381/devtools/page/page-1',
            url=url or (checks.ROOT_URL if self.phase=='root' else checks.CAPTURE_URL))

    def pages(self, url):
        assert url == 'http://127.0.0.1:19381/json/list'
        self.target_reads += 1
        row = self.target()
        if self.phase!='root' and not self.actor_returned and self.snapshots is not None:
            self.current_snapshot = self.snapshots.pop(0) if self.snapshots else self.snapshot()
            self.navigation_observations.append(deepcopy(self.current_snapshot))
            row['url'] = self.current_snapshot['target_url']
        if self.fault=='initial-url' and self.phase=='root':row['url']=checks.ROOT_URL+'&foreign=1'
        if self.fault=='initial-empty' and self.phase=='root':row['url']=''
        if self.fault=='missing-id':row.pop('id')
        if self.fault=='empty-target' and self.phase!='root':row['url']=''
        if self.fault=='redirect' and self.phase!='root':row['url']='http://foreign.test/'
        if self.fault=='target-replaced' and self.phase!='root':row['id']='page-2'
        if self.fault=='socket-replaced' and self.phase!='root':row['webSocketDebuggerUrl']+='replacement'
        if self.fault=='late-target' and self.actor_returned:row['id']='page-2'
        if self.fault=='late-empty' and self.actor_returned:row['url']=''
        if self.fault=='none':return []
        if self.fault=='duplicate' or self.fault=='late-duplicate' and self.actor_returned:return [row, deepcopy(row)]
        return [dict(type='worker', id='worker'),row]

    def client(self, url):
        assert url == 'ws://127.0.0.1:19381/devtools/page/page-1'
        owner = self
        class Client:
            closed = False
            def call(self, method, params):
                owner.calls.append((method, deepcopy(params), owner.actor_returned))
                return owner.call(method, params)
            def close(self):self.closed=True
        client=Client();self.connections.append(client)
        return client

    def call(self, method, params):
        if self.fault=='exception' and method=='Page.getFrameTree':return {'exceptionDetails':{'text':'failed'}}
        if method=='Page.getFrameTree':
            frame=dict(id='frame-1',loaderId='old' if self.phase=='root' or self.fault=='timeout' else
                'actor-reload' if self.actor_returned else 'new',url=checks.ROOT_URL if
                self.phase=='root' or self.fault=='timeout' else checks.CAPTURE_URL)
            if self.phase!='root' and not self.actor_returned and self.current_snapshot is not None:
                frame.update(id=self.current_snapshot['frame_id'],loaderId=self.current_snapshot['loader'],
                    url=self.current_snapshot['frame_url'])
            if self.fault=='initial-frame' and self.phase=='root':frame['url']=checks.CAPTURE_URL
            if self.fault=='frame-replaced' and self.phase!='root':frame['id']='frame-2'
            if self.fault=='unknown-loader' and self.phase!='root':frame['loaderId']='unknown'
            return {'frameTree':{'frame':frame}}
        if method=='Page.navigate':
            assert params=={'url':checks.CAPTURE_URL}
            self.phase='capture'
            if self.fault=='navigate-error':return {'errorText':'net::ERR_FAILED'}
            return {'frameId':'frame-1','loaderId':'old' if self.fault=='same-loader' else 'new'}
        if method=='Runtime.evaluate':
            assert params['returnByValue'] is True
            if params['expression']=='window.captureAVProbe?.()':
                live=dict(tracks={'audio':'live','video':'live'},autoStopped=0,audioFrames=4800,videoFrames=5)
                if self.fault=='ended':live['tracks']['video']='ended'
                if self.fault=='emergency':live['autoStopped']=1
                if self.fault=='no-frames':live['videoFrames']=0
                return {'result':{'value':live}}
            self.ready_observations.append(len(self.navigation_observations))
            return {'result':{'value':dict(url='http://foreign.test/' if self.fault=='evaluate-url' else
                checks.CAPTURE_URL,ready='complete',probe='function',configure='function')}}
        raise AssertionError('Unexpected CDP call: '+method)

    def actor(self, endpoint, shell, inject, work, runtime, session, evidence, profile, *, system_inject=None,
            before_home=None):
        assert (endpoint,work,runtime,session)==('http://127.0.0.1:19381','/owned/work','/owned/runtime','a'*32)
        assert shell is self.shell and inject is self.inject and evidence is self.evidence and profile is self.profile
        assert system_inject is self.inject, 'System gestures bypassed the guarded main callback'
        if self.fault=='invoke-system':
            system_inject(checks.control_center_command(profile,True))
            system_inject(checks.control_center_command(profile,False))
        self.checked_before_home = before_home
        self.order.append('last-native-stop')
        if self.fault != 'missing-callback':
            try:
                before_home()
                if self.fault in ('duplicate-callback', 'swallowed-duplicate-callback'):
                    before_home()
            except (AssertionError, RuntimeError):
                if self.fault not in ('swallowed-callback-error', 'swallowed-duplicate-callback'):
                    raise
        self.order.extend(('final-reload', 'final-start', 'actor-return'))
        self.actor_returned=True
        evidence['capture_av']=dict(accepted=True,raw_media_saved=False,media_transmission=False,
            steps=[dict(kind='pending-home',sample=dict(audioFrames=4800,videoFrames=5))])
        if self.fault=='actor-error':raise RuntimeError('Actor failed')
        if self.fault=='actor-rejected':evidence['capture_av']['accepted']=False
        if self.fault=='not-home':evidence['capture_av']['steps'][-1]['kind']='stopped'
        if self.fault=='saved-media':evidence['capture_av']['raw_media_saved']=True
        if self.fault=='transmitted':evidence['capture_av']['media_transmission']=True

    def run(self):
        with patch.object(checks,'Client',side_effect=self.client), \
             patch.object(checks,'get_json',side_effect=self.pages), \
             patch.object(checks,'run_capture_av_checks',side_effect=self.actor) as actor, \
             patch.object(checks.time,'monotonic',side_effect=self.now),patch.object(checks.time,'sleep'):
            self.mock_actor=actor
            return checks.run_checks('http://127.0.0.1:19381',self.shell,self.inject,
                '/owned/work','/owned/runtime','a'*32,self.evidence,self.profile,before_home=self.before_home)


class NativeStockCaptureWrapperTests(unittest.TestCase):
    def test_exact_navigation_actor_arguments_and_sources_left_live_for_actual_home(self):
        boundary=CaptureCDPBoundary();result=boundary.run()
        self.assertTrue(result['completed'] and result['pending_home'])
        self.assertFalse(result['home_completed'] or result['gpu_verified_by_wrapper'])
        self.assertTrue(boundary.evidence['capture_av']['accepted'])
        self.assertEqual(result['final']['loader'],'actor-reload')
        boundary.mock_actor.assert_called_once()
        self.assertEqual(boundary.mock_actor.call_args.kwargs,
            dict(system_inject=boundary.inject,before_home=boundary.checked_before_home))
        self.assertIsNot(boundary.checked_before_home,boundary.before_home)
        boundary.before_home.assert_called_once_with()
        self.assertEqual(boundary.order,
            ['last-native-stop','main-before-home','final-reload','final-start','actor-return'])
        self.assertEqual([m for m,_,_ in boundary.calls].count('Page.navigate'),1)
        self.assertFalse(any(m in ('Page.navigate','Page.reload','Page.close') for m,_,after in boundary.calls if after))
        self.assertTrue(all(c.closed for c in boundary.connections))
        boundary.shell.assert_not_called();boundary.inject.assert_not_called()

    def test_both_skus_system_gestures_actually_use_the_passed_main_callback(self):
        for name in ('y02','meb'):
            boundary=CaptureCDPBoundary('invoke-system');boundary.profile=capture_trial_profile(name)
            with self.subTest(profile=name):
                boundary.run()
                self.assertEqual([call.args[0] for call in boundary.inject.call_args_list],
                    [checks.control_center_command(boundary.profile,opened) for opened in (True,False)])
                boundary.shell.assert_not_called()
                self.assertTrue(boundary.evidence['capture_av']['accepted'])

    def test_pending_empty_target_accepts_only_known_old_or_new_document_then_two_new_snapshots(self):
        snap=CaptureCDPBoundary.snapshot
        for pending in (snap('',checks.ROOT_URL,'old'),snap('')):
            boundary=CaptureCDPBoundary(snapshots=[pending,snap(),snap()])
            with self.subTest(pending=pending):
                result=boundary.run()
                self.assertTrue(result['completed'])
                self.assertEqual(boundary.ready_observations,[3])
                self.assertEqual(result['navigation'],dict(target_id='page-1',frame_id='frame-1',
                    initial_loader='old',loader='new',url=checks.CAPTURE_URL))
                self.assertEqual([m for m,_,_ in boundary.calls].count('Page.navigate'),1)
                boundary.mock_actor.assert_called_once()
                boundary.shell.assert_not_called();boundary.inject.assert_not_called()

    def test_empty_or_mixed_pending_snapshot_resets_consecutive_confirmation(self):
        snap=CaptureCDPBoundary.snapshot
        for unready in (snap(''),snap('',checks.ROOT_URL,'old'),
                snap(checks.ROOT_URL),snap(checks.CAPTURE_URL,checks.ROOT_URL,'old')):
            boundary=CaptureCDPBoundary(snapshots=[snap(),unready,snap(),snap()])
            with self.subTest(unready=unready):
                boundary.run()
                self.assertEqual(boundary.ready_observations,[4])

    def test_pending_empty_does_not_hide_unknown_document_frame_loader_or_origin(self):
        snap=CaptureCDPBoundary.snapshot
        cases=(snap('',checks.ROOT_URL,'new'),snap('',checks.CAPTURE_URL,'old'),
            snap('',checks.CAPTURE_URL,'unknown'),snap('',checks.ROOT_URL,'unknown'),
            snap('',checks.CAPTURE_URL,'new','frame-2'),snap('','http://foreign.test/','new'),
            snap('','about:blank','new'),snap('','', 'new'),snap('http://foreign.test/'),
            snap(checks.CAPTURE_URL+'?foreign=1'),snap(checks.ROOT_URL+'&foreign=1'),
            snap(None))
        for pending in cases:
            boundary=CaptureCDPBoundary(snapshots=[pending,snap(),snap()])
            with self.subTest(pending=pending),self.assertRaises(AssertionError):boundary.run()
            boundary.mock_actor.assert_not_called()
            self.assertEqual(boundary.ready_observations,[])
            self.assertFalse(boundary.evidence['native_stock_capture']['completed'])
            self.assertTrue(all(c.closed for c in boundary.connections))

    def test_empty_target_after_confirmation_or_actor_is_not_pending(self):
        snap=CaptureCDPBoundary.snapshot
        boundary=CaptureCDPBoundary(snapshots=[snap(),snap(),snap('')])
        with self.assertRaisesRegex(AssertionError,'Incomplete system AV target'):boundary.run()
        boundary.mock_actor.assert_not_called()
        boundary=CaptureCDPBoundary('late-empty')
        with self.assertRaisesRegex(AssertionError,'Incomplete system AV target'):boundary.run()
        boundary.mock_actor.assert_called_once()
        self.assertFalse(boundary.evidence['native_stock_capture']['completed'])

    def test_empty_pending_retains_exact_target_socket_and_confirmed_source_context(self):
        snap=CaptureCDPBoundary.snapshot
        for fault in ('missing-id','target-replaced','socket-replaced'):
            boundary=CaptureCDPBoundary(fault,snapshots=[snap('')])
            with self.subTest(fault=fault),self.assertRaises(AssertionError):boundary.run()
            boundary.mock_actor.assert_not_called()
            self.assertEqual(boundary.ready_observations,[])
        for changed in (snap(checks.ROOT_URL,checks.ROOT_URL,'old'),snap(loader='unknown'),
                snap(frame_id='frame-2'),snap(frame_url='http://foreign.test/')):
            boundary=CaptureCDPBoundary(snapshots=[snap(),snap(),changed])
            with self.subTest(changed=changed),self.assertRaises(AssertionError):boundary.run()
            boundary.mock_actor.assert_not_called()
            self.assertFalse(boundary.evidence['native_stock_capture']['completed'])

    def test_never_settled_empty_target_uses_original_deadline_without_evaluation_or_replay(self):
        boundary=CaptureCDPBoundary('empty-target')
        with self.assertRaisesRegex(AssertionError,'Exact AV document did not become ready'):boundary.run()
        self.assertEqual(boundary.clock,11)
        self.assertEqual([m for m,_,_ in boundary.calls].count('Page.navigate'),1)
        self.assertFalse(any(m=='Runtime.evaluate' for m,_,_ in boundary.calls))
        boundary.mock_actor.assert_not_called();boundary.before_home.assert_not_called()
        boundary.shell.assert_not_called();boundary.inject.assert_not_called()
        self.assertTrue(all(c.closed for c in boundary.connections))

    def test_wrong_ambiguous_or_replaced_document_never_calls_actor(self):
        for fault in ('none','duplicate','initial-url','initial-empty','missing-id','empty-target','redirect','target-replaced',
                'socket-replaced','exception','initial-frame','frame-replaced','unknown-loader',
                'same-loader','navigate-error','evaluate-url','timeout'):
            boundary=CaptureCDPBoundary(fault)
            with self.subTest(fault=fault),self.assertRaises((AssertionError,KeyError)):
                boundary.run()
            boundary.mock_actor.assert_not_called()
            self.assertTrue(all(c.closed for c in boundary.connections))
            boundary.shell.assert_not_called();boundary.inject.assert_not_called()

    def test_actor_failure_or_sources_not_left_live_cannot_be_accepted_or_cleaned_by_wrapper(self):
        for fault in ('actor-error','actor-rejected','not-home','ended','emergency','no-frames',
                'saved-media','transmitted','late-target','late-duplicate'):
            boundary=CaptureCDPBoundary(fault)
            with self.subTest(fault=fault),self.assertRaises((AssertionError,RuntimeError)):
                boundary.run()
            self.assertFalse(boundary.evidence['native_stock_capture']['completed'])
            self.assertTrue(all(c.closed for c in boundary.connections))
            self.assertFalse(any(m in ('Page.navigate','Page.reload','Page.close') for m,_,after in boundary.calls if after))
            boundary.shell.assert_not_called();boundary.inject.assert_not_called()

    def test_reused_scope_or_invalid_session_fails_before_any_cdp_or_actor(self):
        for evidence, session in (({'capture_av':{}},'a'*32),({'native_stock_capture':{}},'a'*32),
                ({},''),({},'A'*32),({},None)):
            with self.subTest(evidence=evidence,session=session),patch.object(checks,'get_json') as read, \
                 patch.object(checks,'Client') as client,patch.object(checks,'run_capture_av_checks') as actor:
                with self.assertRaises(AssertionError):
                    checks.run_checks('endpoint',Mock(),Mock(),'/work','/runtime',session,evidence,
                        capture_trial_profile('y02'),before_home=Mock())
                read.assert_not_called();client.assert_not_called();actor.assert_not_called()

    def test_before_home_is_required_callable_before_any_io_or_evidence_mutation(self):
        args=('endpoint',Mock(),Mock(),'/work','/runtime','a'*32,{},capture_trial_profile('y02'))
        with patch.object(checks,'get_json') as read,patch.object(checks,'Client') as client, \
             patch.object(checks,'run_capture_av_checks') as actor:
            with self.assertRaises(TypeError):checks.run_checks(*args)
            for value in (None,False,1,'callback'):
                with self.subTest(value=value),self.assertRaises(AssertionError):
                    checks.run_checks(*args,before_home=value)
            self.assertEqual(args[6],{})
            read.assert_not_called();client.assert_not_called();actor.assert_not_called()

    def test_missing_duplicate_or_failed_callback_cannot_accept_even_if_actor_swallows_failure(self):
        for fault in ('missing-callback','duplicate-callback','swallowed-duplicate-callback',
                'callback-error','swallowed-callback-error'):
            boundary=CaptureCDPBoundary(fault)
            with self.subTest(fault=fault),self.assertRaises((AssertionError,RuntimeError)):
                boundary.run()
            self.assertFalse(boundary.evidence['native_stock_capture']['completed'])
            self.assertEqual(boundary.before_home.call_count,0 if fault=='missing-callback' else 1)
            self.assertFalse(any(after for _,_,after in boundary.calls))
            self.assertTrue(all(c.closed for c in boundary.connections))
            if fault in ('duplicate-callback','callback-error'):
                self.assertNotIn('final-start',boundary.order)
            boundary.shell.assert_not_called();boundary.inject.assert_not_called()

    def test_saved_callback_cannot_run_again_after_actor_returns_or_raises(self):
        for fault in (None,'actor-error','callback-error','missing-callback'):
            boundary=CaptureCDPBoundary(fault)
            if fault is None:boundary.run()
            else:
                with self.assertRaises((AssertionError,RuntimeError)):boundary.run()
            calls=boundary.before_home.call_count
            with self.subTest(fault=fault),self.assertRaises(AssertionError):
                boundary.checked_before_home()
            self.assertEqual(boundary.before_home.call_count,calls)


class PendingHomeWitnessTests(unittest.TestCase):
    def witness(self, fault=None):
        boundary=CaptureCDPBoundary(fault);boundary.phase='capture';boundary.actor_returned=True
        expected=dict(target_id='page-1',frame_id='frame-1',loader='actor-reload')
        if fault=='wrong-expected-loader':expected['loader']='old'
        if fault=='wrong-expected-frame':expected['frame_id']='frame-2'
        if fault=='wrong-expected-target':expected['target_id']='page-2'
        original=deepcopy(expected)
        with patch.object(checks,'Client',side_effect=boundary.client), \
             patch.object(checks,'get_json',side_effect=boundary.pages), \
             patch.object(checks,'run_capture_av_checks',side_effect=AssertionError('Must not restart capture')) as actor, \
             patch.object(checks.time,'sleep',side_effect=AssertionError('Must not retry')), \
             patch.object(checks.time,'monotonic',side_effect=AssertionError('No new timeout')):
            self.boundary=boundary
            try:return checks.pending_home_check('http://127.0.0.1:19381',expected)
            finally:
                self.assertEqual(expected,original)
                actor.assert_not_called()
                boundary.shell.assert_not_called();boundary.inject.assert_not_called()
                self.assertTrue(all(c.closed for c in boundary.connections))
                self.assertTrue(all(m in ('Page.getFrameTree','Runtime.evaluate') for m,_,_ in boundary.calls))
                self.assertTrue(all(params.get('expression')=='window.captureAVProbe?.()'
                    for method,params,_ in boundary.calls if method=='Runtime.evaluate'))

    def test_fresh_exact_document_and_live_counts_without_actions_or_guard_renewal(self):
        self.assertEqual(self.witness(),dict(target_id='page-1',frame_id='frame-1',loader='actor-reload',
            audio_frames=4800,video_frames=5,auto_stopped=0))
        self.assertEqual(self.boundary.target_reads,2)
        self.assertEqual([m for m,_,_ in self.boundary.calls],
            ['Page.getFrameTree','Runtime.evaluate','Page.getFrameTree'])

    def test_expired_guard_ended_track_or_replaced_document_never_counts_as_active_home(self):
        for fault in ('emergency','ended','no-frames','none','duplicate','redirect','late-target','late-empty',
                'exception','frame-replaced','wrong-expected-loader','wrong-expected-frame','wrong-expected-target'):
            with self.subTest(fault=fault),self.assertRaises((AssertionError,KeyError)):
                self.witness(fault)

    def test_missing_final_identity_fails_before_any_cdp_observation(self):
        for value in (None,{},dict(target_id='page-1',frame_id='frame-1',loader=''),
                dict(target_id='page-1',frame_id=True,loader='loader')):
            with self.subTest(value=value),patch.object(checks,'get_json') as read,patch.object(checks,'Client') as client:
                with self.assertRaises(AssertionError):checks.pending_home_check('endpoint',value)
                read.assert_not_called();client.assert_not_called()


if __name__=='__main__':unittest.main()

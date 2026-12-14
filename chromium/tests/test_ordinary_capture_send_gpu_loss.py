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
"""Execute the independent-call fault driver; OS/GPU/RTC boundaries are fakes."""
import copy
import ast
import hashlib
import itertools
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock,patch
import ordinary_capture_send_gpu_loss as probe
import ordinary_y07_ui_trial as actor


class IndependentCaptureRecovery(unittest.TestCase):
    def test_actual_source_ledger_binds_recovery_under_sender_not_frame_workload(self):
        tree=ast.parse(Path(actor.__file__).read_text())
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        start=next(i for i,n in enumerate(main.body) if isinstance(n,ast.Assign) and
            any(isinstance(t,ast.Name) and t.id=='helper_names' for t in n.targets))
        end=next(i for i,n in enumerate(main.body) if isinstance(n,ast.FunctionDef) and n.name=='log')
        code=compile(ast.Module(body=main.body[start:end],type_ignores=[]),actor.__file__,'exec')
        for fault in (False,True):
            result={};args=SimpleNamespace(wake_display=False,capture_send_actions=True,visibility_copy_probe=None,
                capture_frame_actions=False,capture_send_gpu_loss_actions=fault,capture_send_soak_seconds=0)
            exec(code,dict(args=args,result=result,Path=Path,hashlib=hashlib,__file__=actor.__file__))
            self.assertEqual(result.get('capture_send_gpu_loss_requested',False),fault)
            for name in ('ordinary_capture_send_gpu_loss.py','native_capture_gpu_loss.py'):
                self.assertEqual(name in result['collector_inputs'],fault)
                if fault:self.assertEqual(result['collector_inputs'][name],hashlib.sha256(Path(actor.__file__).with_name(name).read_bytes()).hexdigest())

    def state(self,role,advanced=False):
        tracks=[dict(id='a',kind='audio'),dict(id='v',kind='video')]
        return dict(role=role,gpuLossTrial=True,captureSource=True,trusted=True,started=True,
            finished=False,error='',connection='connected',remoteConnection='connected',s='a'*32,
            rtcIdentity=dict(document='12345678-1234-1234-1234-123456789abc',pairs=1,offers=1,
                sourceTracks=tracks if role=='sender' else [],remoteTracks=tracks if role=='receiver' else []),
            captureTracks=[dict(kind=k,state='live') for k in ('audio','video')],
            videoCodec='video/H264',videoEncoder='PenMppVideoEncoder',powerEfficientEncoder=True,
            sentWidth=640,sentHeight=480,encoded=160 if advanced else 120,decoded=160 if advanced else 120,
            advancingFrames=40 if advanced else 20,decodedAudioFrames=150000 if advanced else 48000,
            audioPackets=250 if advanced else 120,received=9 if advanced else 8,echoed=9 if advanced else 8)

    def scope(self,new=False):
        return dict(scope={'scope':'scoped','processes':[
            dict(role=role,pid=pid,birth=str(birth),mali_maps=['mali'] if role in ('gpu','weston') else [])
            for role,pid,birth in (('browser',42,88),('gpu',44 if new else 43,100 if new else 99),
                ('renderer',45,101),('weston',46,102))]},renderer=dict(generation=1,presentation_epoch=2 if new else 1))

    def run_driver(self,fault='none'):
        initial,final=self.scope(),self.scope(True);before=self.state('sender');after=self.state('sender',True)
        remote_before=self.state('receiver');remote_after=self.state('receiver',True)
        if fault=='software':after['videoEncoder']='OpenH264'
        if fault=='track':after['rtcIdentity']['sourceTracks'][0]['id']='new'
        if fault=='document':after['rtcIdentity']['document']='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
        if fault=='peer':after['rtcIdentity']['pairs']=2
        if fault=='renderer':final['scope']['processes'][2]['birth']='999'
        if fault=='stalled':remote_after['decoded']=remote_before['decoded']
        browser={'pid':42,'birth':'88'};gpu={'pid':43,'birth':'99'};new_gpu={'pid':44,'birth':'100'}
        if fault=='same-gpu':new_gpu=gpu
        calls=[];result={};count=itertools.count()
        log='Pen capture consent opened id=1\n[44:1:date] PenMppVideoEncoder ready codec=H264\n'
        if fault!='native-output':log+='[44:1:date] PenMppVideoEncoder output frames=121\n'
        def shell(command):
            calls.append(command)
            if 'kill -KILL ' in command:return 'NO' if fault=='signal' else 'PEN_GPU_SIGNALLED'
            if command=='cat /owned/work/chromium.log':return log
            if command=='cat /proc/43/stat 2>/dev/null || true':return ''
            raise AssertionError(command)
        peer=SimpleNamespace(verify=Mock(side_effect=[{'state':remote_before},{'state':remote_after}]),
            observe=lambda:copy.deepcopy(remote_after),ping=Mock(return_value=9))
        def verifier(*args):
            if fault=='owner':raise AssertionError('bad owner')
            return browser,(gpu if args[5] is initial['scope'] else new_gpu)
        def renderer(*args):
            epoch=3 if fault=='epoch' else 1 if fault=='no-presentation' else 2
            return dict(generation=1,presentation_epoch=epoch)
        read=Mock(side_effect=itertools.chain([before],itertools.repeat(after)))
        resources=dict(gpu=dict(pid='44',birth='100',descriptor_method='native-proc-v1',mpp_fds=0 if fault=='mpp' else 1))
        with patch.object(probe,'observe_capture_send_gpu',side_effect=[initial,final]),\
                patch.object(probe,'verify_fault_owner',side_effect=verifier),\
                patch.object(probe,'ordinary_camera_owner',return_value={'pid':'50','birth':'1'}),\
                patch.object(probe,'ordinary_audio_owner',return_value={'pid':'51','birth':'1'}),\
                patch.object(probe,'observe_renderer',side_effect=renderer),\
                patch.object(probe,'sample_media_resources',return_value=resources):
            run=lambda:probe.run_gpu_loss(shell,'/owned/work','/owned','a'*32,{'pid':'41'},read,peer,
                {'pid':'42','birth':'88'},object(),object(),result,clock=lambda:next(count),sleep=lambda _:None)
            if fault=='none':run();self.assertTrue(result['verified']);peer.verify.assert_any_call(9)
            else:
                with self.assertRaises(AssertionError):run()
                self.assertFalse(result['verified'])
        signals=[command for command in calls if 'kill -KILL ' in command]
        self.assertEqual(len(signals),0 if fault=='owner' else 1)
        if signals:
            self.assertIn('kill -KILL 43',signals[0]);self.assertIn('42:42:99',signals[0])
            self.assertIn('readlink /proc/43/exe',signals[0])
        self.assertFalse(any('insmod' in command or 'kill -KILL 42' in command for command in calls))
        return result

    def test_actual_driver_only_replaces_gpu_and_requires_native_continuing_media(self):
        self.run_driver()
        for fault in ('owner','signal','same-gpu','software','track','document','peer','renderer',
                'stalled','native-output','epoch','no-presentation','mpp'):
            with self.subTest(fault=fault):self.run_driver(fault)

    def test_new_cli_guard_refuses_wrong_device_and_missing_sender_before_io(self):
        base=['trial','--serial','7G12000010905426','--archive','absent','--output','unused',
            '--capture-send-gpu-loss-actions','--capture-send-actions','--gpu-actions',
            '--fixture-directory','unused','--remote-media-host','unused']
        for changes in (['--serial','MEB0400008900794'],['--serial','phone']):
            with patch.object(sys,'argv',base+changes),patch.object(actor,'verify_ordinary_archive') as archive,\
                    patch.object(actor.subprocess,'check_output') as device:
                with self.assertRaisesRegex(AssertionError,'Independent capture GPU loss'):actor.main()
                archive.assert_not_called();device.assert_not_called()
        for removed in ('--capture-send-actions','--gpu-actions'):
            with patch.object(sys,'argv',[arg for arg in base if arg!=removed]),patch.object(actor,'verify_ordinary_archive') as archive:
                with self.assertRaisesRegex(AssertionError,'Independent capture GPU loss'):actor.main()
                archive.assert_not_called()
        for mode in ('native','rotate90','rotate180','rotate270'):
            with patch.object(sys,'argv',base+['--browser-mode',mode]),\
                    patch.object(actor,'verify_ordinary_archive',side_effect=RuntimeError('sealed archive boundary')),\
                    patch.object(actor.subprocess,'check_output') as device:
                with self.assertRaisesRegex(RuntimeError,'sealed archive boundary'):actor.main()
                device.assert_not_called()

    def test_soak_admission_precedes_all_device_or_archive_access(self):
        base=['trial','--serial','7G12000010905426','--archive','absent','--output','unused',
            '--capture-send-actions','--gpu-actions','--fixture-directory','unused',
            '--remote-media-host','unused','--capture-send-soak-seconds','900']
        for changes in ([],['--capture-send-gpu-loss-actions','--browser-mode','rotate90'],
                ['--capture-send-gpu-loss-actions','--serial','phone']):
            with self.subTest(changes=changes),patch.object(sys,'argv',base+changes),\
                    patch.object(actor,'verify_ordinary_archive') as archive,\
                    patch.object(actor.subprocess,'check_output') as device:
                with self.assertRaises(AssertionError):actor.main()
                archive.assert_not_called();device.assert_not_called()


if __name__=='__main__':unittest.main()

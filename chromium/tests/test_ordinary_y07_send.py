# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual ordinary sender/profile/cleanup paths; hardware remains separately tested."""
import copy
import ast
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from test_ordinary_package_trial import write_preflight_archive
from launch_archive_fixture import update_launch_fixture, synthetic_mpp_receipts, snapshot_project
import package_launch
from unittest.mock import patch

import ordinary_capture_send_checks as checks
import ordinary_y07_ui_trial as trial
from capture_trial_profile import capture_trial_profile


class Y07SendTests(unittest.TestCase):
    def geometry(self, y07=True):
        return dict(panel=[568,1210] if y07 else [960,266], toolbar=80 if y07 else 44,
            allow=[288,655,224,44] if y07 else [490,150,200,44],
            deny=[56,655,224,44] if y07 else [270,150,200,44])

    def test_actual_profile_guard_binds_hardware_not_a_page_title(self):
        meb=capture_trial_profile('meb')
        y07=replace(capture_trial_profile('y07'),size=(960,720))
        checks.validate_capture_send_profile(meb,self.geometry(False),False)
        checks.validate_capture_send_profile(y07,self.geometry(),True)
        for mode in ('native','rotate90','rotate180','rotate270'):
            landscape=mode in ('rotate90','rotate270')
            geometry=dict(panel=[1210,568] if landscape else [568,1210],toolbar=44 if landscape else 80,
                allow=[609,334,224,44] if landscape else [288,655,224,44],
                deny=[377,334,224,44] if landscape else [56,655,224,44])
            checks.validate_capture_send_profile(y07,geometry,True,mode)
            with self.assertRaises(AssertionError):checks.validate_capture_send_profile(meb,geometry,False,mode)
            for wrong in (dict(geometry,panel=list(reversed(geometry['panel']))),
                    dict(geometry,toolbar=80 if landscape else 44),dict(geometry,allow=[0,0,2000,44])):
                with self.assertRaises(AssertionError):checks.validate_capture_send_profile(y07,wrong,True,mode)
        for profile,geometry,gpu in ((y07,self.geometry(),False),(meb,self.geometry(False),True),
                (replace(y07,card=0),self.geometry(),True),
                (replace(y07,device=1),self.geometry(),True),
                (replace(y07,camera='/dev/video0'),self.geometry(),True),
                (replace(y07,serial='phone'),self.geometry(),True),
                (y07,dict(panel=[1210,568],toolbar=44),True),
                (y07,dict(panel=[568,1210],toolbar=44),True)):
            with self.subTest(profile=profile,geometry=geometry,gpu=gpu),self.assertRaises(AssertionError):
                checks.validate_capture_send_profile(profile,geometry,gpu)

    def test_actual_library_guard_requires_native_encoder_and_scoped_mali(self):
        root='/owned/runtime'
        native=[root+'/lib/libpen_mpp_encoder.so.2',root+'/lib/librockchip_mpp.so.1']
        self.assertTrue(checks.validate_capture_send_libraries(native,root,False))
        self.assertTrue(checks.validate_capture_send_libraries(native+[root+'/gpu/mali/lib/libmali.so.1'],root,True))
        self.assertFalse(checks.validate_capture_send_libraries(native[:1],root,False))
        for libraries,gpu in ((native,True),(native+['/usr/lib/libmali.so'],True),
                (native+[root+'/gpu/mali/lib/libmali.so.1'],False),
                (native+[root+'/lib/libv4l-rkmpp.so'],False),
                (native+[root+'/lib/libpen_mpp_encoder.so.1'],False),
                ([name.replace('encoder.so.2','encoder.so.1') for name in native],False)):
            with self.subTest(libraries=libraries,gpu=gpu),self.assertRaises(AssertionError):
                checks.validate_capture_send_libraries(libraries,root,gpu)

    def test_sender_scope_is_isolated_before_archive_or_adb_access(self):
        base=['trial','--serial','7G12000010905426','--archive','absent','--output','unused',
            '--capture-send-actions','--fixture-directory','unused']
        for extra in ([],['--gpu-actions'],['--gpu-actions','--remote-media-host','unused','--serial','phone'],
                ['--gpu-actions','--remote-media-host','unused','--capture-frame-actions'],
                ['--gpu-actions','--remote-media-host','unused','--compositor-loss-actions'],
                ['--gpu-actions','--remote-media-host','unused','--ime-long-text-actions']):
            with self.subTest(extra=extra),patch.object(sys,'argv',base+extra),\
                    patch.object(trial,'verify_ordinary_archive') as archive,\
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(AssertionError,'Real-source Y07 sender requires'):trial.main()
                archive.assert_not_called();device.assert_not_called()

    def test_packaged_encoder_is_checked_before_adb_or_host_receiver_start(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(package_launch, 'PROJECT', snapshot_project(Path(directory)/'project')):
            root=Path(directory);(root/'remote-rtc-seat.html').write_text('fixture')
            archive=write_preflight_archive(root,gpu=True)
            (root/'chrome').write_bytes(b'host fixture')
            metadata=dict(capture_policy='system-ask',gpu_kernel_policy='existing-device-only',
                embedder_inputs={'pen_browser/pen_web_dialog_state.h':hashlib.sha256(
                    (trial.PROJECT/'chromium/embedder/pen_web_dialog_state.h').read_bytes()).hexdigest()},
                mpp_encoder_inputs=synthetic_mpp_receipts(trial.PROJECT)[1])
            argv=['trial','--serial','7G12000010905426','--archive',str(archive),'--output',str(root/'not-created'),
                '--capture-send-actions','--gpu-actions','--remote-media-host',str(root/'chrome'),
                '--fixture-directory',str(root)]
            for mode,enabled in ((mode,enabled) for mode in ('native','rotate90','rotate180','rotate270') for enabled in (True,False)):
                update_launch_fixture(archive,{'mpp_encoder':enabled},metadata)
                with self.subTest(mode=mode,enabled=enabled),patch.object(sys,'argv',argv+['--browser-mode',mode]),\
                        patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}),\
                        patch.object(trial.subprocess,'check_output',side_effect=RuntimeError('first device boundary')) as device:
                    with self.assertRaisesRegex(RuntimeError if enabled else AssertionError,
                            'first device boundary' if enabled else 'packaged native encoder'):trial.main()
                    if not enabled:device.assert_not_called()

    def test_peer_cleanup_always_attempts_forward_removal_and_does_not_claim_failure_success(self):
        events=[]
        peer=SimpleNamespace(process=SimpleNamespace(poll=lambda:0),identity={'owned':True},close=lambda:events.append('peer'))
        result={}
        self.assertTrue(checks.close_capture_send_peer(peer,'12345',lambda *args:events.append(args),result))
        self.assertEqual(events,['peer',('forward','--remove','tcp:12345')])
        self.assertTrue(result['host_receiver_closed'] and result['signaling_forward_removed'])
        def failed():events.append('failed-peer');raise RuntimeError('close failed')
        peer.close=failed;events.clear();result={}
        self.assertFalse(checks.close_capture_send_peer(peer,'12345',lambda *args:events.append(args),result))
        self.assertEqual(events,['failed-peer',('forward','--remove','tcp:12345')])
        self.assertFalse(result.get('host_receiver_closed',False))
        self.assertIn('host_receiver_cleanup_error',result)
        events.clear();peer.close=lambda:events.append('peer')
        def forward(*args):raise RuntimeError('forward failed')
        result={};self.assertFalse(checks.close_capture_send_peer(peer,'12345',forward,result))
        self.assertTrue(result['host_receiver_closed'])
        self.assertFalse(result.get('signaling_forward_removed',False))

    def test_actual_adb_transport_preserves_invalid_firmware_mapping_name_bytes(self):
        tree=ast.parse(Path(trial.__file__).read_text())
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        node=next(n for n in main.body if isinstance(n,ast.FunctionDef) and n.name=='adb')
        calls=[]
        def output(command,**kwargs):
            calls.append((command,kwargs))
            return b'[anon:name\xff]\r\n'.decode(kwargs['encoding'],kwargs['errors'])
        env=dict(args=SimpleNamespace(serial='7G12000010905426'),subprocess=SimpleNamespace(check_output=output,DEVNULL=-3))
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(trial.__file__),'exec'),env)
        self.assertEqual(env['adb']('shell','read-only'), '[anon:name\udcff]\n')
        self.assertEqual(calls[0][0],['adb','-s','7G12000010905426','shell','read-only'])

    def test_actual_gpu_observer_requires_presented_current_generation_and_full_scope(self):
        rows=[dict(role=role,pid=i,birth=str(i),mali_maps=['/owned/gpu/mali/lib/libmali.so.1']
            if role in ('gpu','weston') else []) for i,role in enumerate(('browser','renderer','gpu','weston'),1)]
        record=dict(generation=1,presentation_epoch=1)
        with patch('native_session_readiness.scoped_identity',return_value={'pid':'10'}),\
                patch('collect_gpu_scope.collect_rows',return_value=rows),\
                patch('native_renderer_evidence.observe_renderer',return_value=record) as observe:
            result=checks.observe_capture_send_gpu(lambda command:'owned','/work','/owned','a'*32)
            self.assertEqual(result['renderer'],record)
            self.assertEqual(observe.call_args.args[2],'a'*32)
            for invalid in (None,dict(generation=2,presentation_epoch=1),dict(generation=1,presentation_epoch=2)):
                observe.return_value=invalid
                with self.assertRaises(AssertionError):checks.observe_capture_send_gpu(lambda c:'owned','/work','/owned','a'*32)
            observe.return_value=record;rows[0]['mali_maps']=['/owned/gpu/mali/lib/libmali.so.1']
            with self.assertRaisesRegex(ValueError,'Mali leaked'):checks.observe_capture_send_gpu(lambda c:'owned','/work','/owned','a'*32)

    def test_actual_full_sender_uses_y07_pcm_and_gpu_identity_and_requires_native_stop(self):
        profile=replace(capture_trial_profile('y07'),size=(960,720));geometry=self.geometry()
        geometry.update(allow=[288,655,224,44],deny=[56,655,224,44])
        runtime='/owned';phase=[0];clock=[0.0];commands=[];taps=[];gpu_identity=[('10','99')]
        base=dict(v=1,s='a'*32,n=1,role='sender',producer='pen',captureSource=True,secure=True,
            error='',stopReason='',started=False,finished=False,trusted=False,generatedFrames=0,
            frames=0,encoded=0,audioPackets=0,received=0,echoed=0,sentWidth=0,sentHeight=0,
            view=[568,1130],button=[120,20,280,48],captureTracks=[],
            captureSettings={'video':{'width':640,'height':480,'frameRate':15},'audio':{'sampleRate':48000}})
        def state():
            value=copy.deepcopy(base)
            if phase[0]>=2:
                value.update(n=2,started=True,trusted=True,encoded=150,sentWidth=640,sentHeight=480,
                    received=8,echoed=8,connection='connected',videoCodec='video/H264',audioCodec='audio/opus',
                    captureTracks=[dict(kind=k,state='live') for k in ('video','audio')])
            if phase[0]==3:
                value.update(n=3,finished=True,stopReason='native-ended')
                for track in value['captureTracks']:track['state']='ended'
            return value
        def log():
            value='Pen capture consent opened id=1\n' if phase[0]>=1 else ''
            if phase[0]>=2:value+='Pen capture permission result granted=1 mask=3\nPen capture started id=1\nPenMppVideoEncoder ready codec=H264\nPenMppVideoEncoder output frames=121\n'
            if phase[0]==3:value+='Pen capture revoked removed=1 stops=1\n'
            return value
        libraries=[runtime+'/lib/libpen_mpp_encoder.so.2',runtime+'/lib/librockchip_mpp.so.1',runtime+'/gpu/mali/lib/libmali.so.1']
        def shell(command):
            commands.append(command)
            if command.startswith('sqlite3 '):return 'PENSEND1:'+json.dumps(state())
            if command=='cat /work/chromium.log':return log()
            if command in ('cat /proc/asound/card1/pcm0c/sub0/hw_params','cat /proc/asound/card0/pcm1c/sub0/hw_params'):return 'actual-pdm'
            if command=='cat /proc/10/maps':return 'mapping boundary'
            if command=='cat /proc/10/stat':return 'identity boundary'
            raise AssertionError(command)
        def inject(x,y):taps.append((x,y));phase[0]+=1
        def observation(*args):
            pid,birth=gpu_identity.pop(0) if len(gpu_identity)>1 else gpu_identity[0]
            return {'scope':{'processes':[dict(role=role,pid=pid if role=='gpu' else role,birth=birth)
                for role in ('browser','renderer','gpu','weston','zygote')]}}
        peer=SimpleNamespace(start=lambda:None,prepare=lambda:'a'*32,
            observe=lambda:dict(error='',finished=False,decoded=160,decodedAudioFrames=96000,audioPackets=200,received=8,echoed=8),
            verify=lambda:dict(independent_host_receiver=True))
        resources=dict(gpu=dict(pid='10',birth='99'))
        def run(selected_profile=profile,gpu=True,selected_geometry=geometry,selected_mode='native',native_fds=False,mpp_fds=1):
            value={}
            base['view']=[selected_geometry['panel'][0],selected_geometry['panel'][1]-selected_geometry['toolbar']]
            actual_libraries=libraries if gpu else libraries[:2]
            resources['gpu']=dict(pid='10',birth='99',**(dict(descriptor_method='native-proc-v1',
                descriptor_census='complete',mpp_fds=mpp_fds,descriptor_snapshot_retries=0) if native_fds else {}))
            with patch.object(checks,'ordinary_browser_owner',return_value={'pid':'1'}),\
                    patch.object(checks,'ordinary_audio_owner',return_value={'pid':'2'}) as audio,\
                    patch.object(checks,'ordinary_camera_owner',return_value={'pid':'3'}),\
                    patch.object(checks,'capture_sources_idle',side_effect=lambda shell,p:phase[0] in (0,3)),\
                    patch.object(checks,'read_encoder_sessions',return_value=''),\
                    patch.object(checks,'sample_media_resources',return_value=resources) as sample,\
                    patch.object(checks,'owned_fd_listing',return_value=('10 -> /dev/mpp_service',0)) as legacy,\
                    patch.object(checks,'stat_identity',return_value={'birth':'99'}),\
                    patch.object(checks,'checked_mappings',return_value=['mapping '+p for p in actual_libraries]),\
                    patch.object(checks,'observe_capture_send_gpu',side_effect=observation) as gpu_read,\
                    patch.object(checks.time,'monotonic',side_effect=lambda:clock[0]),\
                    patch.object(checks.time,'sleep',side_effect=lambda seconds:clock.__setitem__(0,clock[0]+seconds)):
                if gpu:
                    reader=object() if native_fds else None
                    checks.run_ordinary_capture_send(shell,inject,'/work',runtime,'session','a'*32,selected_geometry,value,peer,selected_profile,True,selected_mode,reader)
                    self.assertIs(sample.call_args.kwargs['fd_reader'],reader)
                    if native_fds:legacy.assert_not_called()
                else:
                    checks.run_ordinary_capture_send(shell,inject,'/work',runtime,'session','a'*32,selected_geometry,value,peer)
                    gpu_read.assert_not_called()
                self.assertEqual(audio.call_args.args[-1],selected_profile)
            return value
        result=run()['capture_send']
        self.assertTrue(result['accepted'] and result['encoder_released'] and result['physical_sources_released'])
        self.assertIn('cat /proc/asound/card1/pcm0c/sub0/hw_params',commands)
        self.assertNotIn('cat /proc/asound/card0/pcm1c/sub0/hw_params',commands)
        self.assertEqual(taps[-1],(544,1160))
        phase[0]=0
        result=run(native_fds=True)['capture_send']
        self.assertEqual(result['samples'][0]['native']['descriptor_method'],'native-proc-v1')
        phase[0]=0
        with self.assertRaisesRegex(AssertionError,'native send did not reach'):run(native_fds=True,mpp_fds=0)
        for mode in ('rotate90','rotate180','rotate270'):
            phase[0]=0
            landscape=mode in ('rotate90','rotate270')
            rotated=dict(panel=[1210,568] if landscape else [568,1210],toolbar=44 if landscape else 80,
                allow=[609,334,224,44] if landscape else [288,655,224,44],
                deny=[377,334,224,44] if landscape else [56,655,224,44])
            result=run(selected_geometry=rotated,selected_mode=mode)['capture_send']
            self.assertTrue(result['accepted'])
            self.assertEqual(result['browser_mode'],mode)
            self.assertEqual(result['panel'],rotated['panel'])
            self.assertEqual(taps[-1],(rotated['panel'][0]-24,rotated['panel'][1]-50))
        phase[0]=0;gpu_identity[:]=[('10','99'),('11','100')]
        with self.assertRaisesRegex(AssertionError,'pipeline was replaced'):run()
        phase[0]=0
        result=run(capture_trial_profile('meb'),False,self.geometry(False))['capture_send']
        self.assertTrue(result['accepted'] and not result['gpu_requested'])
        self.assertEqual(taps[-1],(936,216))


if __name__=='__main__':unittest.main()

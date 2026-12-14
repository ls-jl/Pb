# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual ordinary-title decoder and CLI scope; no simulated hardware acceptance."""
import ast
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from ordinary_capture_frame_checks import check_control_center,decode_title,request_renderer_identity
from capture_trial_profile import capture_trial_profile


def metadata():
    def document(child):
        return dict(origin='http://localhost:49153' if child else 'http://127.0.0.1:49153',
            secure=True,a=0,f=0,requests=[],tracks={},error='',autoStopped=0,
            view=[936,140] if child else [960,222],video=[0,0],
            controls=dict(audio=[8,10,160,40],video=[184,10,160,40],frame=[184,10,160,40]))
    return dict(v=1,s='a'*32,n=1,token='b'*32,alive=True,parent=document(False),
        child=document(True),frame=[12,64,936,140])


class FrameObservationTests(unittest.TestCase):
    def test_actual_center_checker_closes_after_failure_and_rejects_resurrection(self):
        for failure in (None,'open-error','not-ended','still-owned','no-native-revoke','resurrected','prompt','new-document'):
            state=metadata();state['n']=5;state['parent']['a']=5120;state['child']['f']=6
            state['parent']['tracks']={'audio':'live'};state['child']['tracks']={'video':'live'}
            state['parent']['requests']=[{}];state['child']['requests']=[{}]
            calls=[];logs=[]
            def read():return copy.deepcopy(state)
            def center(opened):
                calls.append(opened)
                if opened:
                    if failure=='open-error':raise AssertionError('Open failed')
                    state['n']+=1
                    if failure!='not-ended':
                        state['parent']['tracks']={'audio':'ended'};state['child']['tracks']={'video':'ended'}
                    if failure=='new-document':state['token']='d'*32
                    logs.append('Pen capture host authority lost')
                    if failure!='no-native-revoke':logs.append('Pen capture revoked removed=2 stops=2')
                else:
                    if failure=='resurrected':state['child']['tracks']={'video':'live'}
                    if failure=='prompt':logs.append('Pen capture consent opened')
                return {'state':0 if opened else 1}
            def wait(predicate,label):
                value=predicate()
                assert value,label
                return value
            with self.subTest(failure=failure):
                if failure:
                    with self.assertRaises(AssertionError):check_control_center(read,lambda:'\n'.join(logs),wait,center,lambda:failure!='still-owned')
                else:
                    result=check_control_center(read,lambda:'\n'.join(logs),wait,center,lambda:True)
                    self.assertTrue(result['no_automatic_resume']);self.assertTrue(result['physical_sources_released'])
                    self.assertEqual(result['child_video_frames'],6)
                self.assertEqual(calls,[True,False])

    def test_actual_live_camera_checker_requires_the_fixed_source_dimensions(self):
        source=Path(__file__).with_name('ordinary_capture_frame_checks.py')
        tree=ast.parse(source.read_text())
        function=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='live_camera')
        for name in ('meb','y07'):
            profile=capture_trial_profile(name)
            page={'child':dict(f=5,tracks={'video':'live'},video=list(profile.size))}
            scope=dict(profile=profile,read=lambda:page,result={},shell=None,runtime='/owned',browser={},
                wait=lambda predicate,label:predicate(),ordinary_camera_owner=lambda *args:'verified-owner')
            exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec'),scope)
            self.assertEqual(scope['live_camera'](),5)
            self.assertEqual(scope['result']['camera_owner'],'verified-owner')
            for wrong in ([640,480],[0,0],list(reversed(profile.size))):
                page['child']['video']=wrong
                with self.subTest(name=name,wrong=wrong),self.assertRaises(AssertionError):scope['live_camera']()

    def decode(self,value,last=0):return decode_title('PENFRAME1:'+json.dumps(value),'a'*32,last)

    def test_real_reader_accepts_repeated_snapshot_but_not_sequence_regression(self):
        self.assertIsNone(decode_title('not loaded','a'*32,0))
        state=metadata();self.assertEqual(self.decode(state,1),state)
        with self.assertRaises(AssertionError):self.decode(state,2)
        state.update(alive=False,token='',child=None,frame=None)
        self.assertEqual(self.decode(state),state)

    def test_foreign_unbounded_invalid_or_stale_metadata_is_rejected(self):
        for key,value in (('v',True),('s','foreign'),('n',0),('n',257),('n',True),('alive',1),
                ('token','foreign'),('frame',[12,64,1000,140]),('frame',[True,0,1,1]),
                ('frame',[0,0,float('nan'),1]),('frame',[0,0,1,float('inf')])):
            state=metadata();state[key]=value
            with self.subTest(key=key,value=value),self.assertRaises(AssertionError):self.decode(state)
        for key,value in (('origin','https://foreign.invalid'),('secure',1),('error','GuardTimeout'),('autoStopped',True),
                ('a',-1),('f',True),('video',[960,True]),('video',[960,10000]),('view',[0,140]),
                ('tracks',{'video':'muted'}),('requests',[{}]*7)):
            for child in ('parent','child'):
                state=metadata();state[child][key]=value
                with self.subTest(key=key,child=child),self.assertRaises(AssertionError):self.decode(state)
        for row in (dict(kind='screen',trusted=True,activated=True,outcome='live',error=''),
                dict(kind='video',trusted=False,activated=True,outcome='live',error=''),
                dict(kind='audio',trusted=True,activated=False,outcome='live',error=''),
                dict(kind='video',trusted=True,activated=True,outcome='error',error='DeviceError')):
            state=metadata();state['child']['requests']=[row]
            with self.assertRaises(AssertionError):self.decode(state)
        with self.assertRaises(AssertionError):decode_title('PENFRAME1:'+' '*4096,'a'*32,0)
        with self.assertRaises(json.JSONDecodeError):decode_title('PENFRAME1:{','a'*32,0)
        state=metadata();state['alive']=False
        with self.assertRaises(AssertionError):self.decode(state)
        state=metadata();state['child']['controls']['video']=[900,10,160,40]
        with self.assertRaises(AssertionError):self.decode(state)

    def test_cross_origin_cli_cannot_enter_other_workloads_or_devices(self):
        for extra in ([],['--capture-actions','--gpu-actions'],['--capture-actions','--browser-mode','rotate90']):
            with self.subTest(extra=extra),tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary)
                done=subprocess.run([sys.executable,str(Path(__file__).with_name('ordinary_package_trial.py')),
                    '--serial','never-use-a-device','--archive',str(root/'absent.amr'),'--output',str(root/'new'),
                    '--capture-frame-actions',*extra],text=True,capture_output=True,timeout=10)
                self.assertNotEqual(done.returncode,0)
                self.assertIn('Ordinary cross-origin capture requires',done.stderr)
                self.assertEqual(list(root.iterdir()),[])

    def test_measured_rotations_reach_archive_validation_before_any_device_access(self):
        from unittest.mock import patch
        import ordinary_package_trial
        for mode in ('native','rotate90','rotate180','rotate270'):
            argv=['trial','--serial','MEB0400008900794','--archive','absent.amr','--output','unused',
                '--capture-actions','--capture-frame-actions','--fixture-directory','unused','--browser-mode',mode]
            with self.subTest(mode=mode),patch.object(sys,'argv',argv),\
                    patch('ordinary_package_trial.verify_ordinary_launch_archive',side_effect=FileNotFoundError('owned archive absent')) as archive,\
                    patch('ordinary_package_trial.subprocess.check_output') as device:
                with self.assertRaisesRegex(FileNotFoundError,'owned archive absent'):ordinary_package_trial.main()
                archive.assert_called_once();device.assert_not_called()

    def test_native_preflight_is_bound_to_a_live_owned_renderer(self):
        def stat(pid,birth='99',group='40',state='S'):
            fields=[state]+['0']*20;fields[2]=group;fields[19]=birth
            return pid+' (worker) '+' '.join(fields)
        log='[123:123:1020/041010.123456:INFO:third_party/blink/renderer/modules/mediastream/user_media_client.cc:434] Pen capture preflight result allowed=1\n'
        commands={'cat /proc/123/stat':stat('123'), 'cat /proc/10/stat':stat('10','90'),
            'readlink /proc/123/exe':'/owned/pen_browser',
            "tr '\\000' ' ' < /proc/123/cmdline":'/owned/pen_browser --type=renderer --renderer-client-id=7 '}
        browser=dict(pid='10',birth='90',group='40')
        result=request_renderer_identity(commands.__getitem__,'/owned',browser,log,True)
        self.assertEqual(result,dict(pid='123',birth='99',renderer_client_id='7',preflight_allowed=True))
        for text in ('',log+log,log.replace('allowed=1','allowed=0'),log.replace('user_media_client.cc','foreign.cc')):
            with self.subTest(text=text),self.assertRaises(AssertionError):
                request_renderer_identity(commands.__getitem__,'/owned',browser,text,True)
        for key,value in (('readlink /proc/123/exe','/foreign/pen_browser'),
                ("tr '\\000' ' ' < /proc/123/cmdline",'/owned/pen_browser --type=utility --renderer-client-id=7 '),
                ("tr '\\000' ' ' < /proc/123/cmdline",'/owned/pen_browser --type=renderer --renderer-client-id=0 '),
                ('cat /proc/123/stat',stat('123',group='41')),('cat /proc/123/stat',stat('123',state='Z')),
                ('cat /proc/10/stat',stat('10','91'))):
            changed=dict(commands,**{key:value})
            with self.subTest(key=key,value=value),self.assertRaises(AssertionError):
                request_renderer_identity(changed.__getitem__,'/owned',browser,log,True)
        reads=0
        def reused(command):
            nonlocal reads
            if command=='cat /proc/123/stat':
                reads+=1;return stat('123','99' if reads==1 else '100')
            return commands[command]
        with self.assertRaisesRegex(AssertionError,'Requester changed'):
            request_renderer_identity(reused,'/owned',browser,log,True)


if __name__=='__main__':unittest.main()

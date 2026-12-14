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
"""Real ordinary matrix receipt validation, never synthetic device acceptance."""
import copy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from ordinary_capture_matrix import validate_case,Y07_EXPECTED
from miniapp_rotation_trial import EXPECTED


class OrdinaryMatrixTests(unittest.TestCase):
    def test_y07_gpu_scope_is_separate_and_keeps_framework_snapshot_limit(self):
        for mode,(w,h,rotation) in Y07_EXPECTED.items():
            requests=[]
            for document,kind,allowed,index,token in [('parent','audio',True,1,'a'),
                    ('child','audio',False,1,'b'),('child','video',True,2,'b'),
                    ('child','video',False,1,'c'),('child','video',True,2,'c'),
                    ('parent','audio',True,2,'a'),('child','video',True,3,'c')]:
                requests.append(dict(document=document,kind=kind,allowed=allowed,index=index,token=token*32,
                    renderer=dict(pid='100' if document=='parent' else '101',birth='10',
                        renderer_client_id='1' if document=='parent' else '2',preflight_allowed=allowed)))
            capture=dict(completed=True,panel=[w,h],viewport=[w,h-(80 if w<h else 44)],
                raw_media_saved=False,media_transmitted=False,process_isolation_directly_observed=True,requests=requests,
                steps=[dict(kind=name) for name in ['child-does-not-inherit-parent','remove-live-child',
                    'recreated-child-needs-consent','native-stop-two-documents','pending-home']])
            scope=dict(scope='scoped',processes=[dict(role=role,mali_maps=['/mali/libmali.so'] if role in ('gpu','weston') else [])
                for role in ('browser','renderer','gpu','weston')])
            receipt=dict(archive_sha256='hash',outcome='verified-ordinary-y07-gpu-cross-origin-capture',restored=True,
                no_cdp_client=True,no_drm_capture_client=False,no_fixture_server=False,
                no_cdp_or_browser_capture_endpoint=True,primary_framework_snapshots=True,
                device=dict(serial='7G12000010905426',architecture='aarch64'),
                rounds=[dict(browser_mode=mode,session='session',home_cleanup_seconds=.5,
                    exit_status=dict(browserMode=mode,reason='host_stop',shutdown='orderly'),capture_frame=capture,
                    renderer=['gpu','1','1','enabled','1'],driver_scope=scope)])
            self.assertEqual(validate_case(receipt,mode,'hash',True,True)['output_rotation'],rotation)
            centered=copy.deepcopy(receipt);centered.update(control_center_requested=True,control_center_restored=True)
            panel=centered['rounds'][0]['capture_frame']
            for original,index in ((panel['requests'][5],3),(panel['requests'][6],4)):
                panel['requests'].append(dict(copy.deepcopy(original),index=index))
            center=dict(kind='control-center-two-documents',same_documents=True,no_automatic_resume=True,physical_sources_released=True)
            for name,state,at in (('opened',0,10),('closed',1,20)):
                center[name]=dict(physical_framework_swipe=True,primary_framework_snapshot=dict(primary_snapshot=True),
                    scene=dict(session='session',state=state,width=568,height=1210,observed_us=at,rectangles=[],opacity_count=0))
            panel['steps'].insert(-1,center)
            self.assertEqual(validate_case(centered,mode,'hash',True,True,False,True)['output_rotation'],rotation)
            for failure in ('unrestored','reused-scene','wrong-session','still-open','not-native','no-source-release','no-reconsent'):
                bad=copy.deepcopy(centered);center=bad['rounds'][0]['capture_frame']['steps'][-2]
                if failure=='unrestored':bad['control_center_restored']=False
                elif failure=='reused-scene':center['closed']['scene']['observed_us']=10
                elif failure=='wrong-session':center['opened']['scene']['session']='foreign'
                elif failure=='still-open':center['closed']['scene']['state']=0
                elif failure=='not-native':center['opened']['physical_framework_swipe']=False
                elif failure=='no-source-release':center['physical_sources_released']=False
                else:bad['rounds'][0]['capture_frame']['requests'].pop()
                with self.subTest(mode=mode,center_failure=failure),self.assertRaises(AssertionError):
                    validate_case(bad,mode,'hash',True,True,False,True)
            awake=dict(receipt,display_setup=dict(wake_requested=True,launcher=dict(power=0,actual_brightness=255),
                wake=dict(already_awake=False,key_events=2,released=True,awake=True)))
            raw="Width/Height : 960/720\nPixel Format : 'NV12'\nNumber of planes : 1\nBytes per Line : 960\nSize Image : 1036800"
            from capture_trial_profile import camera_format_fields
            awake['capture_source_format']=dict(camera_format_fields(raw),query_only=True,node='/dev/video30')
            awake['capture_camera_format']=dict(restored=True,format_before=raw,format_after=raw)
            capture['source_camera_size']=[960,720]
            self.assertEqual(validate_case(awake,mode,'hash',True,True,True)['output_rotation'],rotation)
            for change in ('missing','asleep','unrequested','unconfirmed','format','source-size','restore'):
                bad=copy.deepcopy(awake)
                if change=='missing':bad['display_setup'].pop('wake')
                elif change=='asleep':bad['display_setup']['launcher']['power']=4
                elif change=='unrequested':bad['display_setup']['wake_requested']=False
                elif change=='unconfirmed':bad['display_setup']['wake'].pop('released')
                elif change=='format':bad['capture_source_format']['stride']=1
                elif change=='source-size':bad['rounds'][0]['capture_frame']['source_camera_size']=[3264,2448]
                else:bad['capture_camera_format']['format_after']='changed'
                with self.subTest(mode=mode,wake_change=change),self.assertRaises((AssertionError,KeyError)):
                    validate_case(bad,mode,'hash',True,True,True)
            for failure in ('scope','cpu','mali-leak','no-mali','snapshot','wrong-device','wrong-viewport'):
                bad=copy.deepcopy(receipt);row=bad['rounds'][0]
                if failure=='scope':row['driver_scope']['scope']='global'
                if failure=='cpu':row['renderer'][0]='cpu-off'
                if failure=='mali-leak':row['driver_scope']['processes'][0]['mali_maps']=['/mali/libmali.so']
                if failure=='no-mali':row['driver_scope']['processes'][2]['mali_maps']=[]
                if failure=='snapshot':bad['no_drm_capture_client']=True
                if failure=='wrong-device':bad['device']['serial']='MEB0400008900794'
                if failure=='wrong-viewport':row['capture_frame']['viewport']=[960,222]
                with self.subTest(mode=mode,failure=failure),self.assertRaises((AssertionError,ValueError)):
                    validate_case(bad,mode,'hash',True,True)

    def test_cross_origin_matrix_requires_live_distinct_requesters_and_fresh_document_consent(self):
        for mode,(w,h,rotation) in EXPECTED.items():
            parent=dict(pid='100',birth='10',renderer_client_id='1')
            child=dict(pid='101',birth='11',renderer_client_id='2')
            requests=[]
            for document,kind,allowed,index,token in [('parent','audio',True,1,'a'),
                    ('child','audio',False,1,'b'),('child','video',True,2,'b'),
                    ('child','video',False,1,'c'),('child','video',True,2,'c'),
                    ('parent','audio',True,2,'a'),('child','video',True,3,'c')]:
                requests.append(dict(document=document,kind=kind,allowed=allowed,index=index,token=token*32,
                    renderer=dict(parent if document=='parent' else child,preflight_allowed=allowed)))
            capture=dict(completed=True,panel=[w,h],viewport=[w,h-(80 if w<h else 44)],
                raw_media_saved=False,media_transmitted=False,process_isolation_directly_observed=True,requests=requests,
                steps=[dict(kind=name) for name in ['child-does-not-inherit-parent','remove-live-child',
                    'recreated-child-needs-consent','native-stop-two-documents','pending-home']])
            receipt=dict(archive_sha256='hash',outcome='verified-ordinary-cpu-cross-origin-capture',restored=True,
                no_cdp_client=True,no_drm_capture_client=True,no_fixture_server=False,
                rounds=[dict(browser_mode=mode,session='session',home_cleanup_seconds=.5,
                    exit_status=dict(browserMode=mode,reason='host_stop',shutdown='orderly'),capture_frame=capture)])
            self.assertEqual(validate_case(receipt,mode,'hash',True)['output_rotation'],rotation)
            gpu=copy.deepcopy(receipt)
            gpu.update(outcome='verified-ordinary-orange-gpu-cross-origin-capture',
                device=dict(serial='MEB0400008900794',architecture='aarch64'),
                module_guard_verified=True,module_guard=dict(mode='explicit_retained_legacy'),
                taint_before='4096',taint='4096',headroom_observation=dict(samples=12,min_available_kib=100000))
            gpu['rounds'][0].update(renderer_status=['gpu','1','1','enabled','1'],
                driver_scope=dict(scope='scoped',processes=[dict(role=role,mali_maps=['/mali/libmali.so'] if role in ('gpu','weston') else [])
                    for role in ('browser','renderer','gpu','weston')]))
            self.assertEqual(validate_case(gpu,mode,'hash',True,orange_gpu=True)['output_rotation'],rotation)
            for fault in ('no-guard','module-mode','taint','low-headroom','unknown-headroom','cpu','mali-leak'):
                bad=copy.deepcopy(gpu)
                if fault=='no-guard':bad['module_guard_verified']=False
                elif fault=='module-mode':bad['module_guard']['mode']='no_modules'
                elif fault=='taint':bad['taint']='4608'
                elif fault=='low-headroom':bad['headroom_observation']['min_available_kib']=81919
                elif fault=='unknown-headroom':bad['headroom_observation']['min_available_kib']=float('inf')
                elif fault=='cpu':bad['rounds'][0]['renderer_status'][0]='cpu-off'
                else:bad['rounds'][0]['driver_scope']['processes'][0]['mali_maps']=['/mali/libmali.so']
                with self.subTest(mode=mode,orange_fault=fault),self.assertRaises((AssertionError,ValueError)):
                    validate_case(bad,mode,'hash',True,orange_gpu=True)
            for failure in ('unobserved','same-pid','same-client','pid-reused','old-token','preflight','non-bool','index'):
                bad=copy.deepcopy(receipt);frame=bad['rounds'][0]['capture_frame'];rows=frame['requests']
                if failure=='unobserved':frame['process_isolation_directly_observed']=False
                if failure=='same-pid':rows[1]['renderer']['pid']='100'
                if failure=='same-client':rows[1]['renderer']['renderer_client_id']='1'
                if failure=='pid-reused':rows[2]['renderer']['birth']='12'
                if failure=='old-token':rows[3]['token']='b'*32
                if failure=='preflight':rows[1]['renderer']['preflight_allowed']=True
                if failure=='non-bool':rows[0]['allowed']=1
                if failure=='index':rows[2]['index']=1
                with self.subTest(mode=mode,failure=failure),self.assertRaises(AssertionError):validate_case(bad,mode,'hash',True)

    def test_measured_modes_require_ordinary_scope_viewport_and_real_terminals(self):
        for mode,(w,h,rotation) in EXPECTED.items():
            receipt=dict(archive_sha256='hash',outcome='verified-ordinary-cpu-capture',restored=True,
                no_cdp_client=True,no_drm_capture_client=True,no_fixture_server=False,
                rounds=[dict(browser_mode=mode,session='session',home_cleanup_seconds=.5,
                    exit_status=dict(browserMode=mode,reason='host_stop',shutdown='orderly'),
                    capture=dict(completed=True,panel=[w,h],viewport=[w,h-(80 if w<h else 44)],
                        raw_media_saved=False,media_transmitted=False,
                        steps=[dict(kind=name) for name in ('denied-and-retry','allowed','native-stop','control-center','pending-home')]))])
            self.assertEqual(validate_case(receipt,mode,'hash')['output_rotation'],rotation)
            for key,value in (('restored',False),('no_cdp_client',False),('no_drm_capture_client',False),('outcome','failed')):
                with self.subTest(mode=mode,key=key),self.assertRaises(AssertionError):validate_case(dict(receipt,**{key:value}),mode,'hash')
            for key,value in (('viewport',[w,h]),('completed',False),('steps',[]),('media_transmitted',True)):
                bad=copy.deepcopy(receipt);bad['rounds'][0]['capture'][key]=value
                with self.subTest(mode=mode,key=key),self.assertRaises(AssertionError):validate_case(bad,mode,'hash')

    def test_other_serial_is_refused_before_archive_or_output_access(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            done=subprocess.run([sys.executable,str(Path(__file__).with_name('ordinary_capture_matrix.py')),
                '--serial','phone-or-unmeasured','--archive',str(root/'absent.amr'),
                '--output',str(root/'output'),'--fixtures',str(root/'absent')],text=True,capture_output=True,timeout=10)
            self.assertNotEqual(done.returncode,0);self.assertIn('Only the measured X7 ordinary matrix',done.stderr)
            self.assertEqual(list(root.iterdir()),[])

    def test_y07_cli_requires_both_measured_serial_and_explicit_cross_origin_scope(self):
        for serial,extra in (('phone',[]),('MEB0400008900794',['--cross-origin']),('7G12000010905426',[])):
            with self.subTest(serial=serial),tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary)
                done=subprocess.run([sys.executable,str(Path(__file__).with_name('ordinary_capture_matrix.py')),
                    '--serial',serial,'--archive',str(root/'absent.amr'),'--output',str(root/'out'),
                    '--fixtures',str(root),'--y07-gpu',*extra],text=True,capture_output=True,timeout=10)
                self.assertNotEqual(done.returncode,0)
                self.assertNotIn('FileNotFoundError',done.stderr)
                self.assertEqual(list(root.iterdir()),[])


if __name__=='__main__':unittest.main()

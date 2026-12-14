#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Sequential fresh-app four-direction capture with an ordinary sealed AMR."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
from ordinary_package_trial import verify_ordinary_launch_archive as verify_ordinary_archive
from miniapp_rotation_trial import EXPECTED,rotation_profile

Y07_EXPECTED=rotation_profile('y07',dict(width=568,height=1210,direction=180,
    tp_direction=180,tp_xoffset=0,tp_yoffset=0))[0]


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_case(receipt,mode,archive_hash,cross_origin=False,y07_gpu=False,wake_display=False,control_center=False,orange_gpu=False):
    assert not y07_gpu or cross_origin
    assert not orange_gpu or cross_origin and not y07_gpu
    assert not control_center or y07_gpu
    expected='verified-ordinary-orange-gpu-cross-origin-capture' if orange_gpu else 'verified-ordinary-y07-gpu-cross-origin-capture' if y07_gpu else 'verified-ordinary-cpu-cross-origin-capture' if cross_origin else 'verified-ordinary-cpu-capture'
    assert receipt['archive_sha256']==archive_hash and receipt['outcome']==expected
    assert receipt['restored'] is True and receipt['no_cdp_client'] is True
    assert receipt['no_drm_capture_client'] is (not y07_gpu)
    if y07_gpu:
        from collect_gpu_scope import validate
        assert receipt['primary_framework_snapshots'] is True and receipt['no_cdp_or_browser_capture_endpoint'] is True
        assert receipt['device']['serial']=='7G12000010905426' and receipt['device']['architecture']=='aarch64'
        row=receipt['rounds'][0]
        assert row['renderer']==['gpu','1','1','enabled','1'] and row['driver_scope']['scope']=='scoped'
        validate(row['driver_scope']['processes'],'scoped')
    if orange_gpu:
        from collect_gpu_scope import validate
        row=receipt['rounds'][0]
        assert receipt['device']['serial']=='MEB0400008900794' and receipt['device']['architecture']=='aarch64'
        assert row['renderer_status']==['gpu','1','1','enabled','1'] and row['driver_scope']['scope']=='scoped'
        validate(row['driver_scope']['processes'],'scoped')
        assert receipt['module_guard_verified'] is True and receipt['module_guard']['mode']=='explicit_retained_legacy'
        assert receipt['taint_before']==receipt['taint']=='4096'
        pressure=receipt['headroom_observation']
        assert type(pressure['samples']) is int and pressure['samples']>0
        assert type(pressure['min_available_kib']) is int and pressure['min_available_kib']>=80*1024
    if wake_display:
        from ordinary_y07_ui_trial import validate_wake_result
        assert y07_gpu and receipt['display_setup']['wake_requested'] is True
        state=receipt['display_setup']['launcher']
        assert type(state['power']) is int and state['power']==0
        assert type(state['actual_brightness']) is int and state['actual_brightness']>0
        validate_wake_result(receipt['display_setup']['wake'])
    assert receipt['no_fixture_server'] is False and len(receipt['rounds'])==1
    case=receipt['rounds'][0];capture=case['capture_frame' if cross_origin else 'capture'];w,h,rotation=(Y07_EXPECTED if y07_gpu else EXPECTED)[mode]
    if wake_display:
        from capture_trial_profile import camera_format_fields
        native=receipt['capture_source_format'];fields=camera_format_fields(native['format'])
        assert native['query_only'] is True and native['node']=='/dev/video30'
        assert all(native[key]==value for key,value in fields.items())
        assert capture['source_camera_size']==fields['size']
        guard=receipt['capture_camera_format']
        assert guard['restored'] is True and guard['format_before']==guard['format_after']==native['format']
    assert case['browser_mode']==mode and capture['completed'] is True
    assert capture['panel']==[w,h] and capture['viewport']==[w,h-(80 if w<h else 44)]
    assert capture['raw_media_saved'] is False and capture['media_transmitted'] is False
    if cross_origin:
        steps=['child-does-not-inherit-parent','remove-live-child','recreated-child-needs-consent','native-stop-two-documents']
        if control_center:steps.append('control-center-two-documents')
        assert [step['kind'] for step in capture['steps']]==steps+['pending-home']
        if control_center:
            assert receipt['control_center_requested'] is True and receipt['control_center_restored'] is True
            center=capture['steps'][-2]
            assert all(center[key] is True for key in ('same_documents','no_automatic_resume','physical_sources_released'))
            for name,state in (('opened',0),('closed',1)):
                action=center[name]
                assert action['physical_framework_swipe'] is True and action['scene']['session']==case['session']
                assert action['scene']['state']==state and action['primary_framework_snapshot']['primary_snapshot'] is True
                assert (action['scene']['width'],action['scene']['height'])==(568,1210)
                assert type(action['scene']['observed_us']) is int and action['scene']['observed_us']>0
                if not state:assert action['scene']['rectangles']==[] and action['scene']['opacity_count']==0
            assert center['closed']['scene']['observed_us']>center['opened']['scene']['observed_us']
        assert capture['process_isolation_directly_observed'] is True
        requests=capture['requests']
        expected_requests=[
            ('parent','audio',True),('child','audio',False),('child','video',True),
            ('child','video',False),('child','video',True),('parent','audio',True),('child','video',True)]
        if control_center:expected_requests += [('parent','audio',True),('child','video',True)]
        assert [(r['document'],r['kind'],r['allowed']) for r in requests]==expected_requests
        assert [r['index'] for r in requests]==[1,1,2,1,2,2,3]+([3,4] if control_center else [])
        parent=requests[0]['renderer']
        assert (requests[5]['renderer']['pid'],requests[5]['renderer']['birth'])==(parent['pid'],parent['birth'])
        assert requests[1]['token']==requests[2]['token'] and requests[3]['token']==requests[4]['token']==requests[6]['token']
        assert requests[1]['token']!=requests[3]['token']
        documents={}
        for request in requests:
            renderer=request['renderer']
            assert type(request['allowed']) is bool and type(renderer['preflight_allowed']) is bool
            assert isinstance(request['token'],str) and re.fullmatch('[0-9a-f]{32}',request['token'])
            assert all(isinstance(renderer[k],str) and renderer[k].isdecimal() and int(renderer[k])>0
                for k in ('pid','birth','renderer_client_id'))
            assert renderer['preflight_allowed']==request['allowed']
            identity=tuple(renderer[k] for k in ('pid','birth','renderer_client_id'))
            if request['token'] in documents:assert documents[request['token']]==identity,'Document requester identity changed'
            else:documents[request['token']]=identity
            if request['document']=='child':
                assert renderer['pid']!=parent['pid'] and renderer['renderer_client_id']!=parent['renderer_client_id']
        assert len(documents)==3,'Parent and recreated child document identities are ambiguous'
    else:
        assert [step['kind'] for step in capture['steps']]==['denied-and-retry','allowed','native-stop','control-center','pending-home']
    assert case['exit_status']['browserMode']==mode and case['exit_status']['reason']=='host_stop' and case['exit_status']['shutdown']=='orderly'
    return dict(mode=mode,panel=[w,h],viewport=capture['viewport'],output_rotation=rotation,
        session=case['session'],home_cleanup_seconds=case['home_cleanup_seconds'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',required=True);parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--fixtures',type=Path,required=True)
    parser.add_argument('--cross-origin',action='store_true',help='Actual parent/child source ownership and requester-process binding in all four directions')
    gpu=parser.add_mutually_exclusive_group()
    gpu.add_argument('--y07-gpu',action='store_true',help='Separate measured Y07 scoped-GPU cross-origin matrix')
    gpu.add_argument('--orange-gpu',action='store_true',help='Separate measured Orange retained-GPU cross-origin matrix')
    parser.add_argument('--retained-gpu-ownership',type=Path,help='Same-boot measured Orange module receipt; never load/unload')
    parser.add_argument('--wake-display',action='store_true',help='Explicit verified one-shot wake setup in each Y07 case')
    parser.add_argument('--control-center',action='store_true',help='Explicit ordinary Y07 GPU cross-origin system-panel revocation and reconsent')
    args=parser.parse_args()
    assert not args.orange_gpu or (args.cross_origin and args.retained_gpu_ownership and args.serial=='MEB0400008900794'), \
        'Orange GPU capture requires the measured cross-origin path and explicit retained ownership'
    assert not args.retained_gpu_ownership or args.orange_gpu,'Retained modules belong only to the Orange GPU matrix'
    assert not args.control_center or (args.y07_gpu and args.cross_origin),'Control-center matrix requires the measured Y07 GPU cross-origin path'
    assert not args.wake_display or args.y07_gpu,'Explicit wake is limited to the measured Y07 matrix'
    assert args.serial==('7G12000010905426' if args.y07_gpu else 'MEB0400008900794'),'Only the measured X7 ordinary matrix or explicit Y07 GPU path is admitted'
    assert not args.y07_gpu or args.cross_origin,'Y07 GPU admission is limited to the cross-origin capture matrix'
    archive,metadata=verify_ordinary_archive(args.archive,args.y07_gpu or args.orange_gpu)
    assert metadata.get('capture_policy')=='system-ask'
    names=['ordinary_capture_matrix.py','ordinary_package_trial.py','ordinary_capture_checks.py','rotation_chrome_fixture.cc']
    if args.cross_origin:names+=['ordinary_capture_frame_checks.py','native_capture_frame_checks.py','native_process_sample.py']
    if args.y07_gpu:names+=['ordinary_y07_ui_trial.py','native_primary_snapshot.py','capture_trial_profile.py',
        'native_capture_audio_checks.py','native_capture_camera_checks.py','collect_gpu_scope.py','remote_shell.py']
    if args.orange_gpu:names+=['retained_gpu_trial.py','ordinary_lifecycle_trial.py','native_rotated_chrome_checks.py',
        'native_capture_audio_checks.py','native_capture_camera_checks.py','collect_gpu_scope.py','remote_shell.py']
    sources={Path(__file__).with_name(name):digest(Path(__file__).with_name(name)) for name in names}
    if args.wake_display:
        source=Path(__file__).resolve().parents[2]/'tools/diagnostics/evdev_wake_key.c'
        sources[source]=digest(source)
    fixture=args.fixtures/('capture-frame.html' if args.cross_origin else 'capture-ordinary.html')
    sources[fixture]=digest(fixture)
    args.output.mkdir(parents=True,exist_ok=False,mode=0o700)
    report=dict(kind='ordinary-four-direction-cross-origin-capture' if args.cross_origin else 'ordinary-four-direction-capture',archive_sha256=archive['archive_sha256'],modes=[],outcome='running',
        sources={str(path):value for path,value in sources.items()},no_cdp_client=True,no_drm_capture_client=not args.y07_gpu,
        device_profile='orange-gpu' if args.orange_gpu else 'y07-gpu' if args.y07_gpu else 'x7-cpu',control_center_requested=args.control_center)
    try:
        for mode in EXPECTED:
            with (args.output/(mode+'.log')).open('w') as log:
                subprocess.run([sys.executable,str(Path(__file__).with_name('ordinary_y07_ui_trial.py' if args.y07_gpu else 'ordinary_package_trial.py')),
                    '--serial',args.serial,'--archive',str(args.archive),'--output',str(args.output/mode),
                    *(['--gpu-actions'] if args.y07_gpu else ['--capture-actions']),
                    *(['--gpu-actions','--retained-gpu-ownership',str(args.retained_gpu_ownership)] if args.orange_gpu else []),
                    *(['--wake-display'] if args.wake_display else []),
                    *(['--capture-control-center-actions'] if args.control_center else []),
                    '--fixture-directory',str(args.fixtures),'--browser-mode',mode,
                    *(['--capture-frame-actions'] if args.cross_origin else [])],
                    stdout=log,stderr=subprocess.STDOUT,check=True)
            path=args.output/mode/'receipt.json';receipt=json.loads(path.read_text())
            collector=receipt['collector_inputs']
            assert all(digest(Path(__file__).with_name(name))==value for name,value in collector.items()),'Case collector input changed'
            if 'collector_inputs' in report:assert report['collector_inputs']==collector,'Matrix cases used different collectors'
            else:report['collector_inputs']=collector
            record=validate_case(receipt,mode,archive['archive_sha256'],args.cross_origin,args.y07_gpu,args.wake_display,args.control_center,args.orange_gpu);record['receipt_sha256']=digest(path)
            if args.wake_display:assert receipt['wake_source_sha256']==sources[source]
            report['modes'].append(record)
            print(json.dumps(record),flush=True)
        assert len({row['session'] for row in report['modes']})==4,'Ordinary cases reused a browser session'
        report['outcome']='verified-ordinary-four-direction-cross-origin-capture' if args.cross_origin else 'verified-ordinary-four-direction-capture'
    except BaseException as error:
        report.update(outcome='failed',error=str(error));raise
    finally:
        report['inputs_unchanged']=all(digest(path)==value for path,value in sources.items())
        path=args.output/'receipt.json';path.write_text(json.dumps(report,indent=2)+'\n');path.chmod(0o600)
        assert report['inputs_unchanged'],'Matrix inputs changed during hardware testing'


if __name__=='__main__':main()

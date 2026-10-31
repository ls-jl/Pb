#!/usr/bin/env python3
"""Four directions through the real overflow menu and native 72 restart path."""
import argparse
import csv
import hashlib
import json
import io
import os
import posixpath
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
import zipfile
from urllib.parse import urlparse
from native_session_readiness import StartupObservation
from native_app_registry import fresh_test_home
from remote_shell import checked_shell

PROJECT=Path(__file__).resolve().parents[2]
APP='8001779591038450'
PKG='/userdisk/secondary/miniapp/data/mini_app/pkg/'+APP
WORK=PKG+'/data/browser/chromium'
RUNTIME=PKG+'/a/assets/browser-runtime'
EXPECTED={'native':(960,266,270),'rotate90':(266,960,0),
          'rotate180':(960,266,90),'rotate270':(266,960,180)}
COLORS={'tl':(240,32,48),'tr':(24,192,80),'bl':(32,80,240),'br':(240,192,32)}

def frame_observer_inputs():
    names=('miniapp_rotation_trial.py','native_gpu_frame_trial.py','native_gpu_frame_integrity.py',
        'native_stock_gpu_guard.py','native_settings_controls.py','native_profile_geometry.py',
        'native_renderer_evidence.py','cdp_client.py','collect_gpu_scope.py','native_map_snapshot.py',
        'device_privacy_fixture.py','privacy_http.c','remote_shell.py','native_browser_pm_transport.py')
    return {name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in names}

def system_av_observer_inputs():
    names=('miniapp_rotation_trial.py','native_stock_capture.py','native_stock_capture_checks.py',
        'native_capture_av_checks.py','native_capture_audio_checks.py','native_capture_camera_checks.py',
        'capture_trial_profile.py','native_stock_gpu_guard.py','native_process_sample.py',
        'native_browser_pm_transport.py',
        'native_capture_frame_checks.py','collect_gpu_scope.py','native_map_snapshot.py','native_renderer_evidence.py',
        'cdp_client.py','remote_shell.py','device_privacy_fixture.py','privacy_http.c')
    return {name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in names}

def loopback_media_files(url,media=False,hevc=False,remote=False):
    if not (media or hevc):return None
    parsed=urlparse(url)
    if parsed.hostname not in ('127.0.0.1','localhost','::1'):return None
    assert parsed.scheme=='http' and parsed.netloc=='127.0.0.1:49153', 'Media loopback requires the owned IPv4 fixture endpoint'
    assert not remote,'Independent-peer media must keep its explicit host transport'
    if hevc:
        return ('rotation-seat.html','rotation-webgl.js','mse-seat.html','mse-720.mp4','mse-360.mp4')
    return ('rotation-seat.html','rotation-webgl.js','media-seat.html','test-720p30.mp4')

def validate_hevc_media_package(receipt,accelerated):
    from urllib.parse import parse_qs
    assert receipt.get('mpp_backend')=='direct' and receipt.get('mpp_hevc') is True
    if not accelerated:
        assert receipt.get('mpp_cpu_output') is True and receipt.get('mpp_cpu_cacheable') is True
    assert receipt.get('distribution_variant')==('gpu-private' if accelerated else 'cpu-clean')
    assert not receipt.get('import_wpe_data',False)
    assert parse_qs(urlparse(receipt['test_url']).query)==({'gpu':['1']} if accelerated else {})

def validate_h264_media_package(receipt,accelerated):
    assert receipt.get('mpp_backend')=='direct'
    if not accelerated:
        assert receipt.get('mpp_cpu_output') is True and receipt.get('mpp_cpu_cacheable') is True
    assert receipt.get('distribution_variant')==('gpu-private' if accelerated else 'cpu-clean')
    assert not receipt.get('import_wpe_data',False)

def native_stock_scope(args):
    if getattr(args,'system_av_actions',False):
        from native_stock_capture import capture_scope
        return capture_scope(args)
    if getattr(args,'gpu_frame_integrity_actions',False):
        from native_gpu_frame_trial import scope
        return scope(args)
    if getattr(args,'performance_actions',False):
        from native_stock_performance import performance_scope
        return performance_scope(args)
    measured={'x7-landscape':'MEB0400008900794','y02':'MEA2300009007113'}
    assert args.native_stock_gpu and args.gpu_actions and measured.get(args.device_profile)==args.serial, \
        'Native stock GPU trial requires its measured serial/profile'
    assert args.fixture_directory and not args.stock_gpu_owner and not args.retained_gpu_ownership
    assert not args.remote_media_host, 'Native stock media uses the owned local fixture only'
    assert not (args.media_actions and args.hevc_mse_actions), 'Select one isolated media workload'
    loss=getattr(args,'gpu_process_loss_actions',False)
    kernel=getattr(args,'gpu_kernel_reset_actions',False)
    pm=getattr(args,'browser_pm_mode',None)
    assert sum(bool(value) for value in (loss,kernel,pm))<=1, 'Keep process loss, kernel reset and PM separate'
    scope='browser-pm' if pm else 'kernel-reset' if kernel else 'process-loss' if loss else 'h264' if args.media_actions else 'hevc-mse' if args.hevc_mse_actions else 'rotation'
    allowed={'gpu_actions','native_stock_gpu'}
    if pm:
        assert pm in ('devices','deep') and not (args.native_stock_power_rounds or args.native_stock_home_rounds), 'Browser PM must keep its original live session'
    elif kernel:
        assert not (args.native_stock_power_rounds or args.native_stock_home_rounds), 'Kernel reset cannot overlap lifecycle rounds'
        allowed.add('gpu_kernel_reset_actions')
    elif loss:
        assert not (args.native_stock_power_rounds or args.native_stock_home_rounds), 'Process loss cannot overlap lifecycle rounds'
        allowed.add('gpu_process_loss_actions')
    elif scope=='rotation':allowed.add('native_stock_passive_power')
    else:
        assert not (args.native_stock_power_rounds or args.native_stock_home_rounds or args.native_stock_passive_power), \
            'Native stock media cannot overlap lifecycle transitions'
        allowed.add('media_actions' if scope=='h264' else 'hevc_mse_actions')
        if scope=='h264':allowed.add('media_native_only')
    assert not any(value for name,value in vars(args).items() if type(value) is bool and name not in allowed), \
        'Native stock GPU trial must remain isolated'
    return scope

def validate_native_stock_loss_package(receipt):
    assert receipt.get('appid')==APP and receipt.get('gpu_mode')=='auto'
    assert receipt.get('distribution_variant')=='gpu-private' and not receipt.get('import_wpe_data',False)
    assert all(receipt.get(key) is True for key in ('touch_trial','diagnostics','diagnostic_capture'))
    assert receipt.get('test_url')=='http://127.0.0.1:49153/rotation-seat.html?gpu=1'
    assert type(receipt.get('diagnostic_timeout_seconds')) is int and receipt['diagnostic_timeout_seconds']==600
    assert receipt.get('gpu_startup_override','')=='', 'Process loss must use the normal startup policy'

def run_native_stock_gpu_loss(endpoint,shell,inject,current,evidence,capture,scope,guard,
        serial,observer_tool,remote,output,adb):
    from cdp_client import Client,get_json
    from native_gpu_loss_checks import run_gpu_loss_checks
    from native_profile_geometry import ProfileGeometry
    expected={'MEB0400008900794':(960,266,270),'MEA2300009007113':(936,280,270)}
    assert serial in expected and current['mode']=='native'
    assert (current['width'],current['height'],current['rotation'])==expected[serial]
    session=current['session']
    guard.verify_active(session,'native')
    owner=guard.journal()
    targets=[row for row in get_json(endpoint+'/json/list') if row['type']=='page']
    assert len(targets)==1 and targets[0]['url']=='http://127.0.0.1:49153/rotation-seat.html?gpu=1'
    url='http://127.0.0.1:49153/gpu-recovery.html'
    client=Client(targets[0]['webSocketDebuggerUrl'])
    try:
        response=client.call('Page.navigate',{'url':url})
        assert not response.get('errorText'), 'Recovery fixture navigation failed'
    finally:client.close()
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        pages=[row for row in get_json(endpoint+'/json/list') if row['type']=='page']
        assert len(pages)==1 and pages[0]['id']==targets[0]['id'], 'Recovery navigation replaced its target'
        if pages[0]['url']==url:break
        time.sleep(.1)
    else:raise AssertionError('Recovery fixture did not commit')
    run_gpu_loss_checks(endpoint,url,shell,inject,WORK,RUNTIME,current['owner'],session,evidence,capture,scope,
        serial,observer_tool,remote,output,adb,
        geometry=ProfileGeometry(current['width'],current['height'],current['rotation'],current['crop']))
    guard.verify_active(session,'native')
    assert guard.journal()==owner, 'GPU process loss replaced the native module owner'
    evidence['native_gpu_loss']['native_owner_preserved']=True
    evidence['native_gpu_loss']['native_owner_identity']={key:owner[key] for key in ('boot','session','generation','pid','birth')}

def run_native_stock_kernel_reset(endpoint,shell,inject,current,evidence,capture,scope,guard,
        serial,executable,output):
    from cdp_client import Client,get_json
    from native_gpu_kernel_reset_checks import run_kernel_reset_checks
    from native_gpu_reset_control import run_actor
    from native_profile_geometry import ProfileGeometry
    assert current['mode']=='native'
    expected={'MEB0400008900794':(960,266,270),'MEA2300009007113':(936,280,270)}
    assert (current['width'],current['height'],current['rotation'])==expected[serial]
    targets=[p for p in get_json(endpoint+'/json/list') if p['type']=='page']
    assert len(targets)==1 and targets[0]['url']=='http://127.0.0.1:49153/rotation-seat.html?gpu=1'
    url='http://127.0.0.1:49153/gpu-kernel-reset.html'
    client=Client(targets[0]['webSocketDebuggerUrl'])
    try:
        reply=client.call('Page.navigate',{'url':url})
        assert not reply.get('errorText')
    finally:client.close()
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        pages=[p for p in get_json(endpoint+'/json/list') if p['type']=='page']
        assert len(pages)==1 and pages[0]['id']==targets[0]['id']
        if pages[0]['url']==url:break
        time.sleep(.1)
    else:raise AssertionError('Kernel-reset fixture did not commit')
    run_kernel_reset_checks(endpoint,url,shell,inject,WORK,RUNTIME,current['owner'],current['session'],
        evidence,capture,scope,guard,ProfileGeometry(current['width'],current['height'],current['rotation'],current['crop']),
        serial,output,lambda phase,native:run_actor(shell,executable,RUNTIME,WORK,native,serial,phase,evidence))


def run_native_stock_browser_pm(endpoint,shell,inject,current,evidence,capture,scope,guard,serial,output,mode,adb):
    from native_browser_pm_checks import run_checks
    from native_browser_pm_control import run_actor
    from native_profile_geometry import ProfileGeometry
    from native_browser_pm_transport import ensure_forward,check_processes,socket_facts
    expected={'MEB0400008900794':(960,266,270),'MEA2300009007113':(936,280,270)}
    assert current['mode']=='native' and (current['width'],current['height'],current['rotation'])==expected[serial]
    def reconnect(before):
        guard.verify_active(current['session'],'native')
        assert guard.journal()==evidence['browser_pm_operation']['owner'], 'Post-PM module owner changed'
        retained=check_processes(shell,RUNTIME,before)
        facts=socket_facts(shell,retained['processes']['browser']['pid'])
        return dict(ensure_forward(adb,serial),retained_actors=retained,socket=facts)
    run_checks(endpoint,shell,inject,WORK,current['owner'],current['session'],evidence,capture,scope,guard,
        ProfileGeometry(current['width'],current['height'],current['rotation'],current['crop']),output,
        lambda native:run_actor(shell,RUNTIME,WORK,native,current['session'],mode,serial,output,evidence),mode,
        reconnect)

def verify_native_stock_loss_cleanup(shell,work,session,guard,evidence,key='native_gpu_loss'):
    from native_y07_ime_home_checks import orderly_home_receipt
    assert key in ('native_gpu_loss','native_gpu_kernel_reset','native_browser_pm')
    result=evidence[key]
    count=result['crash_requests'] if key=='native_gpu_loss' else result['requests']
    assert result['verified'] and count==(3 if key=='native_gpu_kernel_reset' else 1) and result['native_owner_preserved']
    if key=='native_gpu_kernel_reset':assert len(result['rounds'])==3 and all(r['verified'] for r in result['rounds'])
    log=shell('cat '+shlex.quote(work+'/chromium.log'))
    assert 'retrying CPU once' not in log, 'Process loss must not pass through CPU fallback'
    result['home_exit']=orderly_home_receipt(log,session)
    guard.capture_terminal()
    terminal=dict(guard.receipt['terminal'])
    assert terminal['session']==session and all(terminal[key]==value for key,value in result['native_owner_identity'].items()), 'Stale native owner release'
    result['native_owner_terminal']=terminal
    result['cleanup_verified']=True

def finalize_trial_receipt(guard,evidence,path):
    """Keep scenario evidence, but publish a pass only after all cleanup checks."""
    try:
        evidence['module_guard']=guard.verify_after()
        evidence['module_guard_verified']=True
        assert evidence['restored'],'Cleanup incomplete'
    except BaseException as error:
        evidence.setdefault('scenario_outcome',evidence['outcome'])
        evidence.update(outcome='failed',cleanup_error=str(error) or type(error).__name__)
        raise
    finally:
        path.write_text(json.dumps(evidence,indent=2)+'\n')

def fault_cleanup_pending(evidence):
    fault=evidence.get('diagnostic_gpu_fault',{})
    if fault.get('automatic_teardown_pending') or fault.get('shutdown_pending'):
        return True
    call=evidence.get('fault_actor_call',{})
    if not call.get('launched'):return False
    result=call.get('result')
    return not call.get('returned') or type(result) is not dict or \
        result.get('control_fds_closed') is not True or \
        result.get('attempted') is True and (call.get('exit_code')!=0 or result.get('success') is not True) or \
        result.get('attempted') is True and result.get('retirement_observed') is not True

def validate_native_stock_media_package(receipt,scope):
    assert scope in ('h264','hevc-mse')
    (validate_h264_media_package if scope=='h264' else validate_hevc_media_package)(receipt,True)
    assert receipt['test_url']=='http://127.0.0.1:49153/rotation-seat.html?gpu=1', \
        'Native stock media requires the exact owned loopback fixture'
    assert type(receipt.get('diagnostic_timeout_seconds')) is int and receipt['diagnostic_timeout_seconds']==600
    assert receipt.get('gpu_startup_override','')=='', 'Keep the actual native GPU startup policy'

def read_crash_counter(shell,path='/tmp/app_crash_count'):
    value=shlex.quote(path)
    parent=shlex.quote(posixpath.dirname(path))
    raw=shell(f'''test -d {parent} -a -x {parent} || exit 70
if [ -L {value} ]; then exit 71
elif [ -f {value} ]; then printf 'PEN_CRASH_COUNTER='; cat {value}
elif [ -e {value} ]; then exit 72
else printf 'PEN_CRASH_COUNTER_ABSENT\\n'; fi''').strip()
    if raw=='PEN_CRASH_COUNTER_ABSENT':return dict(present=False,count=None)
    match=re.fullmatch(r'PEN_CRASH_COUNTER=([0-9]{1,20})',raw)
    assert match,'Malformed framework crash counter'
    return dict(present=True,count=int(match[1]))

def rotation_profile(name,screen):
    """Independent, measured SKU oracles, not the production display resolver."""
    if name=='x7-landscape':
        assert tuple(screen[key] for key in ('width','height','direction'))==(960,266,270), 'Other SKU needs its own evidence'
        return EXPECTED,(266,960)
    if name=='y02':
        assert tuple(screen[key] for key in ('width','height','direction','tp_direction','tp_xoffset','tp_yoffset'))== \
            (936,280,270,270,0,0), 'Y02 trial requires its measured display/touch configuration'
        return {'native':(936,280,270),'rotate90':(280,936,0),
            'rotate180':(936,280,90),'rotate270':(280,936,180)},(280,936)
    assert name=='y07','Unknown device profile'
    assert tuple(screen[key] for key in ('width','height','direction','tp_direction','tp_xoffset','tp_yoffset'))== \
        (568,1210,180,180,0,0), 'Y07 trial requires its measured display/touch configuration'
    return {'native':(568,1210,180),'rotate90':(1210,568,270),
        'rotate180':(568,1210,0),'rotate270':(1210,568,90)},(568,1210)

def raw_point(x,y,width,height,rotation,crop):
    x/=width-1;y/=height-1
    x,y={0:(x,y),90:(1-y,x),180:(1-x,1-y),270:(y,1-x)}[rotation]
    return round(crop[0]+x*(crop[1]-crop[0])),round(crop[2]+y*(crop[3]-crop[2]))

def scanout_point(x,y,width,height,rotation):
    return {0:(x,y),90:(height-1-y,x),180:(width-1-x,height-1-y),270:(y,width-1-x)}[rotation]

def rotation_option_point(index,width,height,toolbar):
    assert index in range(4) and toolbar==(80 if width<height else 44)
    # Production list: four48px cards,8px gaps/insets, fixed32px header.
    center=toolbar+32+8+24+index*56
    overflow=max(0,4*56+8-(height-toolbar-32))
    needs_scroll=center+24>height-8
    assert not needs_scroll or overflow<=48,'Smaller SKU needs a measured scroll actor'
    return (width/2,center-(overflow if needs_scroll else 0)),needs_scroll

def capture_restored_page(page,width,height,toolbar):
    """Only our known restored page may enter geometry-measurement navigation."""
    if not page or page.get('url')!='http://127.0.0.1:49153/capture-frame.html':return False
    assert (page.get('width'),page.get('height'))==(width,height-toolbar),'Restored capture page has incorrect viewport'
    return True

def observation_label(mode,phase='initial'):
    assert mode in EXPECTED,'Unknown performance direction'
    lifecycle = bool(re.fullmatch(r'(?:power-wake-[1-3]|home-restart-(?:[1-9]|10))',phase))
    assert (phase in ('initial','warm-restart') or lifecycle) and (phase=='initial' or mode=='native'),'Unknown diagnostic phase'
    return mode if phase=='initial' else mode+'-'+phase

def performance_observation_directory(output,mode,phase='initial'):
    directory=output/('performance-'+observation_label(mode,phase))
    directory.mkdir()
    return directory

def performance_fixture_inputs(directory,webgl=False):
    names=['rotation-seat.html','rotation-webgl.js','compare-scroll.html']
    if webgl:names.append('native-webgl-performance.html')
    return {name:hashlib.sha256((directory/name).read_bytes()).hexdigest() for name in names}

def verify_capture_tool(archive,receipt,tool):
    assert tool.is_file() and not tool.is_symlink(),'Capture tool must be an explicit regular ELF'
    with zipfile.ZipFile(archive) as package:
        raw=package.read('assets/browser-runtime/runtime-manifest.json')
    assert hashlib.sha256(raw).hexdigest()==receipt['runtime_manifest_sha256'],'Unbound runtime manifest'
    expected=json.loads(raw)['platform']['build']['capture_sha256']
    assert re.fullmatch('[0-9a-f]{64}',expected),'Missing capture build fingerprint'
    actual=hashlib.sha256(tool.read_bytes()).hexdigest()
    assert actual==expected,'Capture tool does not match the packaged platform build'
    return dict(path=str(tool.resolve()),sha256=actual,runtime_manifest_sha256=receipt['runtime_manifest_sha256'])

def verify_paint_cache_trace_archive(archive,receipt,name='0430-opt-in-paint-cache-search-trace.patch'):
    assert name in ('0430-opt-in-paint-cache-search-trace.patch','0440-opt-in-paint-layer-stage-trace.patch',
                    '0450-opt-in-fragment-paint-stage-trace.patch')
    digest=hashlib.sha256((PROJECT/'chromium/patches'/name).read_bytes()).hexdigest()
    with zipfile.ZipFile(archive) as package:
        raw=package.read('assets/browser-runtime/runtime-manifest.json')
        assert hashlib.sha256(raw).hexdigest()==receipt['runtime_manifest_sha256']
        manifest=json.loads(raw)
    assert manifest['engine']=='pen_browser'
    assert [p for p in manifest['source']['patches'] if p['file']==name]==[dict(file=name,sha256=digest)], \
        'Cache search tracing requires the rebuilt, source-bound diagnostic engine'
    build=manifest['engine_build']
    assert build['kind']=='completed_engine_build_v1' and build['engine']=='pen_browser'
    assert build['inputs']['source_inputs']==hashlib.sha256(json.dumps(manifest['source'],indent=2).encode()).hexdigest()
    assert build['outputs']['pen_browser']==manifest['unstripped_content_sha256']
    return digest

def verify_tile_raster_archive(archive,receipt):
    sys.path.insert(0,str(PROJECT/'chromium'))
    from tile_raster_policy import verify_manifest,MARKER,VERSION
    with zipfile.ZipFile(archive) as package:
        raw=package.read('assets/browser-runtime/runtime-manifest.json')
        assert hashlib.sha256(raw).hexdigest()==receipt['runtime_manifest_sha256']
        manifest=json.loads(raw);version=verify_manifest(manifest)
        marker='assets/browser-runtime/'+MARKER
        assert (marker in package.namelist())==(version is not None),'Unbound tile-raster marker'
        assert receipt.get('tile_raster_trial')==version,'Tile raster package/manifest mismatch'
        if version:
            assert package.read(marker)==(VERSION+'\n').encode()
            source='chromium/runtime/pen-supervisor.cc'
            assert manifest['helper_inputs'][source]==hashlib.sha256((PROJECT/source).read_bytes()).hexdigest(), 'Stale tile-raster supervisor source'
    return version

def performance_pipeline(args,native,path):
    if not args.performance_chromium_trace:return None
    from cdp_client import Client, get_json
    from pipeline_trace import PipelineTrace
    return PipelineTrace(Client(get_json('http://127.0.0.1:19381/json/version')['webSocketDebuggerUrl']),
        native,path,gpu_raster=args.performance_gpu_raster_trace,
        input_scrolling=args.physical_scroll_trace,wayland=args.performance_wayland_trace,
        task_timing=args.performance_task_trace,main_frame=args.performance_main_frame_trace,paint=args.performance_paint_trace,
        paint_recording=args.performance_paint_recording_trace,paint_cache=args.performance_paint_cache_trace,
        shader_timing=args.performance_shader_trace,paint_layer_window=getattr(args,'performance_paint_layer_trace',False),
        **({'paint_fragments':True} if getattr(args,'performance_paint_fragment_trace',False) else {}))

def verify_stack_engine(archive,engine):
    from native_thread_stacks import digest,text_segment
    assert engine.is_file() and not engine.is_symlink(),'An explicit unstripped local engine is required'
    with zipfile.ZipFile(archive) as package:
        manifest=json.loads(package.read('assets/browser-runtime/runtime-manifest.json'))
    expected=manifest['unstripped_content_sha256']
    assert manifest['engine_build']['outputs']['pen_browser']==expected and digest(engine)==expected
    text_segment(engine)
    return expected

def verify_repaint_archive(archive,receipt):
    requested=receipt.get('repaint_window_trial_ms')
    if requested is None:return None
    assert type(requested) is int and requested in (7,11,13),'Unknown declared repaint trial'
    with zipfile.ZipFile(archive) as package:
        raw=package.read('assets/browser-runtime/runtime-manifest.json')
    assert hashlib.sha256(raw).hexdigest()==receipt['runtime_manifest_sha256']
    sys.path.insert(0,str(PROJECT/'chromium'))
    from repaint_policy import verify_repaint_manifest
    assert verify_repaint_manifest(json.loads(raw))==requested
    return requested

def observe_webgl_progress(read_page):
    before=read_page()['gpu']
    assert before and before['verified'] and 'Mali' in before['renderer'],before
    assert type(before['frames']) is int and before['frames']>=0
    time.sleep(1)
    after=read_page()['gpu']
    assert after and after['verified'] and after['renderer']==before['renderer'],after
    assert type(after['frames']) is int and after['frames']>=before['frames']
    return dict(before=before,after=after,advanced=after['frames']>before['frames']+10)

def observe_webgl_completion(client,previous=None):
    nonce=os.urandom(16).hex()
    expression='({gpu:window.rotationGPU,completion:window.rotationGPUChallenge('+json.dumps(nonce)+')})'
    reply=client.call('Runtime.evaluate',dict(expression=expression,returnByValue=True))
    assert isinstance(reply,dict) and 'exceptionDetails' not in reply, 'GPU completion challenge failed'
    remote=reply.get('result')
    assert isinstance(remote,dict), 'Missing GPU completion CDP result'
    result=remote.get('value')
    assert isinstance(result,dict), 'Missing GPU completion result'
    gpu=result.get('gpu')
    assert isinstance(gpu,dict) and gpu.get('verified') is True, 'Unverified GPU completion context'
    assert isinstance(gpu.get('renderer'),str) and 'Mali' in gpu['renderer'], 'Non-Mali GPU completion'
    assert gpu.get('error')=='' and gpu.get('contextLost') is False, 'GPU completion error/loss'
    assert all(type(gpu.get(key)) is int and gpu[key]==0
        for key in ('contextLosses','contextRestores','webglErrors')), 'Missing or nonzero GPU error/loss counters'
    assert type(gpu.get('frames')) is int and gpu['frames']>=0, 'Invalid GPU animation counter'
    completion=result.get('completion')
    assert isinstance(completion,dict) and completion.get('nonce')==nonce, 'Missing/stale GPU completion nonce'
    sequence=completion.get('sequence')
    assert type(sequence) is int and sequence>=1, 'Invalid GPU completion sequence'
    colors=[[255,0,0,255],[0,255,0,255]]
    if int(nonce[-1],16)%2:colors.reverse()
    pixels=completion.get('pixels');restored=completion.get('restored')
    assert isinstance(pixels,list) and len(pixels)==2 and all(isinstance(pixel,list) and
        len(pixel)==4 and all(type(value) is int for value in pixel) for pixel in pixels), 'Malformed GPU readback'
    assert pixels==colors, 'Wrong/stale GPU completion readback'
    assert isinstance(restored,list) and all(type(value) is int for value in restored) and restored==[0,0,255,255], 'GPU canvas not restored blue'
    if previous is not None:
        assert nonce!=previous['completion']['nonce'] and sequence>previous['completion']['sequence'], 'Replayed GPU completion'
        assert gpu['renderer']==previous['gpu']['renderer'], 'GPU completion renderer changed'
    return result

def wake_stock_trial_display(shell,tool,profile):
    assert profile in ('x7-landscape','y02'),'Wake only the measured parent-owned stock trial'
    power='/sys/class/backlight/backlight/bl_power'
    key='/dev/input/by-path/rk805-pwrkey'
    reply=json.loads(shell(shlex.quote(str(tool))+' '+shlex.quote(key)+' '+shlex.quote(power)))
    assert type(reply.get('already_awake')) is bool and type(reply.get('key_events')) is int
    if reply['already_awake']:
        assert reply==dict(already_awake=True,key_events=0)
    else:
        assert type(reply.get('released')) is bool and type(reply.get('awake')) is bool
        assert reply==dict(already_awake=False,key_events=2,released=True,awake=True)
    assert shell('cat '+power)=='0','Normal power-key wake did not become awake'
    return dict(reply=reply,input_path=key,backlight_path=power,forced_sysfs=False)

class CaptureLeaseBusy(AssertionError):
    pass

def capture_response(raw):
    lines=raw.splitlines()
    if lines==['DRM capture lease busy','CAPTURE_STATUS:75']:
        raise CaptureLeaseBusy('DRM capture lease busy')
    assert lines and lines[-1]=='CAPTURE_STATUS:0','DRM capture command failed: '+raw[:1024]
    assert len(lines)==2,'Invalid DRM capture response: '+raw[:1024]
    try:response=json.loads(lines[0])
    except json.JSONDecodeError as error:
        raise AssertionError('Invalid DRM capture JSON: '+lines[0][:1024]) from error
    assert isinstance(response,dict),'DRM capture response is not an object'
    return response

def acquire_capture(run):
    for attempt in range(11):
        try:
            response=capture_response(run())
            response['lease_busy_retries']=attempt
            return response
        except CaptureLeaseBusy:
            if attempt==10:raise
            time.sleep(.05)

def record_failure_capture(evidence, capture):
    # Never reenter the firmware renderer while diagnosing a failed session.
    # A native lease can fail after exit; leave that explicit, without fallback.
    try:
        evidence['failure_owned_capture'] = capture('failure-owned')
        evidence['failure_owned_capture_file'] = 'failure-owned.png'
    except Exception as error:
        evidence['failure_owned_capture_error'] = str(error)[:1024]

def main():
    from cdp_client import Client, get_json
    parser=argparse.ArgumentParser()
    parser.add_argument('--serial',required=True)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--capture-tool',type=Path,help='Explicit capture ELF, verified against the packaged platform build before ADB access')
    parser.add_argument('--device-profile',choices=('x7-landscape','y07','y02'),default='x7-landscape',
        help='Explicit measured SKU oracle; never infer dimensions or touch calibration from an ADB marketing model')
    parser.add_argument('--session-actions',action='store_true',help='Native settings, two logical tabs and restore-on-start off')
    parser.add_argument('--gpu-actions',action='store_true',help='Require real Mali composition, WebGL progress and scoped mappings in every orientation')
    parser.add_argument('--system-av-actions',action='store_true',help='Isolated native-direction normal stock-GPU system camera/mic consent, Stop, utility-loss and active Home; no recording/encoding/transmission')
    parser.add_argument('--gpu-frame-integrity-actions',action='store_true',help='Isolated normal-GPU coherent active-frame capture in every direction; not performance or optical scanout proof')
    parser.add_argument('--retained-gpu-ownership',type=Path,help='Explicit same-boot Orange module ownership; never load/unload modules')
    parser.add_argument('--stock-gpu-owner',type=Path,help='Read-only admission under a live parent stock-Mali trial; never load/unload modules')
    parser.add_argument('--native-stock-gpu',action='store_true',help='Measured native supervisor owns module startup/return; observer never mutates modules')
    parser.add_argument('--diagnostic-stock-gpu',action='store_true',help='Separate Orange/Y02 diagnostic cohort; isolated fatal-shutdown trial only')
    parser.add_argument('--gpu-fault-actions',action='store_true',help='One consumed diagnostic init-failure and actual consumer/owner shutdown, not recovery')
    parser.add_argument('--kernel-fault-tool',type=Path,help='Separately source-bound diagnostic fault control actor')
    parser.add_argument('--gpu-process-loss-actions',action='store_true',help='Isolated measured Orange/Y02 normal-runtime GPU child loss/recovery; never kernel-fatal injection')
    parser.add_argument('--gpu-kernel-reset-actions',action='store_true',help='Orange/Y02 active browser NORMAL kernel reset; no diagnostic fault injection')
    parser.add_argument('--kernel-reset-tool',type=Path,help='Source-bound prebuilt normal reset control actor')
    parser.add_argument('--browser-pm-mode',choices=('devices','deep'),help='One native supervisor-bound PM transaction with the original browser/context retained')
    parser.add_argument('--native-stock-power-rounds',type=int,choices=range(4),default=0,help='Native-only stock GPU physical sleep/natural-onShow wake cycles')
    parser.add_argument('--native-stock-home-rounds',type=int,choices=range(11),default=0,help='Native-only stock GPU orderly Home/explicit launcher cycles')
    parser.add_argument('--native-stock-passive-power',action='store_true',help='One isolated GPU sleep control without any corner/pair touch injection; not touch acceptance')
    parser.add_argument('--home-confirm-actions',action='store_true',help='Physically confirm a URL editor session; separate from the terminal protocol peer')
    parser.add_argument('--ime-actions',action='store_true',help='Natural system IME confirm/cancel in every output direction; first-SKU/global only')
    parser.add_argument('--y07-ime-actions',action='store_true',help='Real Y07 textarea Chinese/OOPIF editing in every output direction; owned terminals only')
    parser.add_argument('--y07-ime-language-reference',type=Path,help='Measured public Y07 English/Chinese keyboard controls')
    parser.add_argument('--media-actions',action='store_true',help='Direct-MPP local H.264 and RTC/Opus/DataChannel with retained scanout in every direction')
    parser.add_argument('--driver-search-actions',action='store_true',help='Explicit per-direction session/env/file-mapping loader boundary check; not performance acceptance')
    parser.add_argument('--hevc-mse-actions',action='store_true',help='Isolated Mali Main8 adaptive MSE and exact retained scanout barcode in all four directions')
    parser.add_argument('--capture-frame-actions',action='store_true',help='Measured X7 CPU source/consent/OOPIF lifecycle through real four-direction restarts')
    parser.add_argument('--media-native-only',action='store_true',help='Explicit native-direction media diagnostic; never four-direction acceptance')
    parser.add_argument('--media-home-actions',action='store_true',help='Native-only active RTC Home; no navigation/fixture shutdown/agent signal before verified exit')
    parser.add_argument('--webcodecs-controls',action='store_true',help='Isolated GPU H264 CBR/VBR rate/resize control; optional native-only subset, no capture or RTC')
    parser.add_argument('--display-power-actions',action='store_true',help='Isolated Y07 native GPU sleep/wake observation with verified short power keys')
    parser.add_argument('--display-off-start',action='store_true',help='Explicit power diagnostic: start Frame asleep, observe three seconds, wake without forcing a gate')
    parser.add_argument('--input-resync-actions',action='store_true',help='Isolated Y07 native GPU evdev overrun; bounded owned-Weston pause, no MiniApp pause')
    parser.add_argument('--host-scene-actions',action='store_true',help='Isolated measured Y02 native CPU control-center authority roundtrip; no volume/settings changes')
    parser.add_argument('--remote-media-host',type=Path,help='Explicit owned host Chrome sender for receive-only 720p RTC; no local peer/capture on pen')
    parser.add_argument('--remote-send-actions',action='store_true',help='Native-only X7 CPU H264 synthetic sender to an independent owned host receiver')
    parser.add_argument('--y07-volume-actions',action='store_true',help='Measured Y07 native-only control-center volume decrease/restore during local RTC')
    parser.add_argument('--chrome-actions',action='store_true',help='Physical portrait Tabs/menu/settings/locale checks with a fresh local Home fixture')
    parser.add_argument('--overflow-motion-actions',action='store_true',help='Bounded native reversal bursts interrupt real menu snaps in all four directions')
    parser.add_argument('--menu-performance-actions',action='store_true',help='Three warm real-menu drag rounds in native/rotate90; webpage animation is stopped')
    parser.add_argument('--menu-frame-trace',action='store_true',help='Explicit bounded native timing ring for menu diagnostics; not untraced performance acceptance')
    parser.add_argument('--dialog-actions',action='store_true',help='Native dialogs and natural prompt IME through all four output directions')
    parser.add_argument('--tab-departure-actions',action='store_true',help='Native tab before-unload accept/cancel in four directions and orderly Home with a pending action')
    parser.add_argument('--performance-actions',action='store_true',help='Native benchmark/metrics; touch only in the separate explicit physical-scroll diagnostic')
    parser.add_argument('--performance-layout',choices=('native','rotate90','both'),default='both')
    parser.add_argument('--performance-rounds',type=int,choices=(1,3,15),default=3)
    parser.add_argument('--performance-duration',type=int,choices=(10,20,60),default=20)
    parser.add_argument('--performance-heavy',action='store_true')
    parser.add_argument('--performance-webgl',action='store_true',help='Explicit local mixed WebGL/Canvas2D workload, GPU only; not a game compatibility claim')
    parser.add_argument('--performance-sampling',choices=('full','edges'),default='full')
    parser.add_argument('--performance-trace',action='store_true',help='Explicit bounded native timing trace; edges-only, 20-second workload')
    parser.add_argument('--performance-chromium-trace',action='store_true',help='Also collect a capped private Chromium pipeline trace; diagnostic overhead only')
    parser.add_argument('--performance-gpu-raster-trace',action='store_true',help='Add GPU command events to the bounded Chromium trace; never implicit')
    parser.add_argument('--performance-shader-trace',action='store_true',help='Explicit ten-second Y07 GPU/task diagnostic with upstream Skia shader scopes')
    parser.add_argument('--performance-shader-restart',action='store_true',help='Repeat the shader diagnostic after orderly Home and same-Profile native restart, without uninstall')
    parser.add_argument('--performance-wayland-trace',action='store_true',help='Add explicit bounded Wayland callback/queue observations to the Chromium trace')
    parser.add_argument('--performance-task-trace',action='store_true',help='Add bounded top-level task durations; no stack sampling or system scheduling trace')
    parser.add_argument('--performance-main-frame-trace',action='store_true',help='Add upstream benchmark main/impl frame events; explicit bounded diagnostics only')
    parser.add_argument('--performance-paint-trace',action='store_true',help='Add Blink Paint substeps; requires explicit main-frame trace on an owned fixture')
    parser.add_argument('--performance-paint-recording-trace',action='store_true',help='Explicit ten-second owned physical-scroll diagnostic with native Paint reporter events')
    parser.add_argument('--performance-paint-cache-trace',action='store_true',help='Source-bound cache search scopes in the measured Y07 GPU physical Paint diagnostic')
    parser.add_argument('--performance-paint-layer-trace',action='store_true',help='Source-bound continuous first2s PaintLayer detail inside the existing10s input workload')
    parser.add_argument('--performance-paint-fragment-trace',action='store_true',help='Source-bound default-off fragment/text/replaced scopes in the same bounded layer window')
    parser.add_argument('--performance-stack-engine',type=Path,help='Explicit matching unstripped engine enables intrusive eight-second owned Renderer frame-pointer samples, not performance acceptance')
    parser.add_argument('--performance-stack-libc',type=Path,help='Also retain current PC in this exact stock libc; mapped inode/hash must match, no wider stack or sampling rate')
    parser.add_argument('--startup-observations',action='store_true',help='Observe scoped receipt/permission/fixture phases on Y07; no native startup-time claim')
    parser.add_argument('--shader-cache-actions',action='store_true',help='Isolated Y07 GPU cache roots, native Profile/Guest switches and real disk-hit counters')
    parser.add_argument('--stats-iterator-kind',choices=('exhausted','partial'),help='Isolated native-only Y07 held-iterator control with one explicit post-close collection')
    physical=parser.add_mutually_exclusive_group()
    physical.add_argument('--physical-scroll-trace',action='store_true',help='Explicit ten-second trusted short swipes and input/pipeline/native trace, native layout only')
    physical.add_argument('--physical-scroll-untraced',action='store_true',help='Same ten-second native physical gesture train with full resource samples, no native/Chromium trace; still diagnostic CDP/metrics overhead')
    parser.add_argument('--native-process-sampler',action='store_true',help='Explicit source-built proc observer with a pre-window legacy calibration; untraced physical workload only')
    parser.add_argument('--fixture-directory',type=Path,help='Own the allowlisted rotation/media fixture server for this trial')
    args=parser.parse_args()
    av_inputs=None
    if args.system_av_actions:
        assert not any(name in sys.modules for name in ('native_stock_capture','native_stock_capture_checks')), \
            'System AV helpers must be imported after source pinning'
        av_inputs=system_av_observer_inputs()
    frame_inputs=None
    if args.gpu_frame_integrity_actions:
        assert not any(name in sys.modules for name in ('native_gpu_frame_trial','native_gpu_frame_integrity')), \
            'Frame observer must be imported after source pinning'
        frame_inputs=frame_observer_inputs()
    native_owned=args.native_stock_gpu or args.diagnostic_stock_gpu
    assert not args.system_av_actions or args.native_stock_gpu, 'System AV requires normal native GPU ownership'
    assert not args.gpu_frame_integrity_actions or args.native_stock_gpu, 'Frame integrity requires normal native stock GPU ownership'
    assert not (args.native_stock_gpu and args.diagnostic_stock_gpu),'Normal and diagnostic admission are separate'
    assert args.gpu_fault_actions==args.diagnostic_stock_gpu and bool(args.kernel_fault_tool)==args.gpu_fault_actions,'Diagnostic faults require their separate owner/tool path'
    assert not args.gpu_process_loss_actions or args.native_stock_gpu, 'Process loss requires native stock GPU admission'
    assert not args.gpu_kernel_reset_actions or args.native_stock_gpu, 'Kernel reset requires native stock GPU admission'
    assert bool(args.kernel_reset_tool)==args.gpu_kernel_reset_actions, 'Kernel reset requires its separately verified control tool'
    assert not args.browser_pm_mode or args.native_stock_gpu, 'Browser PM requires normal native stock ownership'
    native_lifecycle=bool(args.native_stock_power_rounds or args.native_stock_home_rounds)
    assert not native_lifecycle or args.native_stock_gpu, 'Native lifecycle requires explicit stock GPU ownership'
    assert not args.native_stock_passive_power or (args.native_stock_gpu and args.native_stock_power_rounds==1
        and args.native_stock_home_rounds==0), 'Passive power control requires one isolated native GPU sleep cycle'
    assert not args.media_home_actions or (args.media_actions and args.media_native_only and args.fixture_directory and
        not any((args.remote_media_host,args.remote_send_actions,args.y07_volume_actions,args.webcodecs_controls,
            args.chrome_actions,args.ime_actions,args.y07_ime_actions,args.session_actions,args.home_confirm_actions,
            args.performance_actions,args.driver_search_actions,args.shader_cache_actions,args.overflow_motion_actions,
            args.menu_performance_actions,args.dialog_actions,args.tab_departure_actions,args.startup_observations,
            args.capture_frame_actions,args.hevc_mse_actions,args.host_scene_actions,args.display_power_actions,
            args.input_resync_actions,args.stats_iterator_kind,args.retained_gpu_ownership))), \
        'Active media Home requires isolated native-only local-peer RTC'
    assert not args.display_off_start or args.display_power_actions,'Off-start requires the isolated power diagnostic'
    assert not args.host_scene_actions or (args.device_profile=='y02' and not args.gpu_actions and args.fixture_directory and
        not any((args.media_actions,args.performance_actions,args.stats_iterator_kind,args.session_actions,args.home_confirm_actions,
            args.ime_actions,args.y07_ime_actions,args.chrome_actions,args.shader_cache_actions,args.hevc_mse_actions,
            args.capture_frame_actions,args.driver_search_actions,args.menu_performance_actions,args.overflow_motion_actions,
            args.dialog_actions,args.tab_departure_actions,args.startup_observations,args.webcodecs_controls,
            args.display_power_actions,args.input_resync_actions))), 'Isolated measured Y02 host-scene diagnostic required'
    assert not args.input_resync_actions or (args.device_profile=='y07' and args.gpu_actions and args.fixture_directory and
        not any((args.media_actions,args.performance_actions,args.stats_iterator_kind,args.session_actions,args.home_confirm_actions,
            args.ime_actions,args.y07_ime_actions,args.chrome_actions,args.shader_cache_actions,args.hevc_mse_actions,
            args.capture_frame_actions,args.driver_search_actions,args.menu_performance_actions,args.overflow_motion_actions,
            args.dialog_actions,args.tab_departure_actions,args.startup_observations,args.webcodecs_controls,args.display_power_actions))), 'Isolated measured input-resync diagnostic required'
    assert not args.display_power_actions or (args.device_profile=='y07' and args.gpu_actions and args.fixture_directory and
        not any((args.media_actions,args.performance_actions,args.stats_iterator_kind,args.session_actions,args.home_confirm_actions,
            args.ime_actions,args.y07_ime_actions,args.chrome_actions,args.shader_cache_actions,args.hevc_mse_actions,
            args.capture_frame_actions,args.driver_search_actions,args.menu_performance_actions,args.overflow_motion_actions,
            args.dialog_actions,args.tab_departure_actions,args.startup_observations,args.webcodecs_controls))), 'Isolated native GPU display power diagnostic required'
    assert not args.webcodecs_controls or (args.device_profile=='y07' and args.gpu_actions and
        args.media_actions and args.fixture_directory and
        not any((args.remote_media_host,args.y07_volume_actions,args.performance_actions,args.stats_iterator_kind,
            args.session_actions,args.home_confirm_actions,args.ime_actions,args.y07_ime_actions,args.chrome_actions,
            args.shader_cache_actions,args.hevc_mse_actions,args.capture_frame_actions,args.driver_search_actions,
            args.retained_gpu_ownership,args.menu_performance_actions,args.overflow_motion_actions,args.dialog_actions,
            args.tab_departure_actions,args.startup_observations,args.physical_scroll_trace,args.physical_scroll_untraced))), 'Isolated Y07 GPU WebCodecs control required'
    physical_scroll=args.physical_scroll_trace or args.physical_scroll_untraced
    assert not args.stats_iterator_kind or (args.device_profile=='y07' and args.gpu_actions and args.fixture_directory and
        not any((args.performance_actions,args.media_actions,args.media_native_only,args.session_actions,args.home_confirm_actions,
            args.ime_actions,args.y07_ime_actions,args.chrome_actions,args.overflow_motion_actions,args.menu_performance_actions,
            args.dialog_actions,args.tab_departure_actions,args.capture_frame_actions,args.shader_cache_actions,args.startup_observations))), \
        'Stats iterator control requires isolated native-only Y07 GPU diagnostics'
    assert not args.native_process_sampler or args.physical_scroll_untraced, 'Native process sampler requires untraced physical scroll'
    assert not args.hevc_mse_actions or (args.fixture_directory and not any((
        args.media_actions,args.performance_actions,args.chrome_actions,args.ime_actions,args.y07_ime_actions,
        args.session_actions,args.home_confirm_actions,args.capture_frame_actions,args.menu_performance_actions,
        args.dialog_actions,args.tab_departure_actions,args.overflow_motion_actions,args.shader_cache_actions,
        args.startup_observations,args.media_native_only))), 'HEVC rotation requires an isolated renderer/fixture matrix'
    assert not args.performance_stack_libc or args.performance_stack_engine,'Libc sampling requires the isolated owned Renderer diagnostic'
    assert not args.performance_paint_fragment_trace or (args.performance_paint_layer_trace and not args.performance_stack_engine), \
        'Fragment tracing requires the isolated short layer trace, not intrusive stack sampling'
    assert not args.performance_paint_layer_trace or args.performance_paint_cache_trace,'Paint layer window requires the measured cache/physical diagnostic'
    assert not args.performance_shader_restart or args.performance_shader_trace, \
        'Shader restart requires the isolated shader timing diagnostic'
    assert not args.performance_shader_trace or (args.device_profile=='y07' and args.gpu_actions and
        args.performance_actions and args.performance_heavy and args.physical_scroll_trace and
        args.performance_layout=='native' and args.performance_rounds==1 and args.performance_duration==10 and
        args.performance_sampling=='edges' and args.performance_trace and args.performance_chromium_trace and
        args.performance_gpu_raster_trace and args.performance_task_trace and args.performance_wayland_trace and
        args.fixture_directory and not any((args.performance_main_frame_trace,args.performance_paint_trace,
            args.performance_paint_recording_trace,args.performance_paint_cache_trace,args.performance_stack_engine,
            args.shader_cache_actions,args.startup_observations,args.chrome_actions,args.media_actions,
            args.menu_performance_actions,args.ime_actions,args.y07_ime_actions,args.performance_webgl))), \
        'Shader tracing requires isolated bounded Y07 GPU/task/Wayland physical input'
    assert not args.retained_gpu_ownership or (args.gpu_actions and args.device_profile=='x7-landscape'), 'Retained legacy GPU is an explicit Orange-only diagnostic'
    if args.stock_gpu_owner:
        assert args.gpu_actions and args.device_profile in ('x7-landscape','y02') and args.fixture_directory and not args.retained_gpu_ownership
        assert not any(value for name,value in vars(args).items() if type(value) is bool and name!='gpu_actions'), \
            'Parent-owned GPU admission is isolated from other action/trace experiments'
    if args.diagnostic_stock_gpu:
        from diagnostic_gpu_admission import scope as diagnostic_scope
        stock_scope=diagnostic_scope(args)
    else:stock_scope=native_stock_scope(args) if args.native_stock_gpu else None
    if av_inputs is not None:
        assert system_av_observer_inputs()==av_inputs, 'System AV observer changed during import'
    if frame_inputs is not None:
        assert frame_observer_inputs()==frame_inputs, 'Frame observer changed during import'
    assert not args.remote_send_actions or (args.media_actions and args.media_native_only and args.remote_media_host and
        args.device_profile=='x7-landscape' and not args.gpu_actions and not args.y07_volume_actions), \
        'Independent sender requires native-only measured CPU/X7 media'
    assert not args.capture_frame_actions or (args.device_profile=='x7-landscape' and args.fixture_directory and
        not any((args.gpu_actions,args.media_actions,args.media_native_only,args.session_actions,args.home_confirm_actions,
            args.ime_actions,args.y07_ime_actions,args.chrome_actions,args.overflow_motion_actions,args.menu_performance_actions,
            args.dialog_actions,args.tab_departure_actions,args.performance_actions,args.startup_observations))), \
        'Capture rotation requires its isolated measured CPU/X7 matrix'
    y07_performance=args.device_profile=='y07' and args.performance_actions
    y07_loopback=y07_performance or bool(args.stats_iterator_kind) or args.display_power_actions or args.input_resync_actions or (args.device_profile=='y07' and (args.startup_observations or args.shader_cache_actions))
    assert not args.shader_cache_actions or (args.device_profile=='y07' and args.gpu_actions and args.fixture_directory and
        not any((args.performance_actions,args.media_actions,args.ime_actions,args.y07_ime_actions,args.chrome_actions,
            args.menu_performance_actions,args.session_actions,args.home_confirm_actions,args.dialog_actions,
            args.tab_departure_actions,args.overflow_motion_actions,args.startup_observations))), \
        'Shader cache checks require isolated Y07 GPU/native Profile diagnostics'
    assert not args.startup_observations or (args.device_profile=='y07' and args.gpu_actions and args.fixture_directory and not any((
        args.performance_actions,args.media_actions,args.ime_actions,args.y07_ime_actions,args.chrome_actions,
        args.menu_performance_actions,args.session_actions,args.home_confirm_actions,args.dialog_actions,
        args.tab_departure_actions,args.overflow_motion_actions))), 'Startup observations require isolated Y07 GPU fixture checks'
    assert not args.media_native_only or args.media_actions, 'Native-only media requires the explicit media workload'
    assert not args.remote_media_host or (args.media_actions and not args.y07_volume_actions), 'Remote sender requires isolated media actions'
    assert not args.y07_volume_actions or (args.device_profile=='y07' and args.media_native_only), 'Y07 volume requires measured Y07 native-only media'
    assert not args.menu_frame_trace or args.menu_performance_actions, 'Menu native trace requires the bounded menu-only workload'
    assert not args.menu_performance_actions or (args.fixture_directory and not any((args.session_actions,
        args.home_confirm_actions,args.ime_actions,args.media_actions,args.chrome_actions,args.overflow_motion_actions,
        args.dialog_actions,args.tab_departure_actions,args.performance_actions,args.y07_ime_actions))), 'Keep menu-only performance separate from other workloads'
    assert args.device_profile!='y07' or (args.fixture_directory and not any((args.session_actions,
        args.home_confirm_actions,args.ime_actions,
        args.overflow_motion_actions,args.dialog_actions,args.tab_departure_actions))), \
        'Do not apply first-SKU ancillary acceptance or physical keyboard coordinates to Y07'
    assert not args.overflow_motion_actions or (args.fixture_directory and not any((args.chrome_actions,
        args.dialog_actions,args.tab_departure_actions,args.ime_actions,args.media_actions,args.home_confirm_actions,
        args.session_actions,args.performance_actions)))
    assert not args.tab_departure_actions or (args.fixture_directory and not any((args.dialog_actions,args.chrome_actions,
        args.ime_actions,args.media_actions,args.home_confirm_actions,args.session_actions,args.performance_actions)))
    assert not args.dialog_actions or (args.fixture_directory and not any((args.chrome_actions,args.ime_actions,args.media_actions,
        args.home_confirm_actions,args.session_actions,args.performance_actions)))
    assert not args.physical_scroll_trace or (args.performance_actions and args.performance_heavy and
        args.performance_layout=='native' and args.performance_rounds==1 and args.performance_duration==10 and
        args.performance_sampling=='edges' and args.performance_trace and args.performance_chromium_trace and
        not args.performance_webgl),'Physical scroll requires its bounded ten-second native input trace'
    assert not args.physical_scroll_untraced or (args.performance_actions and args.performance_heavy and
        args.performance_layout=='native' and args.performance_rounds==1 and args.performance_duration==10 and
        args.performance_sampling=='full' and not args.performance_webgl and not any((args.performance_trace,
        args.performance_chromium_trace,args.performance_gpu_raster_trace,args.performance_shader_trace,
        args.performance_shader_restart,args.performance_wayland_trace,args.performance_task_trace,
        args.performance_main_frame_trace,args.performance_paint_trace,args.performance_paint_recording_trace,
        args.performance_paint_cache_trace,args.performance_paint_layer_trace,args.performance_paint_fragment_trace,
        args.performance_stack_engine,args.performance_stack_libc))), \
        'Untraced physical scroll requires the bounded native ten-second full-sampling workload without tracing'
    assert not (args.physical_scroll_trace and args.performance_gpu_raster_trace) or (
        args.device_profile=='y07' and args.gpu_actions and args.performance_task_trace and args.performance_wayland_trace and
        not any((args.performance_main_frame_trace,args.performance_paint_trace,args.performance_paint_recording_trace,
            args.performance_paint_cache_trace,args.performance_stack_engine))), \
        'Physical GPU task trace requires isolated Y07 GPU/Wayland/task diagnostics without Paint or stacks'
    assert args.performance_duration!=10 or physical_scroll
    assert not args.performance_trace or (args.performance_actions and args.performance_sampling=='edges' and
        args.performance_duration==(10 if args.physical_scroll_trace else 20)),('Native timing trace requires a 20-second edges-only performance trial'
            if not args.physical_scroll_trace else 'Physical scroll requires its bounded edges-only workload')
    assert not args.performance_chromium_trace or args.performance_trace,'Chromium tracing requires native timing trace'
    assert not args.performance_gpu_raster_trace or (args.performance_chromium_trace and args.gpu_actions),'GPU command tracing requires the explicit Chromium GPU trace'
    assert not args.performance_wayland_trace or args.performance_chromium_trace,'Wayland tracing requires the explicit Chromium pipeline trace'
    assert not args.performance_task_trace or args.performance_chromium_trace,'Task tracing requires the explicit Chromium pipeline trace'
    assert not args.performance_main_frame_trace or args.performance_chromium_trace,'Main-frame tracing requires the explicit Chromium pipeline trace'
    assert not args.performance_paint_trace or args.performance_main_frame_trace,'Paint tracing requires explicit main-frame correlation'
    assert not args.performance_paint_recording_trace or (args.performance_paint_trace and args.physical_scroll_trace), \
        'Paint recording requires the explicit ten-second physical-scroll Paint diagnostic'
    assert not args.performance_paint_cache_trace or (args.performance_paint_recording_trace and
        args.device_profile=='y07' and args.gpu_actions), 'Cache search trace requires its measured Y07 GPU physical Paint diagnostic'
    assert not args.performance_stack_engine or (args.physical_scroll_trace and args.performance_paint_recording_trace and
        args.device_profile=='y07' and args.gpu_actions and not args.performance_paint_cache_trace), \
        'Native stack sampling requires its isolated measured Y07 physical Paint diagnostic'
    assert args.performance_actions or args.performance_sampling=='full'
    assert not args.performance_actions or (args.fixture_directory and not any((args.chrome_actions,args.ime_actions,args.media_actions,args.home_confirm_actions,args.session_actions)))
    assert args.performance_actions or not args.performance_heavy
    assert not args.performance_webgl or (args.performance_actions and args.gpu_actions and not args.performance_heavy)
    soak=args.performance_rounds==15
    assert not soak or (args.performance_actions and args.performance_duration==60 and args.performance_layout!='both' and
        args.performance_sampling=='full' and not args.performance_trace and (args.performance_heavy or args.performance_webgl)), 'Fifteen-minute soak requires one layout, 60s heavy/WebGL windows and untraced full sampling'
    assert not args.chrome_actions or (args.fixture_directory and not any((args.ime_actions,args.media_actions,args.home_confirm_actions,args.session_actions)))
    assert not (args.home_confirm_actions and args.session_actions),'Keep natural IME confirmation and protocol-peer session setup separate'
    assert not args.ime_actions or (args.fixture_directory and not (args.home_confirm_actions or args.session_actions))
    assert not args.media_actions or (args.fixture_directory and not any((args.ime_actions,args.home_confirm_actions,args.session_actions)))
    assert not args.y07_ime_language_reference or args.y07_ime_actions
    assert not args.y07_ime_actions or (args.device_profile=='y07' and args.fixture_directory and
        args.y07_ime_language_reference and not any((args.ime_actions,args.media_actions,args.media_native_only,
        args.chrome_actions,args.menu_performance_actions,args.dialog_actions,args.tab_departure_actions,
        args.overflow_motion_actions,args.performance_actions,args.home_confirm_actions,args.session_actions))), \
        'Y07 rotated IME requires its own reference, measured SKU and isolated workload'
    if args.y07_ime_actions:
        from native_y07_chinese_keyboard import validate_reference
        validate_reference(args.y07_ime_language_reference)
    receipt=json.loads((args.archive.parent/'package-receipt.json').read_text())
    if args.system_av_actions:
        from native_stock_capture import validate_package
        validate_package(receipt,args)
    if args.gpu_frame_integrity_actions:
        from native_gpu_frame_trial import validate_package
        validate_package(receipt,args)
    if stock_scope in ('performance','soak','physical-scroll'):
        from native_stock_performance import validate_package
        validate_package(receipt,args)
    assert not receipt.get('browser_pm_diagnostic') or args.browser_pm_mode, 'Browser PM capability requires its isolated retained-session trial'
    browser_pm_archive=None
    if args.browser_pm_mode:
        from native_browser_pm_checks import verify_archive
        browser_pm_archive=verify_archive(args.archive,receipt)
    assert not receipt.get('diagnostic_gpu',False) or args.diagnostic_stock_gpu,'Diagnostic package cannot enter a normal trial'
    fault_tool=fault_archive=None
    if args.gpu_fault_actions:
        from diagnostic_gpu_admission import verify_archive
        from native_gpu_fault_control import validate_tool
        fault_archive=verify_archive(args.archive,receipt)
        fault_tool=validate_tool(args.kernel_fault_tool)
    if args.gpu_process_loss_actions:validate_native_stock_loss_package(receipt)
    kernel_reset_tool=None
    if args.gpu_kernel_reset_actions:
        from native_gpu_reset_control import validate_tool
        validate_native_stock_loss_package(receipt)
        kernel_reset_tool=validate_tool(args.kernel_reset_tool)
    if stock_scope in ('h264','hevc-mse'):validate_native_stock_media_package(receipt,stock_scope)
    fixture_url=urlparse(receipt.get('test_url',''))
    chrome_loopback=args.chrome_actions and (fixture_url.scheme,fixture_url.netloc)==('http','127.0.0.1:49153')
    media_loopback=loopback_media_files(receipt['test_url'],args.media_actions,args.hevc_mse_actions,bool(args.remote_media_host))
    assert receipt['appid']==APP and receipt['gpu_mode']==('auto' if args.gpu_actions else 'off')
    assert receipt['touch_trial'] and receipt['diagnostics'] and receipt['diagnostic_capture']
    assert urlparse(receipt['test_url']).path.endswith('/rotation-seat.html')
    if args.capture_frame_actions:
        assert receipt.get('capture_policy')=='system-ask' and receipt.get('distribution_variant')=='cpu-clean'
        assert receipt.get('diagnostic_timeout_seconds')==600 and not receipt.get('import_wpe_data',False)
        assert receipt['test_url']=='http://127.0.0.1:49153/rotation-seat.html'
    if args.overflow_motion_actions:
        from urllib.parse import parse_qs
        assert parse_qs(urlparse(receipt['test_url']).query)==({'gpu':['1']} if args.gpu_actions else {})
        assert not receipt.get('import_wpe_data',False)
    if args.tab_departure_actions:
        from urllib.parse import parse_qs
        expected={'departure':['1']}
        if args.gpu_actions:expected['gpu']=['1']
        assert parse_qs(urlparse(receipt['test_url']).query)==expected and not receipt.get('import_wpe_data',False)
    if args.dialog_actions:
        from urllib.parse import parse_qs
        expected={'dialog':['1']}
        if args.gpu_actions:expected['gpu']=['1']
        assert parse_qs(urlparse(receipt['test_url']).query)==expected and receipt['keyboard_backend']=='global' and not receipt.get('import_wpe_data',False)
    assert not args.chrome_actions or not receipt.get('import_wpe_data',False)
    assert not soak or receipt.get('diagnostic_timeout_seconds')==1800,'Soak requires an explicit 1800-second diagnostic session budget'
    if args.performance_actions:
        from urllib.parse import parse_qs
        query=parse_qs(urlparse(receipt['test_url']).query)
        expected={'performance':['1'],'duration':[str(args.performance_duration*1000)]}
        if args.performance_heavy:expected['heavy']=['1']
        if args.performance_webgl:expected['webgl']=['1']
        if args.gpu_actions:expected['gpu']=['1']
        if physical_scroll:expected['physical']=['1']
        assert query==expected and not receipt.get('import_wpe_data',False),'Performance package does not match the explicit workload'
        if y07_performance:
            parsed=urlparse(receipt['test_url'])
            assert (parsed.scheme,parsed.netloc)==('http','127.0.0.1:49153'), 'Y07 performance requires owned loopback fixtures'
    if args.media_actions:
        validate_h264_media_package(receipt,args.gpu_actions)
        if args.remote_send_actions:assert receipt.get('mpp_encoder') is True,'Independent sender requires the actual packaged encoder'
    if args.ime_actions:
        from urllib.parse import parse_qs
        assert receipt['keyboard_backend']=='global' and not receipt.get('import_wpe_data',False)
        expected={'ime':['1']}
        if args.gpu_actions:expected['gpu']=['1']
        assert parse_qs(urlparse(receipt['test_url']).query)==expected
    if args.y07_ime_actions:
        from urllib.parse import parse_qs
        parsed=urlparse(receipt['test_url'])
        assert (parsed.scheme,parsed.netloc,parsed.path)==('http','127.0.0.1:49153','/rotation-seat.html')
        query={'ime':['1'],'latin':['1'],'limit':['32']}
        if args.gpu_actions:query['gpu']=['1']
        assert parse_qs(parsed.query)==query
        assert receipt['keyboard_backend']=='auto' and receipt.get('diagnostic_timeout_seconds')==600
        assert not receipt.get('import_wpe_data',False)
        assert receipt.get('distribution_variant')==('gpu-private' if args.gpu_actions else 'cpu-clean')
        with zipfile.ZipFile(args.archive) as package:
            assert hashlib.sha256(package.read('assets/browser-runtime/runtime-manifest.json')).hexdigest()==receipt['runtime_manifest_sha256']
            assert hashlib.sha256(package.read('libs/libjsapi_browser_12345.so')).hexdigest()==receipt['jsapi_sha256']
            assert not any('wpe-runtime' in name or 'libv4l-rkmpp' in name or name.endswith('/run.sh') for name in package.namelist())
    assert receipt['archive_sha256']==hashlib.sha256(args.archive.read_bytes()).hexdigest()
    stats_archive=None
    if args.stats_iterator_kind:
        from native_rtc_stats_iterator_checks import verify_archive
        stats_archive=verify_archive(args.archive,receipt)
    capture_tool=args.capture_tool or Path('/srv/wpe-build/chromium-pen/platform-stage/pen-drm-capture')
    capture_tool_evidence=verify_capture_tool(args.archive,receipt,capture_tool) if args.capture_tool else None
    if args.hevc_mse_actions:
        validate_hevc_media_package(receipt,args.gpu_actions)
    cache_trace_patch=verify_paint_cache_trace_archive(args.archive,receipt) if args.performance_paint_cache_trace else None
    layer_trace_patch=verify_paint_cache_trace_archive(args.archive,receipt,'0440-opt-in-paint-layer-stage-trace.patch') if args.performance_paint_layer_trace else None
    fragment_trace_patch=verify_paint_cache_trace_archive(args.archive,receipt,'0450-opt-in-fragment-paint-stage-trace.patch') if args.performance_paint_fragment_trace else None
    stack_engine_sha=verify_stack_engine(args.archive,args.performance_stack_engine) if args.performance_stack_engine else None
    stack_libc_image=None
    if args.performance_stack_libc:
        from native_libc_symbols import verify_libc,exported_functions
        stack_libc_image=verify_libc(args.performance_stack_libc)
        exported_functions(args.performance_stack_libc)
    repaint_trial=verify_repaint_archive(args.archive,receipt)
    tile_raster_trial=receipt.get('tile_raster_trial')
    assert tile_raster_trial in (None,'cpu-tiles-v1'),'Unknown declared tile raster trial'
    assert tile_raster_trial is None or (args.device_profile=='y07' and args.gpu_actions and args.performance_actions
        and not args.performance_stack_engine and not args.performance_shader_trace), 'Tile raster trial requires isolated measured GPU diagnostics'
    assert not args.performance_shader_restart or repaint_trial is None,'Keep shader restart separate from repaint experiments'
    if args.shader_cache_actions or args.performance_shader_trace:
        from native_shader_cache_checks import verify_archive
        verify_archive(args.archive,receipt,PROJECT)
    assert repaint_trial is None or (args.device_profile=='y07' and args.gpu_actions and args.performance_actions and not args.performance_stack_engine), 'Repaint trial requires its isolated measured Y07 GPU workload'
    if args.menu_performance_actions:
        from urllib.parse import parse_qs
        expected_query={'performance':['1']}
        if args.gpu_actions:expected_query['gpu']=['1']
        assert parse_qs(urlparse(receipt['test_url']).query)==expected_query and not receipt.get('import_wpe_data',False)
    args.output.mkdir(parents=True,exist_ok=False,mode=0o700)
    def adb(*command,timeout=90):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,command)],
            stdin=subprocess.DEVNULL,text=True,timeout=timeout).replace('\r','')
    def shell(command,timeout=90):
        return checked_shell(command,lambda wrapped:adb('shell',wrapped,timeout=timeout)).strip()
    q=shlex.quote
    av_fixture_inputs=None
    if av_inputs is not None:
        assert system_av_observer_inputs()==av_inputs, 'System AV observer changed before device access'
        av_fixture_inputs={name:hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()
            for name in ('rotation-seat.html','rotation-webgl.js','capture-av.html','capture-encode.js')}
    architecture,hostname=shell('uname -m'),shell('hostname')
    assert architecture=='aarch64' and 'YoudaoDictionaryPen' in hostname
    assert not shell('pidof pen_browser weston browser-supervisor pen-gpu-owner pen-vis-copy pen-alpha-reader wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    for package in (PKG,PKG.replace('/secondary/','/'),'/userdata/miniapp/data/mini_app/pkg/'+APP):
        assert shell(f'test -e {q(package)} -o -L {q(package)} && echo occupied || echo free')=='free', \
            'Rotation trial requires an unoccupied app/data path; preserve existing data: '+package
    assert verify_tile_raster_archive(args.archive,receipt)==tile_raster_trial
    config=json.loads(shell('cat /etc/miniapp/resources/cfg.json'))
    screen=config['screen'];touch_device=config['device']['tp']
    assert touch_device.startswith('/dev/input/')
    expected,scanout_size=rotation_profile(args.device_profile,screen)
    registry=json.loads(shell('cat /etc/miniapp/resources/local_packages.json'))
    home=fresh_test_home(registry,APP)
    if args.ime_actions:
        assert (screen['tp_direction'],screen['tp_xoffset'],screen['tp_yoffset'])==(270,113,0),'Physical IME keys are first-SKU only'
    kernel_policy=None
    if args.retained_gpu_ownership or args.stock_gpu_owner or native_owned:
        with zipfile.ZipFile(args.archive) as package:
            manifest=package.read('assets/browser-runtime/runtime-manifest.json')
            assert hashlib.sha256(manifest).hexdigest()==receipt['runtime_manifest_sha256']
            kernel_policy=json.loads(manifest).get('gpu_kernel_policy')
            if not native_owned:
                assert not any(name.endswith('.ko') for name in package.namelist()), 'Retained-module trial must not package a KO'
            else:
                assert json.loads(manifest).get('gpu_owner_protocol') == 'native-v1'
    if args.diagnostic_stock_gpu:
        from diagnostic_stock_gpu_guard import DiagnosticStockGpuGuard
        module_guard=DiagnosticStockGpuGuard(shell,args.serial,kernel_policy,WORK)
    elif args.native_stock_gpu:
        from native_stock_gpu_guard import NativeStockGpuGuard
        module_guard=NativeStockGpuGuard(shell,args.serial,kernel_policy,WORK)
    elif args.stock_gpu_owner:
        from stock_gpu_browser_guard import StockGpuBrowserGuard
        module_guard=StockGpuBrowserGuard(shell,args.serial,args.stock_gpu_owner,kernel_policy)
    else:
        from retained_gpu_trial import RetainedGpuTrial
        module_guard=RetainedGpuTrial(shell,args.serial,args.retained_gpu_ownership,kernel_policy)
    if capture_tool_evidence is None:
        capture_tool_evidence=verify_capture_tool(args.archive,receipt,capture_tool)
    from PIL import Image
    miniapp=shell('pidof miniapp');assert miniapp.isdecimal()
    birth=shell(f"awk '{{print $22}}' /proc/{miniapp}/stat")
    if args.device_profile=='y07' or args.chrome_actions or args.capture_frame_actions or args.system_av_actions or args.remote_send_actions or args.media_actions or args.hevc_mse_actions or args.host_scene_actions:
        crash_before=read_crash_counter(shell)
        taint_before=shell('cat /proc/sys/kernel/tainted')
    remote='/userdisk/pen-rotation-'+str(time.time_ns())
    installed=forwarded=False
    fixture_server=fixture_thread=None
    remote_sender=None
    device_fixture=None
    mic_route=camera_format=None
    evidence={'kind':'native_rotation_trial','device_profile':args.device_profile,'archive_sha256':receipt['archive_sha256'],
        'device':dict(serial=args.serial,architecture=architecture,hostname=hostname,screen=screen,touch_device=touch_device),
        'miniapp_pid':int(miniapp),'miniapp_birth':birth,'modes':[],'outcome':'preflight'}
    evidence['module_guard']=module_guard.receipt
    if args.system_av_actions:
        from capture_trial_profile import capture_trial_profile,current_camera_profile
        capture_profile=capture_trial_profile('y02' if args.device_profile=='y02' else 'meb')
        capture_profile.validate(args.serial,screen)
        capture_profile,camera_source_format=current_camera_profile(shell,capture_profile)
        evidence['system_av_source_format']=camera_source_format
        assert system_av_observer_inputs()==av_inputs, 'System AV observer changed before capture discovery'
        evidence['system_av_inputs']=dict(av_inputs)
        evidence['system_av_fixtures']=dict(av_fixture_inputs)
        snapshot=args.output/'system-av-source';snapshot.mkdir(mode=0o700)
        for name,expected_hash in av_inputs.items():
            payload=Path(__file__).with_name(name).read_bytes()
            assert hashlib.sha256(payload).hexdigest()==expected_hash, 'System AV source changed before snapshot'
            fd=os.open(snapshot/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'wb') as stream:stream.write(payload)
    if args.gpu_frame_integrity_actions:
        assert frame_observer_inputs()==frame_inputs, 'Frame observer changed before admission'
        evidence['gpu_frame_integrity_inputs']=dict(frame_inputs)
        snapshot=args.output/'frame-observer-source';snapshot.mkdir(mode=0o700)
        for name,expected_hash in frame_inputs.items():
            payload=Path(__file__).with_name(name).read_bytes()
            assert hashlib.sha256(payload).hexdigest()==expected_hash, 'Frame source changed before snapshot'
            fd=os.open(snapshot/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'wb') as stream:stream.write(payload)
        evidence['gpu_frame_integrity_source_snapshot']=snapshot.name
        evidence['gpu_frame_integrity_fixture_sha256']=hashlib.sha256((args.fixture_directory/'gpu-frame-integrity.html').read_bytes()).hexdigest()
    if stock_scope:evidence['native_stock_scope']=stock_scope
    if args.gpu_fault_actions:
        evidence['fault_tool']=fault_tool;evidence['diagnostic_archive']=fault_archive
        names=('miniapp_rotation_trial.py','diagnostic_gpu_admission.py','diagnostic_stock_gpu_guard.py',
               'native_stock_gpu_guard.py','native_gpu_fault_control.py','native_gpu_fault_checks.py',
               'native_renderer_evidence.py','native_profile_geometry.py','native_session_readiness.py',
               'native_gpu_kernel_reset_checks.py','collect_gpu_scope.py','gpu_module_trial.py',
               'native_settings_controls.py','device_privacy_fixture.py','privacy_http.c','remote_shell.py')
        evidence['gpu_fault_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in names}
        evidence['gpu_fault_fixture_sha256']=hashlib.sha256((args.fixture_directory/'gpu-kernel-reset.html').read_bytes()).hexdigest()
    if args.gpu_process_loss_actions:
        evidence['gpu_process_loss_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_gpu_loss_checks.py','native_renderer_evidence.py',
                'native_stock_gpu_guard.py','native_profile_geometry.py','native_settings_controls.py')}
        evidence['gpu_process_loss_fixture_sha256']=hashlib.sha256((args.fixture_directory/'gpu-recovery.html').read_bytes()).hexdigest()
    if args.gpu_kernel_reset_actions:
        evidence['kernel_reset_tool']=kernel_reset_tool
        evidence['kernel_reset_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_gpu_kernel_reset_checks.py','native_gpu_reset_control.py',
                         'native_stock_gpu_guard.py','native_renderer_evidence.py','native_profile_geometry.py',
                         'native_settings_controls.py','device_privacy_fixture.py','privacy_http.c','remote_shell.py')}
        evidence['kernel_reset_fixture_sha256']=hashlib.sha256((args.fixture_directory/'gpu-kernel-reset.html').read_bytes()).hexdigest()
    if args.browser_pm_mode:
        evidence['browser_pm_archive']=browser_pm_archive
        evidence['browser_pm_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_browser_pm_checks.py','native_browser_pm_control.py',
                'pm_device_evidence.py','native_browser_pm_transport.py','collect_gpu_scope.py','native_map_snapshot.py',
                'native_gpu_kernel_reset_checks.py','native_stock_gpu_guard.py',
                'native_renderer_evidence.py','native_profile_geometry.py','native_settings_controls.py',
                'gpu_module_trial.py','device_privacy_fixture.py','privacy_http.c','remote_shell.py')}
        evidence['browser_pm_fixture_sha256']=hashlib.sha256((args.fixture_directory/'gpu-kernel-reset.html').read_bytes()).hexdigest()
    evidence['capture_tool']=capture_tool_evidence
    if args.stats_iterator_kind:
        evidence['stats_iterator_archive']=stats_archive
        names=('miniapp_rotation_trial.py','native_rtc_stats_iterator_checks.py','capture_native_samples.py',
            'native_capture_frame_checks.py','native_capture_audio_checks.py','capture_trial_profile.py',
            'native_process_sample.py','cdp_client.py','remote_shell.py','device_privacy_fixture.py','privacy_http.c')
        snapshot=args.output/'stats-source';snapshot.mkdir(mode=0o700)
        evidence['stats_iterator_inputs']={}
        for name in names:
            raw=Path(__file__).with_name(name).read_bytes();(snapshot/name).write_bytes(raw);(snapshot/name).chmod(0o600)
            evidence['stats_iterator_inputs'][name]=hashlib.sha256(raw).hexdigest()
        evidence['stats_iterator_fixtures']={name:hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()
            for name in ('rotation-seat.html','rotation-webgl.js','rtc-stats-seat.html','rtc-stats-iterator.js')}
    if repaint_trial is not None:evidence['repaint_window_trial_ms']=repaint_trial
    evidence['module_guard_source_sha256']=hashlib.sha256(Path(__file__).with_name(
        'diagnostic_stock_gpu_guard.py' if args.diagnostic_stock_gpu else 'native_stock_gpu_guard.py' if args.native_stock_gpu else 'stock_gpu_browser_guard.py' if args.stock_gpu_owner else 'retained_gpu_trial.py').read_bytes()).hexdigest()
    if native_lifecycle:
        evidence['native_stock_lifecycle_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_stock_lifecycle.py','native_stock_gpu_guard.py',
                'native_y07_ime_home_checks.py','ordinary_lifecycle_trial.py','remote_shell.py',
                'native_session_readiness.py','cdp_client.py','collect_gpu_scope.py','native_input_activity.py')}
    fd_probe=None
    map_probe=None
    stack_probe=None
    resource_probe=None
    if args.native_process_sampler:
        from native_resource_snapshot import build_probe
        assert shell('test -x /bin/timeout && echo supported')=='supported','Finite resource observer requires system timeout'
        resource_probe,evidence['resource_probe']=build_probe(PROJECT,args.output)
    if args.performance_stack_engine:
        from native_thread_stacks import build_probe
        stack_probe,evidence['stack_probe']=build_probe(PROJECT,args.output)
        evidence['stack_probe']['engine_sha256']=stack_engine_sha
        if stack_libc_image:evidence['stack_probe']['libc_image']=stack_libc_image
    if args.gpu_actions or args.driver_search_actions:
        from native_map_snapshot import build_probe
        assert shell('test -x /bin/timeout && echo supported')=='supported','Finite map observer requires system timeout'
        map_probe,evidence['map_probe']=build_probe(PROJECT,args.output)
    if soak:
        from native_fd_snapshot import build_probe,snapshot_fds
        assert shell('test -x /bin/timeout && echo supported')=='supported','Finite FD observer requires system timeout'
        fd_probe,evidence['fd_probe']=build_probe(PROJECT,args.output)
        evidence['fd_probe']['stability_observer_sha256']=hashlib.sha256(
            Path(__file__).with_name('native_stability_checks.py').read_bytes()).hexdigest()
    if (args.media_actions or args.hevc_mse_actions) and not args.remote_send_actions:
        from native_fd_snapshot import build_probe
        assert fd_probe is None,'Keep functional media separate from the soak actor'
        fd_probe,evidence['fd_probe']=build_probe(PROJECT,args.output)
        evidence['fd_probe']['usage']='functional-media-complete-native-census'
    evidence['input_readiness_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('miniapp_rotation_trial.py','native_session_readiness.py','native_ime_limit_checks.py','native_app_registry.py')}
    if args.capture_frame_actions:
        from capture_trial_profile import capture_trial_profile
        capture_trial_profile('meb').validate(args.serial,screen)
        evidence['capture_frame_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_capture_frame_checks.py','native_capture_audio_checks.py',
                'native_capture_camera_checks.py','device_privacy_fixture.py','privacy_http.c','cdp_client.py',
                'capture_trial_profile.py','remote_shell.py','native_session_readiness.py','native_app_registry.py')}
        evidence['capture_frame_fixture_inputs']={name:hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()
            for name in ('rotation-seat.html','rotation-webgl.js','capture-frame.html')}
    if args.media_native_only:evidence['media_scope']='native-only'
    if args.input_resync_actions:
        evidence['input_resync_scope']='native-only-physical-evdev-overrun'
        evidence['input_resync_inputs']={name:hashlib.sha256((PROJECT/name).read_bytes()).hexdigest() for name in (
            'tools/diagnostics/pen_touch_overrun.cc','chromium/shared/pen-process-stamp.h',
            'chromium/tests/native_input_resync.py','chromium/tests/miniapp_rotation_trial.py')}
    if args.host_scene_actions:
        evidence['host_scene_inputs']={name:hashlib.sha256((PROJECT/name).read_bytes()).hexdigest() for name in (
            'chromium/tests/native_y02_scene_checks.py','chromium/tests/miniapp_rotation_trial.py',
            'tools/diagnostics/evdev_touch_injector.c')}
    if args.display_power_actions:
        evidence['power_scope']='native-only-physical-sleep-wake-observation'
        evidence['power_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_display_power.py','native_process_sample.py','cdp_client.py')}
        evidence['power_key_source_sha256']=hashlib.sha256((PROJECT/'tools/diagnostics/evdev_wake_key.c').read_bytes()).hexdigest()
    if args.webcodecs_controls:
        from native_webcodecs_controls import SCRIPT
        evidence['media_scope']=('native-only' if args.media_native_only else 'four-direction')+'-webcodecs-controls-no-file-playback-or-rtc'
        evidence['webcodecs_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_webcodecs_controls.py','native_media_resources.py','native_fd_snapshot.py','cdp_client.py')}
        evidence['webcodecs_fixture_sha256']=hashlib.sha256(SCRIPT.read_bytes()).hexdigest()
    if args.hevc_mse_actions:
        from native_mse_checks import describe_mse_samples
        evidence['hevc_mse_samples']=describe_mse_samples(args.fixture_directory,'hevc')
        evidence['hevc_mse_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_rotated_media_checks.py','native_mse_checks.py',
                'native_media_checks.py','native_media_resources.py','native_fd_snapshot.py','mse_timeline.py',
                'native_process_sample.py','collect_gpu_scope.py','cdp_client.py','generate_mse_fixture.py')}
        evidence['hevc_mse_fixture_inputs']={name:hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()
            for name in ('rotation-seat.html','rotation-webgl.js','mse-seat.html','mse-720.mp4','mse-360.mp4','mse-fixture.json')}
        snapshot=args.output/'source-snapshot';snapshot.mkdir(mode=0o700)
        for name,value in evidence['hevc_mse_inputs'].items():
            source=Path(__file__).with_name(name).read_bytes()
            assert hashlib.sha256(source).hexdigest()==value,'HEVC reader changed before install: '+name
            saved=snapshot/name
            with saved.open('xb') as stream:stream.write(source)
            saved.chmod(0o600)
        evidence['hevc_mse_source_snapshot']={'directory':'source-snapshot','before_installation':True}
    if args.y07_volume_actions:evidence['system_volume_scope']='y07-native-decrease-restore'
    current={}
    off_start=None
    if args.startup_observations:
        parsed=urlparse(receipt['test_url'])
        assert (parsed.scheme,parsed.netloc,parsed.path)==('http','127.0.0.1:49153','/rotation-seat.html')
        assert not receipt.get('import_wpe_data',False) and receipt.get('diagnostic_timeout_seconds')==600
        evidence['startup_probe_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_session_readiness.py','device_privacy_fixture.py','cdp_client.py','collect_gpu_scope.py')}
        evidence['startup_fixture_inputs']=performance_fixture_inputs(args.fixture_directory)
    if args.shader_cache_actions:
        evidence['shader_cache_probe_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_shader_cache_checks.py','native_profile_geometry.py',
                'rotation_chrome_fixture.cc','cdp_client.py')}
    if args.y07_ime_actions:
        evidence['ime_probe_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_y07_rotated_ime.py','native_y07_chinese_keyboard.py',
                'native_y07_keyboard_layout.py','native_primary_snapshot.py','native_rotated_ime_checks.py',
                'native_ime_limit_checks.py','device_privacy_fixture.py','cdp_client.py','collect_gpu_scope.py')}
        evidence['ime_fixture_inputs']={name:hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()
            for name in ('rotation-seat.html','rotation-webgl.js')}
    if args.performance_actions:
        if cache_trace_patch:evidence['paint_cache_trace_patch_sha256']=cache_trace_patch
        if layer_trace_patch:evidence['paint_layer_trace_patch_sha256']=layer_trace_patch
        if fragment_trace_patch:evidence['paint_fragment_trace_patch_sha256']=fragment_trace_patch
        evidence['performance_inputs']=performance_fixture_inputs(args.fixture_directory,args.performance_webgl)
        evidence['performance_probe_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_performance_checks.py','native_process_sample.py',
                'comparison_metrics.py','device_privacy_fixture.py','native_y07_ime_home_checks.py','cdp_client.py','collect_gpu_scope.py','native_map_snapshot.py')}
        if args.native_stock_gpu:
            evidence['performance_probe_inputs'].update({name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                for name in ('native_stock_performance.py','native_stock_gpu_guard.py')})
        if args.performance_trace:
            names=('native_frame_trace.py','native_gate_trace.py','native_alpha_trace.py')+(('pipeline_trace.py','memory_trace.py') if args.performance_chromium_trace else ())
            evidence['performance_probe_inputs'].update({name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in names})
        if stack_probe:
            evidence['performance_probe_inputs']['native_thread_stacks.py']=hashlib.sha256(Path(__file__).with_name('native_thread_stacks.py').read_bytes()).hexdigest()
            if stack_libc_image:
                evidence['performance_probe_inputs']['native_libc_symbols.py']=hashlib.sha256(Path(__file__).with_name('native_libc_symbols.py').read_bytes()).hexdigest()
        if physical_scroll:
            evidence['performance_probe_inputs'].update({name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                for name in ('native_physical_scroll.py','native_rotated_chrome_checks.py')})
            evidence['physical_touch_source_sha256']=hashlib.sha256((PROJECT/'tools/diagnostics/evdev_touch_injector.c').read_bytes()).hexdigest()
        if resource_probe:
            evidence['performance_probe_inputs']['native_resource_snapshot.py']=hashlib.sha256(Path(__file__).with_name('native_resource_snapshot.py').read_bytes()).hexdigest()
        if soak:
            for name in ('native_stability_checks.py','native_fd_snapshot.py','native_media_resources.py'):
                evidence['performance_probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        if args.performance_shader_restart:
            evidence['performance_probe_inputs']['native_shader_cache_checks.py']=hashlib.sha256(Path(__file__).with_name('native_shader_cache_checks.py').read_bytes()).hexdigest()
    if args.tab_departure_actions:
        evidence['tab_departure_inputs']={name:hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()
            for name in ('rotation-seat.html','rotation-webgl.js','dialog-seat.html')}
        evidence['tab_departure_probe_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_tab_departure_checks.py','cdp_client.py',
                'native_session_readiness.py','native_app_registry.py')}
    if args.media_actions:
        evidence['media_probe_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_rotated_media_checks.py','native_media_checks.py',
                'native_media_resources.py','native_process_sample.py','native_cpu_vpu_checks.py',
                'native_fd_snapshot.py','collect_gpu_scope.py','cdp_client.py')}
        evidence['media_fixture_inputs']={name:hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()
            for name in ('rotation-seat.html','rotation-webgl.js',
                'remote-rtc-seat.html' if args.remote_media_host else 'media-seat.html')}
        if not args.remote_send_actions:
            evidence['media_fixture_inputs']['test-720p30.mp4']=hashlib.sha256(
                (args.fixture_directory/'test-720p30.mp4').read_bytes()).hexdigest()
        if args.remote_media_host:
            evidence['media_probe_inputs']['native_remote_rtc.py']=hashlib.sha256(Path(__file__).with_name('native_remote_rtc.py').read_bytes()).hexdigest()
            evidence['remote_media']='Independent host sends 1280x720 H264, generated Opus and DataChannel; pen receives only'
            if args.remote_send_actions:
                evidence['remote_media']='Pen sends generated 640x480 H264/Opus/DataChannel; independent host receives; no camera/microphone'
                evidence['media_probe_inputs']['native_remote_send_checks.py']=hashlib.sha256(Path(__file__).with_name('native_remote_send_checks.py').read_bytes()).hexdigest()
        if args.media_home_actions:
            for name in ('native_active_media_home.py','native_y07_ime_home_checks.py','ordinary_lifecycle_trial.py'):
                evidence['media_probe_inputs'][name]=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        if args.y07_volume_actions:
            evidence['media_probe_inputs'].update({name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                for name in ('native_y07_volume_checks.py','native_volume_checks.py','host_scene_checks.py')})
    if args.chrome_actions:
        evidence['chrome_probe_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_rotated_chrome_checks.py','native_overflow_checks.py',
                'native_ime_limit_checks.py','rotation_chrome_fixture.cc')}
        evidence['chrome_touch_source_sha256']=hashlib.sha256((PROJECT/'tools/diagnostics/evdev_touch_injector.c').read_bytes()).hexdigest()
        evidence['chrome_fixture_inputs']={name:hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()
            for name in ('rotation-seat.html','rotation-webgl.js')}
    if args.menu_performance_actions:
        evidence['menu_performance_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('miniapp_rotation_trial.py','native_menu_performance_checks.py','native_process_sample.py',
                'native_overflow_checks.py','rotation_chrome_fixture.cc','cdp_client.py')+
                (('native_menu_trace.py','native_frame_trace.py') if args.menu_frame_trace else ())}
        evidence['menu_touch_source_sha256']=hashlib.sha256((PROJECT/'tools/diagnostics/evdev_touch_injector.c').read_bytes()).hexdigest()
        evidence['menu_fixture_inputs']={name:hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()
            for name in ('rotation-seat.html','rotation-webgl.js')}
    success='verified-four-direction-native-gpu' if args.gpu_actions else 'verified-four-direction-native-cpu'
    def identity():
        from native_session_readiness import scoped_identity
        return scoped_identity(shell(f'cat {q(WORK+"/browser.pid")} 2>/dev/null || true'),RUNTIME,WORK)
    def owned_stop():
        try:owner=identity()
        except subprocess.CalledProcessError:return
        if not owner:return
        from native_session_readiness import terminate_scoped_supervisor
        evidence.setdefault('cleanup_stop_observations',[]).append(
            terminate_scoped_supervisor(shell,owner,RUNTIME,WORK))
    def stopped(timeout=90):return not shell('pidof pen_browser weston browser-supervisor pen-gpu-owner pen-vis-copy pen-alpha-reader || true',timeout=timeout)
    def read_page():
        pages=[page for page in get_json('http://127.0.0.1:19381/json/list') if page.get('type')=='page']
        assert len(pages)==1,'Logical tabs retained hidden WebContents'
        target=pages[0]
        client=Client(target['webSocketDebuggerUrl'])
        try:
            expression='({width:innerWidth,height:innerHeight,url:location.href,language:navigator.language,result:window.rotationResult,gpu:window.rotationGPU,ime:window.rotatedImeProbe?.(),imeParent:window.rotatedImeParentProbe?.(),targets:[...document.querySelectorAll("button")].map(b=>({id:b.id,x:b.getBoundingClientRect().x,y:b.getBoundingClientRect().y,width:b.offsetWidth,height:b.offsetHeight}))})'
            return client.call('Runtime.evaluate',{'expression':expression,'returnByValue':True})['result'].get('value')
        finally:client.close()
    def gpu_completion(previous=None):
        pages=[page for page in get_json('http://127.0.0.1:19381/json/list') if page.get('type')=='page']
        assert len(pages)==1,'GPU completion requires the single owned page'
        client=Client(pages[0]['webSocketDebuggerUrl'])
        try:return observe_webgl_completion(client,previous)
        finally:client.close()
    def wait_ready(mode,old_session='',trigger=None):
        began=time.monotonic();deadline=began+60
        observation=StartupObservation(*trigger,previous=old_session) if args.startup_observations else None
        last={};restored_navigation_session=None
        while time.monotonic()<deadline:
            poll_began=time.monotonic()
            assert shell('pidof miniapp')==miniapp and shell(f"awk '{{print $22}}' /proc/{miniapp}/stat")==birth, \
                'MiniApp host changed during rotation; stop this trial'
            session=shell(f'cat {q(WORK+"/browser-session")} 2>/dev/null || true')
            ready=shell(f'cat {q(WORK+"/browser-ready")} 2>/dev/null || true')
            permitted=shell(f'cat {q(WORK+"/input-enabled")} 2>/dev/null || true')
            last.update(session=session,ready=ready,permission=permitted)
            fresh=bool(re.fullmatch('[0-9a-f]{32}',session)) and session!=old_session
            owner=None
            if fresh and (observation or ready==session and permitted=='1'):
                owner=identity()
                if owner and shell(f'readlink /proc/{owner["pid"]}/exe')!=RUNTIME+'/browser-supervisor':raise AssertionError(owner)
            if observation:observation.snapshot(session,ready,permitted,owner is not None,poll_began,time.monotonic())
            if fresh and owner and ready==session and permitted=='1':
                touch=shell(f'cat {q(WORK+"/weston.log")}')
                from native_ime_limit_checks import scene_gate_ready
                if not scene_gate_ready(touch,0):
                    last['scene_gate_clear']=False
                    time.sleep(.1);continue
                last['scene_gate_clear']=True
                matches=re.findall(r'panel=(\d+)x(\d+) rotation=(\d+) crop=(-?\d+)\.\.(-?\d+),(-?\d+)\.\.(-?\d+)',touch)
                if matches:
                    values=tuple(map(int,matches[-1]));w,h,angle=values[:3]
                    assert (w,h,angle)==expected[mode],(mode,values)
                    query_began=time.monotonic()
                    try:page=read_page()
                    except Exception as error:
                        page=None;last['page_error']=str(error)
                    last['page']=page
                    if args.capture_frame_actions and old_session and restored_navigation_session!=session and \
                            capture_restored_page(page,w,h,80 if w<h else 44):
                        from native_capture_frame_checks import capture_sources_idle
                        assert capture_sources_idle(shell),'Restored document retained capture across rotation'
                        evidence.setdefault('capture_geometry_restores',[]).append(dict(session=session,mode=mode,
                            restored_url=page['url'],viewport=[page['width'],page['height']],sources_idle=True))
                        target=next(row for row in get_json('http://127.0.0.1:19381/json/list') if row['type']=='page')
                        client=Client(target['webSocketDebuggerUrl'])
                        try:client.call('Page.navigate',{'url':receipt['test_url']})
                        finally:client.close()
                        restored_navigation_session=session
                        continue
                    qualified=bool(page and page.get('result') and page['url']==receipt['test_url'])
                    if observation:observation.query(qualified,query_began,time.monotonic())
                    if qualified:
                        toolbar=80 if w<h else 44
                        assert (page['width'],page['height'])==(w,h-toolbar),(mode,page)
                        current.update(mode=mode,width=w,height=h,rotation=angle,crop=values[3:],
                            session=session,owner=owner,toolbar=toolbar,scene_gate_verified=True)
                        if observation:current['startup_observation']=observation.report()
                        return round(time.monotonic()-began,3)
            time.sleep(.1)
        evidence['last_ready_observation']=last
        raise AssertionError('No presented, input-ready '+mode+': '+json.dumps(last))
    def inject(kind,*points,settle=.3):
        if kind=='short-swipe':
            numbers=[number for point in points for number in raw_point(*point,current['width'],current['height'],current['rotation'],current['crop'])]
            assert len(numbers)==4
            command=' '.join(q(value) for value in (remote+'/touch-injector',touch_device,'swipe-guarded',
                WORK+'/input-enabled',WORK+'/browser-session',current['session']))
            value=json.loads(shell(command+' '+' '.join(map(str,[*numbers,12,180]))))
            assert value.get('guarded_swipe_status')==0 and value.get('clock')=='CLOCK_MONOTONIC',value
            window=value.get('window_ns')
            assert isinstance(window,list) and len(window)==2 and all(type(v) is int for v in window) and 0<window[0]<window[1],value
            return value
        if native_owned or args.device_profile=='y07' or args.chrome_actions or args.capture_frame_actions or args.remote_send_actions or args.media_actions or args.hevc_mse_actions or args.host_scene_actions:
            assert shell('cat '+q(WORK+'/browser-session'))==current['session'] and \
                shell('cat '+q(WORK+'/input-enabled'))=='1','Host has not admitted this session'
            info=json.loads(shell(q(remote+'/touch-injector')+' '+q(touch_device)+' info'))
            assert info['active_contacts']==0,'Do not overlap physical input with the rotation actor'
        numbers=[]
        for x,y in points:numbers.extend(raw_point(x,y,current['width'],current['height'],current['rotation'],current['crop']))
        if kind=='drag':numbers.extend((12,500))
        if kind=='swipe-reverse':numbers.extend((12,60))
        if kind=='swipe-reverse-timed':numbers.extend((32,480))
        command=kind
        admission=(q(WORK+'/input-enabled')+' '+q(WORK+'/browser-session')+' '+q(current['session'])+' ') if kind in ('swipe-reverse','swipe-reverse-timed') else ''
        status=shell(f'{q(remote+"/touch-injector")} {q(touch_device)} {command} '+admission+' '.join(map(str,numbers)))
        if kind=='swipe-reverse':
            assert json.loads(status)=={'reverse_swipe_status':0},'Native swipe failed despite an old adbd status zero'
        if kind=='swipe-reverse-timed':
            result=json.loads(status)
            assert result['reverse_swipe_status']==0 and result['clock']=='CLOCK_MONOTONIC',result
            return result
        time.sleep(settle)
    def capture(name):
        endpoint=shell(f'cat {q(WORK+"/capture-endpoint")}')
        assert endpoint.startswith('/run/pen-browser-'+current['session']+'-') and endpoint.endswith('/capture.sock')
        path=remote+'/'+name+'.png'
        response=acquire_capture(lambda:shell(f'LD_LIBRARY_PATH={q(RUNTIME+"/lib")} {q(remote+"/capture")} {q(endpoint)} /dev/dri/card0 {q(path)} 2>&1; printf "CAPTURE_STATUS:%s\\n" "$?"'))
        assert response['released'] and (response['width'],response['height'])==scanout_size,response
        adb('pull',path,args.output/(name+'.png'))
        return response
    def primary_capture(name):
        from native_primary_snapshot import snapshot
        def verify():
            assert shell('pidof miniapp')==miniapp and shell(f"awk '{{print $22}}' /proc/{miniapp}/stat")==birth
            assert read_crash_counter(shell)==crash_before and shell('cat /proc/sys/kernel/tainted')==taint_before
            clients=shell('cat /sys/kernel/debug/dri/0/clients')
            assert re.search(r'^\s+miniapp\s+'+miniapp+r'\s+0\s+y\s+y\s+0\s+0\s*$',clients,re.M)
        _,observed=snapshot(shell,adb,remote+'/primary-snapshot',RUNTIME,remote,args.output/name,verify)
        evidence.setdefault('primary_snapshots',{})[name]=observed
    def y07_volume_trial(observe,result):
        import base64
        from host_scene_checks import decode_host_scene
        from native_y07_volume_checks import system_volume_trial_y07
        assert args.y07_volume_actions and current['mode']=='native' and \
            (current['width'],current['height'],current['rotation'])==(568,1210,180)
        def permission():
            assert shell('cat '+q(WORK+'/browser-session'))==current['session'], 'Volume diagnostic session changed'
            return shell('cat '+q(WORK+'/input-enabled'))
        def scene():
            raw=shell('base64 '+q(WORK+'/host-scene'))
            payload=base64.b64decode(''.join(raw.split()),validate=True)
            value=decode_host_scene(payload,current['session'])
            permission()
            return value
        def effective_gate():
            permission()
            line=shell("grep -F 'Pen diagnostic touch gate:' "+q(WORK+'/weston.log')+' | tail -n 1')
            match=re.search(r'Pen diagnostic touch gate: (enabled|blocked) reason=\S+$',line)
            return ('1' if match[1]=='enabled' else '0') if match else None
        def system_touch(kind,*points):
            permission()  # Check ownership, without granting webpage admission.
            allowed=(kind,points) in (
                ('swipe',((284,5),(284,430))),('swipe',((284,1208),(284,400))),
                ('tap',((352,859),)),('tap',((352,883),)))
            assert allowed, 'Unmeasured system-volume gesture'
            info=json.loads(shell(q(remote+'/touch-injector')+' '+q(touch_device)+' info'))
            assert info['active_contacts']==0, 'Do not overlap real system-UI input'
            numbers=[number for point in points for number in raw_point(*point,568,1210,180,current['crop'])]
            if kind=='swipe':numbers.extend((32,500))
            response=shell(q(remote+'/touch-injector')+' '+q(touch_device)+' '+kind+' '+
                ' '.join(map(str,numbers))+'; echo INPUT_STATUS:$?')
            assert response.endswith('INPUT_STATUS:0'),response
        return system_volume_trial_y07(shell,observe,result,system_touch,scene,permission,effective_gate,RUNTIME)
    def frame_stats():
        endpoint=shell('cat '+q(WORK+'/capture-endpoint'))
        assert endpoint.startswith('/run/pen-browser-'+current['session']+'-') and endpoint.endswith('/capture.sock')
        raw=shell('LD_LIBRARY_PATH='+q(RUNTIME+'/lib')+' '+q(remote+'/capture')+' '+q(endpoint)+' --stats; echo STATS_STATUS:$?').splitlines()
        assert len(raw)==2 and raw[-1]=='STATS_STATUS:0','Missing native KMS statistics'
        return json.loads(raw[0])
    def frame_trace(operation):
        assert operation in ('start','stop','read')
        endpoint=shell('cat '+q(WORK+'/capture-endpoint'))
        assert endpoint.startswith('/run/pen-browser-'+current['session']+'-') and endpoint.endswith('/capture.sock')
        flag='--trace' if operation=='read' else '--trace-'+operation
        raw=shell('LD_LIBRARY_PATH='+q(RUNTIME+'/lib')+' '+q(remote+'/capture')+' '+q(endpoint)+' '+flag+'; echo TRACE_STATUS:$?').splitlines()
        assert len(raw)==2 and raw[-1]=='TRACE_STATUS:0','Missing native frame timing trace'
        trace=json.loads(raw[0])
        if operation=='read':
            from native_gate_trace import read_gate_trace
            stamp=trace.get('started_ns')
            assert type(stamp) is int and 0<stamp<2**64 and re.fullmatch(r'[0-9a-f]{32}',current['session'])
            log=shell('cat '+q(WORK+'/weston.log'))
            payload=log.encode('utf-8')
            path=args.output/('frame-trace-'+current['session']+'-'+str(stamp)+'-weston.log')
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'wb') as stream:stream.write(payload)
            trace['raw_gate_log']={'path':path.name,'sha256':hashlib.sha256(payload).hexdigest(),
                'bytes':len(payload),'session':current['session']}
            trace['input_gate_trace']=read_gate_trace(log,trace)
        return trace
    def check(mode,ready_seconds,phase='initial'):
        if native_owned:module_guard.verify_active(current['session'],mode)
        label=observation_label(mode,phase)
        assert phase=='initial' or (phase=='warm-restart' and args.performance_shader_restart) or native_lifecycle
        page=read_page();assert page['result']['trusted']
        w,h=current['width'],current['height'];toolbar=current['toolbar']
        if args.native_stock_passive_power:
            assert not page['result']['clicks'] and page['result']['touches']==0 and page['result']['downs']==0, 'Passive control received input'
        else:
            for target in page['targets']:
                inject('tap',(target['x']+target['width']/2,target['y']+target['height']/2+current['toolbar']))
            page=read_page();assert page['result']['clicks'][-4:]==list(COLORS),page
            inject('pair',(w*.35,toolbar+(h-toolbar)*.45),(w*.65,toolbar+(h-toolbar)*.55))
            time.sleep(1.2)
            page=read_page()
            assert page['result']['touches']==2,'Failed candidate did not replay multitouch'
        if args.gpu_actions:
            observed=observe_webgl_progress(read_page)
            completion=gpu_completion()
            evidence.setdefault('webgl_observer_checks',[]).append(dict(mode=mode,session=current['session'],
                phase='before_capture',completion=completion,**observed))
            assert observed['advanced'],'WebGL did not advance before the diagnostic capture'
        response=capture(label)
        image=Image.open(args.output/(label+'.png')).convert('RGB')
        samples={}
        for target in page['targets']:
            point=scanout_point(round(target['x']+6),round(target['y']+6+toolbar),w,h,current['rotation'])
            pixel=image.getpixel(point);expected=COLORS[target['id']]
            assert max(abs(a-b) for a,b in zip(pixel,expected))<=3,(mode,target['id'],point,pixel,expected)
            samples[target['id']]=pixel
        # Inspect delivered raster geometry, not CSS dimensions alone.
        purple=[(x,y) for y in range(image.height) for x in range(image.width)
                if image.getpixel((x,y))==(128,32,192)]
        assert purple,'Missing rasterized circle'
        span_x=max(x for x,y in purple)-min(x for x,y in purple)+1
        span_y=max(y for x,y in purple)-min(y for x,y in purple)+1
        assert abs(span_x-span_y)<=2 and 96<=span_x<=100,(mode,span_x,span_y)
        (args.output/(label+'-drm.txt')).write_text(shell('cat /sys/kernel/debug/dri/0/state'))
        (args.output/(label+'-chromium.log')).write_text(shell(f'cat {q(WORK+"/chromium.log")}'))
        weston_log=shell(f'cat {q(WORK+"/weston.log")}')
        (args.output/(label+'-weston.log')).write_text(weston_log)
        if repaint_trial is not None:
            assert f'Pen repaint window trial: configured={repaint_trial} effective={repaint_trial} gpu=1' in weston_log,'Configured repaint experiment is not actually active'
        row={'mode':mode,'panel':[w,h],'toolbar_height':toolbar,
            'output_rotation':current['rotation'],'crop':current['crop'],'session':current['session'],
            'scene_gate_verified':current['scene_gate_verified'],
            'supervisor_pid':int(current['owner']['pid']),'ready_seconds':ready_seconds,
            'page':page,'capture':response,'marker_pixels':samples,'circle_pixels':[span_x,span_y]}
        if args.native_stock_passive_power:row['passive_control_no_touch_acceptance']=True
        if phase!='initial':row['phase']=phase
        if phase=='warm-restart':
            row['phase']=phase;evidence['shader_restart']['warm']=row
        else:evidence['modes'].append(row)
        if args.startup_observations:
            assert current['startup_observation']['session']==current['session']
            row['startup_observation']=current['startup_observation']
        if args.driver_search_actions:
            from native_driver_search import observe
            row['driver_search']=observe(shell,RUNTIME,current['session'],args.gpu_actions,remote+'/proc-maps')
        if args.session_actions:
            tabs=live_tabs()
            assert tabs==evidence['session_before'],(mode,tabs,evidence['session_before'])
            row['tabs']=tabs
        if args.shader_cache_actions:
            from native_shader_cache_checks import snapshot
            row['shader_cache']=snapshot(shell,WORK,current['session'],1)
        if args.gpu_actions:
            assert shell(f'cat {q(WORK+"/gpu-profile")}')=='gpu','GPU startup fell back; do not accept it as GPU'
            observed=observe_webgl_progress(read_page)
            completed=gpu_completion(completion)
            evidence.setdefault('webgl_observer_checks',[]).append(dict(mode=mode,session=current['session'],
                phase='after_capture',completion=completed,**observed))
            before,after=observed['before'],observed['after']
            assert observed['advanced'],'WebGL did not resume after the diagnostic capture'
            browser=get_json('http://127.0.0.1:19381/json/version')
            client=Client(browser['webSocketDebuggerUrl'])
            try:information=client.call('SystemInfo.getInfo')['gpu']
            finally:client.close()
            assert information['featureStatus']['gpu_compositing']=='enabled',information
            scope=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                '--serial',args.serial,'--runtime',RUNTIME,'--scope','scoped',
                '--observation-file',str(args.output/(label+'-scope-observation.json')),
                '--map-probe',remote+'/proc-maps','--map-probe-sha256',evidence['map_probe']['binary_sha256']],
                stdin=subprocess.DEVNULL,text=True,timeout=45))
            row['gpu_evidence']={'before':before,'after':after,'information':information,'scope':scope}
            from collect_gpu_scope import process_identity
            from tile_raster_policy import observed_gpu_path
            browsers=[item for item in scope['processes'] if item['role']=='browser']
            assert len(browsers)==1
            browser=browsers[0];pid=browser['pid']
            stat_path='/proc/'+str(pid)+'/stat'
            assert process_identity(shell('cat '+stat_path))['birth']==browser['birth']
            command=shell("tr '\\000' ' ' < /proc/"+str(pid)+'/cmdline')
            raster=observed_gpu_path(tile_raster_trial,information,command)
            assert process_identity(shell('cat '+stat_path))['birth']==browser['birth']
            if tile_raster_trial:
                assert 'Pen tile raster trial: mode=cpu-tiles compositor=gpu' in shell('cat '+q(WORK+'/chromium.log'))
            row['gpu_evidence']['tile_raster']={**raster,'pid':pid,'birth':browser['birth']}
        if args.gpu_frame_integrity_actions:
            from native_gpu_frame_trial import run_checks
            from native_profile_geometry import ProfileGeometry
            scope_index=0
            def integrity_scope(mode):
                nonlocal scope_index
                scope_index+=1
                return json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                    '--serial',args.serial,'--runtime',RUNTIME,'--scope',mode,
                    '--map-probe',remote+'/proc-maps','--map-probe-sha256',evidence['map_probe']['binary_sha256'],
                    '--observation-file',str(args.output/(label+'-integrity-scope-'+str(scope_index)+'.json'))],
                    stdin=subprocess.DEVNULL,text=True,timeout=45))
            def integrity_inject(command):
                assert shell('pidof miniapp')==miniapp and shell(f"awk '{{print $22}}' /proc/{miniapp}/stat")==birth
                assert shell('cat '+q(WORK+'/browser-session'))==current['session'] and shell('cat '+q(WORK+'/input-enabled'))=='1'
                parts=command.split()
                assert parts[0] in ('tap','drag') and len(parts)==(3 if parts[0]=='tap' else 7)
                assert all(value.isdecimal() for value in parts[1:])
                assert json.loads(shell(q(remote+'/touch-injector')+' '+q(touch_device)+' info'))['active_contacts']==0
                shell(q(remote+'/touch-injector')+' '+q(touch_device)+' '+' '.join(map(q,parts)))
                time.sleep(.3)
            run_checks('http://127.0.0.1:19381',receipt['test_url'],shell,integrity_inject,WORK,RUNTIME,
                current['owner'],current['session'],row,capture,integrity_scope,module_guard,
                ProfileGeometry(w,h,current['rotation'],current['crop']),args.output,frame_stats,mode)
        if args.performance_shader_restart and mode=='native':
            from native_shader_cache_checks import snapshot
            row['shader_cache_before']=snapshot(shell,WORK,current['session'],1)
        if args.ime_actions:
            from native_rotated_ime_checks import run_rotated_ime_checks
            def system_key(x,y):
                # Framework IME stays in its native physical direction. Do not
                # transform these observed raw evdev keys with the web viewport.
                shell(f'{q(remote+"/touch-injector")} {q(touch_device)} tap {x} {y}')
                time.sleep(.15)
            run_rotated_ime_checks(mode,read_page,lambda point:inject('tap',point),system_key,
                shell,WORK,current['session'],w,h,toolbar,row)
        if args.y07_ime_actions:
            from native_y07_rotated_ime import run_y07_rotated_ime
            def system_key(x,y):
                assert shell('cat '+q(WORK+'/browser-session'))==current['session']
                assert shell('cat '+q(WORK+'/input-enabled'))=='0'
                info=json.loads(shell(q(remote+'/touch-injector')+' '+q(touch_device)+' info'))
                assert info['active_contacts']==0,'Do not overlap physical system-keyboard input'
                raw=raw_point(x,y,568,1210,180,(0,568,0,1210))
                status=shell(q(remote+'/touch-injector')+' '+q(touch_device)+' tap '+' '.join(map(str,raw))+'; echo INPUT_STATUS:$?')
                assert status=='INPUT_STATUS:0',status
                time.sleep(.3)
            run_y07_rotated_ime(mode,receipt['test_url'],read_page,lambda point:inject('tap',point),system_key,
                primary_capture,shell,WORK,current['session'],w,h,toolbar,args.output,args.y07_ime_language_reference,
                row)
            (args.output/(label+'-ime-chromium.log')).write_text(shell('cat '+q(WORK+'/chromium.log')))
        if args.dialog_actions:
            from native_dialog_checks import run_dialog_checks
            def raw_inject(command):
                assert re.fullmatch(r'tap \d+ \d+',command),command
                shell(f'{q(remote+"/touch-injector")} {q(touch_device)} '+command);time.sleep(.15)
            run_dialog_checks('http://127.0.0.1:19381',shell,raw_inject,WORK,current['session'],
                row,lambda name:capture(label+'-'+name),panel={
                    'width':w,'height':h,'toolbar':toolbar,'tap':lambda x,y:inject('tap',(x,y))})
        if args.tab_departure_actions:
            from native_tab_departure_checks import run_tab_departure_checks
            run_tab_departure_checks('http://127.0.0.1:19381',shell,None,WORK,row,
                lambda name:capture(label+'-'+name),panel={
                    'width':w,'height':h,'toolbar':toolbar,'tap':lambda x,y:inject('tap',(x,y))},
                pending_home=mode=='rotate270')
            if mode!='rotate270':
                target=next(item for item in get_json('http://127.0.0.1:19381/json/list') if item['type']=='page')
                client=Client(target['webSocketDebuggerUrl'])
                try:client.call('Page.navigate',{'url':receipt['test_url']})
                finally:client.close()
                deadline=time.monotonic()+10
                while time.monotonic()<deadline:
                    page=read_page()
                    if page and page.get('result') and page['url']==receipt['test_url']:break
                    time.sleep(.1)
                assert page and page.get('result') and page['url']==receipt['test_url'],'Return to owned geometry fixture failed'
                row['tab_departure_returned_to_fixture']=True
        if args.webcodecs_controls:
            from native_webcodecs_controls import run_checks
            run_checks('http://127.0.0.1:19381',receipt['test_url'],shell,RUNTIME,WORK,current,
                args.output,row,remote+'/proc-fds')
        elif args.display_power_actions:
            from native_display_power import run_checks
            run_checks('http://127.0.0.1:19381',receipt['test_url'],shell,RUNTIME,WORK,current,
                args.output,row,remote+'/display-key',frame_stats,stopped)
        elif args.input_resync_actions:
            from native_input_resync import run_checks
            run_checks('http://127.0.0.1:19381',receipt['test_url'],shell,RUNTIME,WORK,current,
                inject,capture,row,remote+'/touch-overrun')
        elif args.host_scene_actions:
            from native_y02_scene_checks import run_checks
            def system_drag(start,end):
                assert args.device_profile=='y02' and current['mode']=='native' and touch_device=='/dev/input/by-path/sitronix_ts_spi'
                info=json.loads(shell(q(remote+'/touch-injector')+' '+q(touch_device)+' info'))
                assert tuple(info[k] for k in ('x_min','x_max','y_min','y_max','slots','active_contacts'))==(0,279,0,935,2,0)
                numbers=[v for p in (start,end) for v in raw_point(*p,936,280,270,(0,279,0,935))]+[12,500]
                shell(q(remote+'/touch-injector')+' '+q(touch_device)+' drag '+' '.join(map(str,numbers)))
            run_checks(shell,WORK,current,read_page,inject,system_drag,capture,row)
        elif args.media_actions:
            from native_rotated_media_checks import run_rotated_media_checks
            def active_media_home(url,record):
                from native_active_media_home import run_active_media_home
                target=next(page for page in get_json('http://127.0.0.1:19381/json/list') if page['type']=='page')
                client=Client(target['webSocketDebuggerUrl'])
                def observe():
                    value=client.call('Runtime.evaluate',{'expression':'({url:location.href,state:window.mediaResult()})','returnByValue':True})['result']['value']
                    assert value['url']==url,'Media navigated before Home'
                    return value['state']
                try:run_active_media_home(shell,WORK,RUNTIME,current,home,observe,record)
                finally:client.close()
            run_rotated_media_checks(args.serial,'http://127.0.0.1:19381',receipt['test_url'],args.gpu_actions,
                shell,RUNTIME,WORK,current,inject,capture,args.output,args.fixture_directory,row,
                device_probe=remote+'/proc-fds' if fd_probe else None,
                volume_trial=y07_volume_trial if args.y07_volume_actions else None,remote_sender=remote_sender,
                remote_send=args.remote_send_actions,active_home=active_media_home if args.media_home_actions else None)
        if args.stats_iterator_kind:
            from native_rtc_stats_iterator_checks import run_checks
            run_checks('http://127.0.0.1:19381',args.stats_iterator_kind,shell,RUNTIME,WORK,current,
                inject,args.output,row)
        if args.hevc_mse_actions:
            from native_rotated_media_checks import run_rotated_media_checks
            run_rotated_media_checks(args.serial,'http://127.0.0.1:19381',receipt['test_url'],args.gpu_actions,
                shell,RUNTIME,WORK,current,inject,capture,args.output,args.fixture_directory,row,
                device_probe=remote+'/proc-fds',hevc_mse=True)
        if args.chrome_actions:
            from native_rotated_chrome_checks import run_rotated_chrome_checks,run_landscape_chrome_checks
            check_chrome=run_rotated_chrome_checks if w<h else run_landscape_chrome_checks
            check_chrome(read_page,inject,capture,shell,WORK,current,row,args.output)
        # Long benchmark strokes can finish a snap before reversal begins.
        # UI acceptance also needs the bounded rapid-interruption workload.
        if args.overflow_motion_actions or args.chrome_actions:
            from native_overflow_checks import run_overflow_checks
            run_overflow_checks(read_page,inject,capture,shell,WORK,current,args.output,row)
        if args.menu_performance_actions and mode in ('native','rotate90'):
            from native_menu_performance_checks import run_menu_performance_checks
            run_menu_performance_checks('http://127.0.0.1:19381',read_page,inject,capture,frame_stats,
                shell,RUNTIME,WORK,current,args.output,row,miniapp,birth,args.gpu_actions,
                frame_trace=frame_trace if args.menu_frame_trace else None)
        if args.performance_actions and (mode==args.performance_layout or args.performance_layout=='both' and mode in ('native','rotate90')):
            if physical_scroll:
                from native_physical_scroll import prepare_physical_scroll
                row['physical_scroll_setup']=prepare_physical_scroll(inject,shell,WORK,current)
            from native_performance_checks import run_performance_checks
            observations=performance_observation_directory(args.output,mode,phase)
            target=next(page for page in get_json('http://127.0.0.1:19381/json/list') if page['type']=='page')
            client=Client(target['webSocketDebuggerUrl'])
            try:
                for round_number in range(args.performance_rounds):
                    if soak:
                        from native_stability_checks import between_window_activity
                        activity=between_window_activity(read_page,inject,receipt['test_url'],toolbar)
                        row.setdefault('stability_activity',[]).append(dict(round=round_number,**activity))
                    assert client.call('Runtime.evaluate',{'expression':'window.prepareRotatedBenchmark()','returnByValue':True})['result']['value'] is True
                    pipeline=None
                    try:
                        pipeline=performance_pipeline(args,frame_trace,observations/('pipeline-'+str(round_number)+'.pftrace'))
                        stacks=None
                        if stack_probe:
                            from native_thread_stacks import ThreadStacks
                            stacks=ThreadStacks(args.serial,shell,RUNTIME,WORK,current['session'],remote,
                                evidence['stack_probe']['binary_sha256'],remote+'/proc-maps',args.performance_stack_engine,
                                stack_engine_sha,observations/('native-stacks-'+str(round_number)+'.json'),libc=args.performance_stack_libc)
                        run_performance_checks('http://127.0.0.1:19381',shell,RUNTIME,frame_stats,row,round_number,
                            miniapp,birth,args.gpu_actions,args.serial,args.performance_sampling,observations,
                            trace_control=pipeline or (frame_trace if args.performance_trace else None),expected_size=(w,h-toolbar),
                            duration_ms=args.performance_duration*1000,heavy=args.performance_heavy,webgl=args.performance_webgl,
                            physical_inject=inject if physical_scroll else None,
                            mapping_probe=(remote+'/proc-maps',evidence['map_probe']['binary_sha256']) if map_probe else None,
                            stack_sampler=stacks,process_sampler=remote+'/proc-resources' if resource_probe else None)
                    finally:
                        if pipeline:
                            pipeline.close()
                            if pipeline.receipt:
                                row['performance_checks'][-1]['chromium_pipeline_trace']={
                                    **pipeline.receipt,'file':observations.name+'/'+pipeline.receipt['file']}
                    trial=row['performance_checks'][-1]
                    if trial.get('mali_scope_observation_file'):
                        trial['mali_scope_observation_file']=observations.name+'/'+trial['mali_scope_observation_file']
                    if trial.get('native_stacks'):
                        trial['native_stacks']['file']=observations.name+'/'+trial['native_stacks']['file']
                    result=trial['result']
                    if args.performance_webgl:
                        sample=trial['webgl_pixels'];time.sleep(.25)
                        name=label+'-webgl-final-'+str(round_number);capture(name)
                        image=Image.open(args.output/(name+'.png')).convert('RGB')
                        point=scanout_point(sample['x'],toolbar+sample['y'],w,h,current['rotation'])
                        actual=image.getpixel(point);error=max(abs(a-b) for a,b in zip(actual,sample['expected'][:3]))
                        trial['webgl_scanout']={'point':point,'pixel':actual,'expected':sample['expected'][:3],'error':error}
                        assert error<=8,'WebGL output and retained scanout disagree'
                    if args.performance_heavy:
                        photos=trial['physical_scroll']['probe']['photoSamples'] if physical_scroll else result['photoSamples']
                        assert abs(result['dpr']-1)<.001 and photos,'No valid dense image pixel oracle'
                        time.sleep(.25)  # Observe the stopped, fully presented page, not an in-flight source.
                        name=label+'-dense-final-'+str(round_number);capture(name)
                        image=Image.open(args.output/(name+'.png')).convert('RGB');pixels=[]
                        for sample in photos:
                            point=scanout_point(round(sample['x']),round(sample['y']+toolbar),w,h,current['rotation'])
                            actual=image.getpixel(point);error=max(abs(a-b) for a,b in zip(actual,sample['rgb']))
                            pixels.append({'point':point,'expected':sample['rgb'],'actual':actual,'error':error})
                        row['performance_checks'][-1]['final_image_pixels']=pixels
                        assert max(pixel['error'] for pixel in pixels)<=8,'Dense final frame contains mismatched/unpainted image tiles'
                    assert client.call('Runtime.evaluate',{'expression':'window.finishRotatedBenchmark()','returnByValue':True})['result']['value'] is True
                    if soak:
                        from native_stability_checks import sample_stability_resources
                        time.sleep(.5)
                        released=sample_stability_resources(shell,RUNTIME,
                            lambda pid,birth,exe:snapshot_fds(shell,remote+'/proc-fds',pid,birth,exe))
                        row.setdefault('stability_released',[]).append({'round':round_number,'resources':released})
                        print(json.dumps({'soak_round':round_number+1,'mode':mode,'released_pss_swap_pss_kb':released['pss_kb']+released['swap_pss_kb'],
                            'available_kb':released['system']['MemAvailable'],
                            'kms_commit_fps':trial['presentation']['kms_commit_fps'],
                            'interval_p95_ms':trial['presentation']['interval_p95_ms']}),flush=True)
                if soak:
                    from native_stability_checks import summarize_stability
                    row['stability_summary']=summarize_stability(row['performance_checks'],row['stability_released'])
            finally:client.close()
            capture(label+'-after-benchmark')
            if args.performance_shader_restart:
                row['shader_cache_after']=snapshot(shell,WORK,current['session'],1)
                (args.output/(label+'-after-chromium.log')).write_text(shell('cat '+q(WORK+'/chromium.log')))
        if args.capture_frame_actions:
            from native_capture_frame_checks import run_capture_frame_checks
            target=next(row for row in get_json('http://127.0.0.1:19381/json/list') if row['type']=='page')
            client=Client(target['webSocketDebuggerUrl'])
            offset=len(shell('cat '+q(WORK+'/chromium.log')))
            try:client.call('Page.navigate',{'url':'http://127.0.0.1:49153/capture-frame.html'})
            finally:client.close()
            run_capture_frame_checks('http://127.0.0.1:19381',shell,None,WORK,row,
                panel={'toolbar':toolbar,'tap':lambda x,y:inject('tap',(x,y))},log_offset=offset,pending_stop='rotation')
            (args.output/(label+'-capture-chromium.log')).write_text(shell('cat '+q(WORK+'/chromium.log')))
        if args.system_av_actions:
            from native_stock_capture_checks import run_checks,validate_raw_command
            from native_process_sample import sample_processes
            system_open=False
            row['system_av_resources']=[]
            def av_inject(command):
                nonlocal system_open
                assert shell('pidof miniapp')==miniapp and shell(f"awk '{{print $22}}' /proc/{miniapp}/stat")==birth
                assert shell('cat '+q(WORK+'/browser-session'))==current['session']
                kind=validate_raw_command(command,capture_profile,system_close=system_open)
                closing=kind=='system-close'
                assert closing or shell('cat '+q(WORK+'/input-enabled'))=='1', 'Host has not admitted this AV operation'
                assert json.loads(shell(q(remote+'/touch-injector')+' '+q(touch_device)+' info'))['active_contacts']==0
                if not closing:
                    resources=sample_processes(shell,RUNTIME)
                    row['system_av_resources'].append(resources)
                    assert resources['system']['MemAvailable']>=80*1024, 'Insufficient capture headroom'
                    assert resources['pss_kb']+resources['swap_pss_kb']<=640*1024, 'Capture group exceeds640MiB'
                parts=command.split()
                shell(q(remote+'/touch-injector')+' '+q(touch_device)+' '+' '.join(map(q,parts)))
                if kind=='system-open':system_open=True
                if closing:system_open=False
                time.sleep(.3)
            def av_gpu_scope():
                from native_browser_pm_transport import check_processes
                assert shell('cat '+q(WORK+'/gpu-profile'))=='gpu'
                row['system_av_core_retained']=check_processes(shell,RUNTIME,row['gpu_evidence']['scope'])
                row['system_av_kms_after']=frame_stats()
                before,after=row['system_av_kms_before'],row['system_av_kms_after']
                assert after['commits']>before['commits'] and after['last_ns']>before['sampled_ns'], 'GPU UI stopped presenting during capture'
                assert after['clock_errors']==0 and after['sampled_ns']>before['sampled_ns']
                row['system_av_gpu_scope']=json.loads(subprocess.check_output([sys.executable,
                    str(Path(__file__).with_name('collect_gpu_scope.py')),'--serial',args.serial,'--runtime',RUNTIME,
                    '--scope','scoped','--map-probe',remote+'/proc-maps','--map-probe-sha256',evidence['map_probe']['binary_sha256'],
                    '--observation-file',str(args.output/'system-av-final-scope.json')],text=True,timeout=45))
            row['system_av_kms_before']=frame_stats()
            run_checks('http://127.0.0.1:19381',shell,av_inject,WORK,RUNTIME,current['session'],row,capture_profile,before_home=av_gpu_scope)
            assert not system_open, 'Control center was not restored'
    def database(query):
        assert stopped(),'Do not query an exclusively locked live Chromium database'
        output=shell(f'sqlite3 -readonly -csv {q(WORK+"/chromium/browser.sqlite3")} {q(query)}')
        assert not output.startswith('Error:'),output
        return list(csv.reader(io.StringIO(output)))
    def live_tabs():
        w,h=current['width'],current['height']
        point=(w/2,59) if w<h else (760,22)
        inject('tap',point)
        text=shell(f'cat {q(WORK+"/chromium.log")}')
        matches=re.findall(r'Pen tabs positioned count=(\d+) active=(\d+)',text)
        assert matches,'No native Tabs positioning receipt'
        tabs=tuple(map(int,matches[-1]))
        inject('tap',point)
        return tabs
    def open_startup():
        assert current['mode']=='native'
        inject('tap',(920,22));inject('tap',(853,195));inject('tap',(480,220))
    def begin_home_edit():
        open_startup();inject('tap',(480,220))
        deadline=time.monotonic()+6;request=None
        while time.monotonic()<deadline:
            raw=shell(f'cat {q(WORK+"/keyboard/requests/current.json")} 2>/dev/null || true')
            if raw:
                request=json.loads(raw)
                if request.get('kind')=='home_url':break
            time.sleep(.1)
        assert request and request['kind']=='home_url' and request['session']==current['session'],request
        assert request['inputType']=='EnUSPreferred','URL editor must use Latin-preferred keyboard, not voice/text preference'
        assert re.fullmatch(r'[a-zA-Z0-9_-]+',request['id'])
        # A protocol peer models a user response only after the UI has opened;
        # do not race a not-yet-presented system keyboard with a terminal reply.
        time.sleep(1)
        keyboard=remote+'/home-keyboard.png'
        shell(f'miniapp_cli capture {q(keyboard)}')
        adb('pull',keyboard,args.output/'home-keyboard.png')
        evidence['home_keyboard_request']={key:request[key] for key in ('id','session','kind','inputType')}
        return request
    def confirm_home():
        request=begin_home_edit()
        # Native framework keyboard in the original system direction. These
        # are physical evdev taps, never CDP editing or a file response.
        inject('tap',(48,112));inject('tap',(896,226))
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            text=shell(f'cat {q(WORK+"/chromium.log")}')
            confirmed=('Pen keyboard verified id='+request['id']) in text and 'key=home_url' in text
            permission=shell(f'cat {q(WORK+"/input-enabled")}')
            if confirmed and permission=='1':break
            time.sleep(.1)
        expected=request['text']+'q'
        verified=re.search(r'Pen keyboard verified id='+re.escape(request['id'])+r'.*terminal=1 units=(\d+)',text)
        evidence['physical_home_confirm']={'request_id':request['id'],'confirmed':confirmed,
            'permission':permission,'expected_home':expected,'verified_units':int(verified.group(1)) if verified else None}
        assert confirmed and permission=='1',(confirmed,permission)
        assert verified and int(verified.group(1))==len(expected),'Q must change the actual native text, not merely confirm unchanged input'
        (args.output/'home-confirm-chromium.log').write_text(text)
        inject('tap',(920,22))
    def prepare_session():
        # Set Home through the real native editor, with an explicit test peer
        # supplying its terminal mailbox reply. This is not IME acceptance.
        request=begin_home_edit()
        response=args.output/'home-response.json'
        response.write_text(json.dumps({'session':current['session'],'sequence':1,'text':receipt['test_url']}))
        pending=WORK+'/keyboard/responses/'+request['id']+'.ok.pending'
        adb('push',response,pending);shell(f'chmod 600 {q(pending)}')
        shell(f'mv {q(pending)} {q(pending.removesuffix(".pending"))}')
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            text=shell(f'cat {q(WORK+"/chromium.log")}')
            confirmed=('Pen keyboard verified id='+request['id']) in text and 'key=home_url' in text
            permission=shell(f'cat {q(WORK+"/input-enabled")}')
            if confirmed and permission=='1':break
            time.sleep(.1)
        assert confirmed and permission=='1',(confirmed,permission)
        inject('tap',(920,22))
        open_startup();inject('drag',(480,244),(480,188));inject('tap',(920,234))
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            text=shell(f'cat {q(WORK+"/chromium.log")}')
            changed='key=restore_tabs' in text
            if changed:break
            time.sleep(.1)
        assert changed,'No native restore-tabs preference receipt'
        inject('tap',(920,22));inject('tap',(760,22));inject('tap',(840,22))
        tabs=live_tabs()
        assert tabs[0]==2 and tabs[1]>1,tabs
        evidence['session_before']=tabs
        evidence['session_fixture']='Native UI plus native editor terminal peer; no direct DB writes, not system IME acceptance'
    def rotate(mode):
        w,h=current['width'],current['height'];toolbar=current['toolbar']
        menu=(w*.9,59) if w<h else (w-40,22)
        inject('tap',menu)
        inject('drag',(w*.88,toolbar+(h-toolbar)*.4),(w*.5,toolbar+(h-toolbar)*.4))
        columns=2 if w<h else 3;rows=6//columns
        inject('tap',(w/3+(w*2/3)/columns/2,toolbar+(h-toolbar-20)/rows/2))
        capture('rotation-menu-from-'+current['mode'])
        index=list(expected).index(mode)
        point,scroll=rotation_option_point(index,w,h,toolbar)
        if scroll:
            inject('drag',(w/2,toolbar+145),(w/2,toolbar+89))
        old=current['session']
        trigger_began=time.monotonic()
        inject('tap',point)
        trigger=('native_rotation',trigger_began,time.monotonic())
        ready=wait_ready(mode,old,trigger)
        if args.capture_frame_actions:
            from native_capture_frame_checks import capture_sources_idle
            assert capture_sources_idle(shell),'Rotation restart retained physical capture'
            evidence['modes'][-1]['capture_restart']={'next_mode':mode,'previous_session':old,
                'next_session':current['session'],'sources_idle_after_restart':True}
        return ready
    try:
        if args.capture_frame_actions or args.system_av_actions:
            from native_capture_audio_checks import owned_mic_route
            from native_capture_camera_checks import owned_camera_format
            profile=capture_profile if args.system_av_actions else None
            candidate=owned_mic_route(shell,evidence,profile);candidate.__enter__();mic_route=candidate
            candidate=owned_camera_format(shell,evidence,profile);candidate.__enter__();camera_format=candidate
        if args.media_actions:
            if args.remote_send_actions:
                evidence['media_source']={'kind':'generated-canvas-and-oscillator','video':[640,480,15],
                    'ordinal_bits':16,'capture_devices_used':False,'unused_legacy_file':'test-720p30.mp4'}
            else:
                from native_cpu_vpu_checks import describe_cpu_vpu_fixture
                evidence['media_source']=describe_cpu_vpu_fixture(args.fixture_directory)
        if args.fixture_directory and not (args.y07_ime_actions or y07_loopback or chrome_loopback or args.stock_gpu_owner or native_owned or args.capture_frame_actions or media_loopback or args.host_scene_actions):
            from native_media_checks import start_fixture_server
            files=('rotation-seat.html','rotation-webgl.js')
            if args.media_actions:files+=(('remote-rtc-seat.html' if args.remote_media_host else 'media-seat.html'),'test-720p30.mp4')
            if args.hevc_mse_actions:files+=('mse-seat.html','mse-720.mp4','mse-360.mp4')
            if args.dialog_actions or args.tab_departure_actions:files+=('dialog-seat.html',)
            if args.performance_actions:files+=(('native-webgl-performance.html',) if args.performance_webgl else ('compare-scroll.html',))
            signaling=None
            if args.remote_media_host:
                from native_remote_rtc import RTCSignaling,HostRTCSender,HostRTCReceiver
                signaling=RTCSignaling()
                remote_sender=(HostRTCReceiver if args.remote_send_actions else HostRTCSender)(receipt['test_url'],signaling,args.output,args.remote_media_host)
            fixture_server,fixture_thread=start_fixture_server(args.fixture_directory,receipt['test_url'],files,signaling=signaling)
            if remote_sender:remote_sender.start()
        shell(f'mkdir -m 700 {q(remote)}')
        if stack_probe:
            adb('push',stack_probe,remote+'/thread-stacks')
            shell('chmod 700 '+q(remote+'/thread-stacks'))
            assert shell('sha256sum '+q(remote+'/thread-stacks')).split()[0]==evidence['stack_probe']['binary_sha256']
        if map_probe:
            adb('push',map_probe,remote+'/proc-maps')
            shell('chmod 700 '+q(remote+'/proc-maps'))
            assert shell('sha256sum '+q(remote+'/proc-maps')).split()[0]==evidence['map_probe']['binary_sha256']
        if resource_probe:
            adb('push',resource_probe,remote+'/proc-resources')
            shell('chmod 700 '+q(remote+'/proc-resources'))
            assert shell('sha256sum '+q(remote+'/proc-resources')).split()[0]==evidence['resource_probe']['binary_sha256']
        if fd_probe:
            adb('push',fd_probe,remote+'/proc-fds')
            shell('chmod 700 '+q(remote+'/proc-fds'))
            assert shell('sha256sum '+q(remote+'/proc-fds')).split()[0]==evidence['fd_probe']['binary_sha256']
        if y07_loopback or chrome_loopback or args.stock_gpu_owner or native_owned or args.capture_frame_actions or media_loopback or args.host_scene_actions:
            from device_privacy_fixture import DevicePrivacyFixture
            files=('rotation-seat.html','rotation-webgl.js',
                'native-webgl-performance.html' if args.performance_webgl else 'compare-scroll.html')
            if args.capture_frame_actions:files=('rotation-seat.html','rotation-webgl.js','capture-frame.html')
            if args.display_power_actions or args.input_resync_actions or args.host_scene_actions:files=('rotation-seat.html','rotation-webgl.js')
            if (args.stock_gpu_owner or native_owned) and not args.performance_actions:files=('rotation-seat.html','rotation-webgl.js')
            if args.system_av_actions:files=('rotation-seat.html','rotation-webgl.js','capture-av.html','capture-encode.js')
            if args.gpu_process_loss_actions:files+=('gpu-recovery.html',)
            if args.gpu_frame_integrity_actions:files+=('gpu-frame-integrity.html',)
            if args.gpu_kernel_reset_actions or args.gpu_fault_actions or args.browser_pm_mode:files+=('gpu-kernel-reset.html',)
            if args.stats_iterator_kind:files=('rotation-seat.html','rotation-webgl.js','rtc-stats-seat.html','rtc-stats-iterator.js')
            if media_loopback:files=media_loopback
            device_fixture=DevicePrivacyFixture(args.serial,adb,shell,args.fixture_directory,remote,args.output,
                files,deadline_seconds=1800 if soak else 600,**({'host_forward':True} if media_loopback else {}))
            evidence['device_fixture']=device_fixture.start()
        if args.y07_ime_actions:
            from device_privacy_fixture import DevicePrivacyFixture
            device_fixture=DevicePrivacyFixture(args.serial,adb,shell,args.fixture_directory,remote,args.output,
                ('rotation-seat.html','rotation-webgl.js'))
            evidence['device_fixture']=device_fixture.start()
            source=PROJECT/'tools/diagnostics/pen_primary_snapshot.c';primary=args.output/'primary-snapshot'
            subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/wpe-build/sdk/debian12-arm64',
                '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror',
                '-I/srv/wpe-build/sdk/debian12-arm64/usr/include/libdrm',str(source),'-ldrm','-o',str(primary)],check=True,timeout=60)
            subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(primary)],check=True,timeout=30)
            evidence['primary_helper']={'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                'binary_sha256':hashlib.sha256(primary.read_bytes()).hexdigest()}
            adb('push',primary,remote+'/primary-snapshot');shell('chmod 700 '+q(remote+'/primary-snapshot'))
        adb('push',args.archive,remote+'/test.amr')
        # The framework can complete installation after the CLI times out.
        # This fresh test app is already owned; cleanup must uninstall it even
        # when no successful install response reaches the host.
        installed=True
        assert '"ret": 0' in shell(f'miniapp_cli install {q(remote+"/test.amr")}',timeout=180)
        evidence['install_response_confirmed']=True
        assert not any('tcp:19381' in line for line in adb('forward','--list').splitlines())
        if args.browser_pm_mode:
            from native_browser_pm_transport import ensure_forward
            evidence['browser_pm_initial_transport']=ensure_forward(adb,args.serial)
        else:adb('forward','tcp:19381','tcp:9222')
        forwarded=True
        injector=args.output/'touch-injector'
        subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/wpe-build/sdk/debian12-arm64',
            '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror',str(PROJECT/'tools/diagnostics/evdev_touch_injector.c'),'-o',str(injector)],check=True)
        adb('push',injector,remote+'/touch-injector')
        adb('push',capture_tool,remote+'/capture')
        assert shell('sha256sum '+q(remote+'/capture')).split()[0]==capture_tool_evidence['sha256'],'Capture helper transport changed'
        shell(f'chmod 755 {q(remote+"/touch-injector")} {q(remote+"/capture")}')
        if args.gpu_kernel_reset_actions:
            adb('push',args.kernel_reset_tool,remote+'/gpu-reset-control')
            shell('chmod 700 '+q(remote+'/gpu-reset-control'))
            assert shell('sha256sum '+q(remote+'/gpu-reset-control')).split()[0]==kernel_reset_tool['binary_sha256']
        if args.gpu_fault_actions:
            adb('push',args.kernel_fault_tool,remote+'/gpu-fault-control')
            shell('chmod 700 '+q(remote+'/gpu-fault-control'))
            assert shell('sha256sum '+q(remote+'/gpu-fault-control')).split()[0]==fault_tool['binary_sha256']
        if args.gpu_process_loss_actions:
            source=PROJECT/'tools/diagnostics/pen_renderer_watch.c';binary=args.output/'renderer-watch'
            source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
            subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/wpe-build/sdk/debian12-arm64',
                '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror','-I'+str(PROJECT/'chromium/shared'),
                str(source),'-o',str(binary)],check=True,timeout=60)
            assert hashlib.sha256(source.read_bytes()).hexdigest()==source_hash
            subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(binary)],check=True,timeout=30)
            digest=hashlib.sha256(binary.read_bytes()).hexdigest()
            evidence['renderer_observer_tool']=dict(source_sha256=source_hash,binary_sha256=digest,
                wire_sha256=hashlib.sha256((PROJECT/'chromium/shared/pen-renderer-state.h').read_bytes()).hexdigest())
            adb('push',binary,remote+'/renderer-watch');shell('chmod 700 '+q(remote+'/renderer-watch'))
            assert shell('sha256sum '+q(remote+'/renderer-watch')).split()[0]==digest
        if args.input_resync_actions:
            helper=args.output/'touch-overrun'
            subprocess.run(['clang++-18','--target=aarch64-buildroot-linux-gnu',
                '--gcc-toolchain=/srv/wpe-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1',
                '--sysroot=/srv/wpe-build/sdk/debian12-arm64','-fuse-ld=lld-18','-std=c++20','-O2','-Wall','-Wextra','-Werror',
                str(PROJECT/'tools/diagnostics/pen_touch_overrun.cc'),'-o',str(helper)],check=True,timeout=60)
            subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(helper)],check=True,timeout=30)
            evidence['input_resync_binary_sha256']=hashlib.sha256(helper.read_bytes()).hexdigest()
            adb('push',helper,remote+'/touch-overrun');shell('chmod 700 '+q(remote+'/touch-overrun'))
            assert shell('sha256sum '+q(remote+'/touch-overrun')).split()[0]==evidence['input_resync_binary_sha256']
        if args.display_power_actions or args.stock_gpu_owner or native_owned:
            power_tool=args.output/'display-key'
            subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/wpe-build/sdk/debian12-arm64',
                '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror',
                str(PROJECT/'tools/diagnostics/evdev_wake_key.c'),'-o',str(power_tool)],check=True)
            subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(power_tool)],check=True)
            evidence['power_key_binary_sha256']=hashlib.sha256(power_tool.read_bytes()).hexdigest()
            adb('push',power_tool,remote+'/display-key');shell('chmod 700 '+q(remote+'/display-key'))
            assert shell('sha256sum '+q(remote+'/display-key')).split()[0]==evidence['power_key_binary_sha256']
        if args.native_stock_power_rounds:
            activity_tool=args.output/'input-activity'
            activity_source=PROJECT/'tools/diagnostics/pen_evdev_activity.c'
            command=['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/wpe-build/sdk/debian12-arm64',
                '-fuse-ld=lld-18','-std=c11','-O2','-Wall','-Wextra','-Werror',str(activity_source),'-o',str(activity_tool)]
            subprocess.run(command,check=True)
            subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(activity_tool)],check=True)
            evidence['input_activity_helper']={'source_sha256':hashlib.sha256(activity_source.read_bytes()).hexdigest(),
                'binary_sha256':hashlib.sha256(activity_tool.read_bytes()).hexdigest(),'command':command}
            adb('push',activity_tool,remote+'/input-activity');shell('chmod 700 '+q(remote+'/input-activity'))
            assert shell('sha256sum '+q(remote+'/input-activity')).split()[0]==evidence['input_activity_helper']['binary_sha256']
        if args.y07_ime_actions:
            touch=json.loads(shell(q(remote+'/touch-injector')+' '+q(touch_device)+' info'))
            assert tuple(touch[key] for key in ('x_min','x_max','y_min','y_max','slots','active_contacts'))==(0,568,0,1210,5,0)
            evidence['touch']=touch
        shell('miniapp_cli start '+home+' index')
        shell(f'miniapp_cli start {APP} index');assert stopped(),'Launcher auto-started browser'
        if args.chrome_actions or args.tab_departure_actions or args.menu_performance_actions or args.shader_cache_actions:
            helper=args.output/'rotation-chrome-fixture';sdk=Path('/srv/wpe-build/sdk/debian12-arm64')
            subprocess.run(['clang++-18','--target=aarch64-buildroot-linux-gnu',
                '--gcc-toolchain=/srv/wpe-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1','--sysroot='+str(sdk),
                '-fuse-ld=lld-18','-std=c++17','-O2','-Wall','-Wextra','-Werror','-I'+str(PROJECT/'chromium/embedder'),
                '-I'+str(sdk/'usr/include/glib-2.0'),'-I'+str(sdk/'usr/lib/aarch64-linux-gnu/glib-2.0/include'),
                str(PROJECT/'chromium/tests/rotation_chrome_fixture.cc'),str(PROJECT/'chromium/embedder/pen_browser_store.cc'),
                '-lsqlite3','-lglib-2.0','-o',str(helper)],check=True)
            subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(helper)],check=True)
            adb('push',helper,remote+'/rotation-chrome-fixture');shell('chmod 755 '+q(remote+'/rotation-chrome-fixture'))
            shell('mkdir -p '+q(WORK)+'; chmod 700 '+q(WORK))
            seeded=shell('LD_LIBRARY_PATH='+q(RUNTIME+'/lib')+' '+q(remote+'/rotation-chrome-fixture')+' '+q(WORK+'/chromium')+' '+q(receipt['test_url'])+(' departure' if args.tab_departure_actions else ' shader-cache' if args.shader_cache_actions else '')+'; echo SEED_STATUS:$?')
            assert seeded==('SHADER_CACHE_FIXTURE_READY' if args.shader_cache_actions else 'ROTATION_CHROME_FIXTURE_READY')+'\nSEED_STATUS:0',seeded
            evidence['chrome_fixture']={'home_only':True,'initial_tabs':0,'not_home_editor_acceptance':True,'helper_sha256':hashlib.sha256(helper.read_bytes()).hexdigest()}
            if args.shader_cache_actions:evidence['chrome_fixture'].update(home_only=False,profiles=[1,2],not_profile_creation_ui_acceptance=True)
            if args.tab_departure_actions:evidence['chrome_fixture']['home_kind']='tab-departure'
        if args.display_off_start:
            from native_display_power import OffStartControl
            off_start=OffStartControl(lambda command:shell(command,timeout=5),remote+'/display-key',lambda:stopped(timeout=5))
            evidence['off_start']=off_start.record;off_start.start()
        if args.stock_gpu_owner or native_owned:
            evidence['stock_gpu_wake']=wake_stock_trial_display(shell,remote+'/display-key',args.device_profile)
            evidence['stock_gpu_wake']['source_sha256']=hashlib.sha256((PROJECT/'tools/diagnostics/evdev_wake_key.c').read_bytes()).hexdigest()
            evidence['stock_gpu_wake']['binary_sha256']=evidence['power_key_binary_sha256']
        trigger_began=time.monotonic()
        shell(f'miniapp_cli start {APP} frame')
        ready=wait_ready('native',trigger=('cli_frame',trigger_began,time.monotonic()))
        if off_start:assert off_start.finish()['completed'],off_start.record
        if args.session_actions:prepare_session()
        if args.home_confirm_actions:confirm_home()
        check('native',ready)
        if args.gpu_process_loss_actions or args.gpu_kernel_reset_actions or args.gpu_fault_actions or args.browser_pm_mode:
            loss_scope_index=0
            def loss_scope(mode):
                nonlocal loss_scope_index
                loss_scope_index+=1
                observation=['--observation-file',str(args.output/('pm-scope-'+str(loss_scope_index)+'.json'))] if args.browser_pm_mode else []
                return json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                    '--serial',args.serial,'--runtime',RUNTIME,'--scope',mode,
                    '--map-probe',remote+'/proc-maps','--map-probe-sha256',evidence['map_probe']['binary_sha256'],*observation],
                    stdin=subprocess.DEVNULL,text=True,timeout=45))
            def loss_inject(command):
                assert shell('pidof miniapp')==miniapp and shell(f"awk '{{print $22}}' /proc/{miniapp}/stat")==birth
                assert shell('cat '+q(WORK+'/browser-session'))==current['session'] and shell('cat '+q(WORK+'/input-enabled'))=='1'
                parts=command.split()
                assert parts[0] in ('tap','drag') and len(parts)==(3 if parts[0]=='tap' else 7)
                assert all(value.isdecimal() for value in parts[1:])
                assert json.loads(shell(q(remote+'/touch-injector')+' '+q(touch_device)+' info'))['active_contacts']==0
                shell(q(remote+'/touch-injector')+' '+q(touch_device)+' '+' '.join(map(q,parts)))
                time.sleep(.3)
            if args.browser_pm_mode:
                run_native_stock_browser_pm('http://127.0.0.1:19381',shell,loss_inject,current,evidence,capture,
                    loss_scope,module_guard,args.serial,args.output,args.browser_pm_mode,adb)
                assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value
                    for name,value in evidence['browser_pm_inputs'].items()), 'Browser PM observer changed'
                assert hashlib.sha256((args.fixture_directory/'gpu-kernel-reset.html').read_bytes()).hexdigest()==evidence['browser_pm_fixture_sha256']
            elif args.gpu_fault_actions:
                from native_gpu_fault_checks import run_fault_checks
                run_fault_checks('http://127.0.0.1:19381',shell,loss_inject,current,evidence,capture,
                    loss_scope,module_guard,args.serial,remote+'/gpu-fault-control',args.output,owned_stop,stopped)
                assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value
                    for name,value in evidence['gpu_fault_inputs'].items()),'GPU fault inputs changed'
                assert hashlib.sha256((args.fixture_directory/'gpu-kernel-reset.html').read_bytes()).hexdigest()==evidence['gpu_fault_fixture_sha256']
            elif args.gpu_kernel_reset_actions:
                run_native_stock_kernel_reset('http://127.0.0.1:19381',shell,loss_inject,current,evidence,capture,
                    loss_scope,module_guard,args.serial,remote+'/gpu-reset-control',args.output)
                assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value
                    for name,value in evidence['kernel_reset_inputs'].items()),'Kernel-reset inputs changed'
                assert hashlib.sha256((args.fixture_directory/'gpu-kernel-reset.html').read_bytes()).hexdigest()==evidence['kernel_reset_fixture_sha256']
            else:
                run_native_stock_gpu_loss('http://127.0.0.1:19381',shell,loss_inject,current,evidence,capture,loss_scope,
                    module_guard,args.serial,remote+'/renderer-watch',remote,args.output,adb)
        if args.gpu_process_loss_actions:
            assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value
                for name,value in evidence['gpu_process_loss_inputs'].items()), 'Process-loss checker changed during trial'
            assert hashlib.sha256((args.fixture_directory/'gpu-recovery.html').read_bytes()).hexdigest()==evidence['gpu_process_loss_fixture_sha256']
        if native_lifecycle:
            from native_stock_lifecycle import run_checks
            activity=None
            if args.native_stock_power_rounds:
                from native_input_activity import ActivityWindow
                touch_name=shell('e=$(readlink -f '+q(touch_device)+'); cat /sys/class/input/${e##*/}/device/name')
                def activity(row):
                    held=json.loads(shell(q(remote+'/touch-injector')+' '+q(touch_device)+' info'))
                    assert held['active_contacts']==0,'Do not overlap a held physical touch with the power trial'
                    row['initial_active_contacts']=0
                    return ActivityWindow(args.serial,remote+'/input-activity',touch_device,touch_name,args.output,row)
            run_checks(shell,WORK,current,evidence,guard=module_guard,tool=remote+'/display-key',
                profile=args.device_profile,home=home,wait_ready=wait_ready,check=check,output=args.output,
                power_rounds=args.native_stock_power_rounds,home_rounds=args.native_stock_home_rounds,activity=activity)
            assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value
                for name,value in evidence['native_stock_lifecycle_inputs'].items()), 'Lifecycle observer changed during trial'
            evidence['native_stock_lifecycle_inputs_unchanged']=True
        if args.performance_shader_restart:
            from native_shader_cache_checks import validate_shader_restart
            from native_y07_ime_home_checks import orderly_home_receipt
            initial=evidence['modes'][0]
            record={'requested':True,'initial_session':initial['session'],'trigger':'programmatic_home_app_switch'}
            evidence['shader_restart']=record
            shell('miniapp_cli start '+home+' index')
            deadline=time.monotonic()+15
            while not stopped() and time.monotonic()<deadline:time.sleep(.1)
            assert stopped(),'Shader restart Home did not stop the initial Browser'
            text=shell('cat '+q(WORK+'/chromium.log'))
            (args.output/'initial-home-chromium.log').write_text(text)
            record['home_exit']=orderly_home_receipt(text,initial['session'])
            record['stopped_before_restart']=True
            shell(f'miniapp_cli start {APP} index');assert stopped(),'Shader restart launcher auto-started Browser'
            shell(f'miniapp_cli start {APP} frame')
            ready=wait_ready('native',initial['session'])
            check('native',ready,'warm-restart')
            record['identity']=validate_shader_restart(initial,record['warm'],record['home_exit'])
            record['verified']=True
        if not (args.system_av_actions or args.browser_pm_mode or args.gpu_fault_actions or args.gpu_kernel_reset_actions or args.gpu_process_loss_actions or native_lifecycle or args.media_native_only or args.stats_iterator_kind or args.display_power_actions or args.input_resync_actions or args.host_scene_actions):
            for mode in ('rotate90','rotate180','rotate270'):
                check(mode,rotate(mode))
            if not args.tab_departure_actions:
                rotate('native')
                if native_owned:module_guard.verify_active(current['session'],'native')
        if args.shader_cache_actions:
            from native_shader_cache_checks import run_profile_switches
            run_profile_switches(shell,inject,read_page,WORK,current,receipt['test_url'],evidence)
        expected_sessions=1+args.native_stock_power_rounds+args.native_stock_home_rounds if native_lifecycle else 1 if args.system_av_actions or args.browser_pm_mode or args.gpu_fault_actions or args.gpu_kernel_reset_actions or args.gpu_process_loss_actions or args.media_native_only or args.stats_iterator_kind or args.display_power_actions or args.input_resync_actions or args.host_scene_actions else 4
        assert len({item['session'] for item in evidence['modes']})==expected_sessions
        if args.performance_actions:
            assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value
                for name,value in evidence['performance_probe_inputs'].items()), 'Performance observer changed during trial'
            assert all(hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()==value
                for name,value in evidence['performance_inputs'].items()), 'Performance fixture changed during trial'
            evidence['performance_inputs_unchanged']=True
        if args.gpu_frame_integrity_actions:
            assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value
                for name,value in evidence['gpu_frame_integrity_inputs'].items()), 'Frame integrity observer changed'
            assert hashlib.sha256((args.fixture_directory/'gpu-frame-integrity.html').read_bytes()).hexdigest()==evidence['gpu_frame_integrity_fixture_sha256']
            assert all(len(row.get('gpu_frame_integrity_checks',[]))==1 and row['gpu_frame_integrity_checks'][0]['verified']
                for row in evidence['modes']), 'Missing per-direction coherent-frame evidence'
            evidence['gpu_frame_integrity_inputs_unchanged']=True
        if args.system_av_actions:
            assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value
                for name,value in evidence['system_av_inputs'].items()), 'System AV observer changed'
            assert all(hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()==value
                for name,value in evidence['system_av_fixtures'].items()), 'System AV fixture changed'
            assert evidence['modes'][0]['capture_av']['accepted'] is True
            evidence['system_av_inputs_unchanged']=True
        if args.media_actions:
            assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value
                for name,value in evidence['media_probe_inputs'].items()), 'Media reader changed during trial'
            assert all(hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()==value
                for name,value in evidence['media_fixture_inputs'].items()), 'Media fixture changed during trial'
            evidence['media_inputs_unchanged']=True
        if args.hevc_mse_actions:
            for name,value in evidence['hevc_mse_inputs'].items():
                assert hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value,'HEVC reader changed: '+name
            for name,value in evidence['hevc_mse_fixture_inputs'].items():
                assert hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()==value,'HEVC fixture changed: '+name
            evidence['hevc_mse_inputs_unchanged']=True
        if args.tab_departure_actions:
            for name,value in evidence['tab_departure_probe_inputs'].items():
                assert hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value,'Tab departure reader changed: '+name
            for name,value in evidence['tab_departure_inputs'].items():
                assert hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()==value,'Tab departure fixture changed: '+name
            evidence['tab_departure_inputs_unchanged']=True
        if args.capture_frame_actions:
            assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==expected
                for name,expected in evidence['capture_frame_inputs'].items()),'Capture frame reader changed'
            assert all(hashlib.sha256((args.fixture_directory/name).read_bytes()).hexdigest()==expected
                for name,expected in evidence['capture_frame_fixture_inputs'].items()),'Capture frame fixture changed'
            evidence['capture_frame_inputs_unchanged']=True
        evidence['outcome']='verified-native-stats-iterator-component' if args.stats_iterator_kind else ('verified-native-media-'+('gpu' if args.gpu_actions else 'cpu')) if args.media_native_only else success
        if args.media_home_actions:
            assert len(evidence['modes'])==1 and evidence['modes'][0]['media']['active_home']['verified']
            evidence['outcome']='verified-native-active-media-home-'+('gpu' if args.gpu_actions else 'cpu')
        if args.webcodecs_controls:
            evidence['outcome']='verified-'+('native' if args.media_native_only else 'four-direction')+'-webcodecs-controls-gpu'
        if args.display_power_actions:evidence['outcome']='observed-native-display-power'
        if args.input_resync_actions:evidence['outcome']='verified-native-input-resync-component'
        if args.host_scene_actions:evidence['outcome']='verified-native-y02-host-scene-component'
        if args.gpu_process_loss_actions:evidence['outcome']='verified-native-stock-gpu-process-loss'
        if args.gpu_kernel_reset_actions:evidence['outcome']='verified-native-stock-gpu-kernel-reset'
        if args.browser_pm_mode:evidence['outcome']='verified-native-stock-browser-pm-'+args.browser_pm_mode
        if args.gpu_fault_actions:evidence['outcome']='verified-diagnostic-gpu-fatal-shutdown'
        if native_lifecycle:
            scope='display-home' if args.native_stock_power_rounds and args.native_stock_home_rounds else 'display' if args.native_stock_power_rounds else 'home'
            if args.native_stock_passive_power:scope='passive-display'
            evidence['outcome']='verified-native-stock-gpu-'+scope+'-lifecycle'
        if stock_scope in ('h264','hevc-mse'):
            evidence['outcome']='verified-'+('native' if args.media_native_only else 'four-direction')+'-native-stock-gpu-'+stock_scope
        if stock_scope in ('performance','soak','physical-scroll'):
            evidence['outcome']='verified-native-stock-gpu-'+stock_scope
        if args.gpu_frame_integrity_actions:evidence['outcome']='verified-native-stock-gpu-frame-integrity'
        if args.system_av_actions:evidence['outcome']='verified-native-stock-gpu-system-av'
    except BaseException as error:
        evidence.update(outcome='failed',error=str(error))
        if getattr(error,'pen_fd_observation',None):
            evidence['fd_observation_failure']=error.pen_fd_observation
        if installed and not (args.browser_pm_mode and __import__('native_browser_pm_control').pending(evidence)):
            record_failure_capture(evidence,capture)
        raise
    finally:
        power_error=None
        if off_start:
            try:
                record=off_start.finish()
                assert 'restore_error' not in record,record.get('restore_error')
            except BaseException as error:
                power_error=error;evidence['power_cleanup_error']=str(error)
        # Preserve completed checks even if transport or cleanup subsequently fails.
        (args.output/'trial-progress.json').write_text(json.dumps(
            dict(evidence,cleanup_pending=True,restored=False),indent=2)+'\n')
        remote_error=power_error
        if remote_sender:
            try:
                remote_sender.close()
                evidence['host_receiver_closed' if args.remote_send_actions else 'host_sender_closed']=remote_sender.process is None or remote_sender.process.poll() is not None
            except Exception as error:
                remote_error=error;evidence['host_receiver_cleanup_error' if args.remote_send_actions else 'host_sender_cleanup_error']=str(error)
        if fixture_server:
            fixture_server.shutdown();fixture_server.server_close();fixture_thread.join(timeout=3)
        fixture_error=None
        if args.browser_pm_mode:
            from native_browser_pm_control import pending
            if pending(evidence):
                if forwarded:
                    from native_browser_pm_transport import remove_forward
                    try:evidence['browser_pm_forward_cleanup']=remove_forward(adb,args.serial)
                    except Exception as error:evidence['forward_cleanup_error']=type(error).__name__
                evidence.update(outcome='failed',restored=False,cleanup_deferred=True,
                    cleanup_error='Native browser PM/probe return unproven; no Home, stop, uninstall or module operation')
                (args.output/'receipt.json').write_text(json.dumps(evidence,indent=2)+'\n')
                raise RuntimeError(evidence['cleanup_error'])
        if device_fixture:
            try:
                device_fixture.close();evidence['loopback_fixture_stopped']=True
            except Exception as error:
                fixture_error=error;evidence['loopback_fixture_error']=str(error)
        if args.gpu_fault_actions and fault_cleanup_pending(evidence):
            if forwarded:
                try:adb('forward','--remove','tcp:19381')
                except Exception as error:evidence['forward_cleanup_error']=type(error).__name__
            evidence.update(outcome='failed',restored=False,cleanup_deferred=True,
                cleanup_error='Diagnostic kernel operation or automatic teardown remains unproven; no competing Home/stop/uninstall')
            (args.output/'receipt.json').write_text(json.dumps(evidence,indent=2)+'\n')
            raise RuntimeError(evidence['cleanup_error'])
        database_error=None
        if installed and not getattr(args,'system_av_actions',False):
            for name in ('chromium.log','weston.log'):
                subprocess.run(['adb','-s',args.serial,'pull',WORK+'/'+name,str(args.output/name)],
                    stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
        if getattr(args,'system_av_actions',False) and evidence['outcome']=='verified-native-stock-gpu-system-av':
            try:
                from native_stock_capture_checks import pending_home_check
                from native_browser_pm_transport import check_processes
                evidence['system_av_final_core_retained']=check_processes(shell,RUNTIME,evidence['modes'][0]['gpu_evidence']['scope'])
                final=evidence['modes'][0]['native_stock_capture']['final']
                evidence['system_av_active_before_home']=pending_home_check('http://127.0.0.1:19381',final)
            except BaseException as error:
                database_error=error
                evidence.update(outcome='failed',error='Active capture before Home: '+str(error))
        media_home=args.media_home_actions and bool(evidence.get('modes')) and \
            evidence['modes'][0].get('media',{}).get('active_home',{}).get('verified',False)
        if not media_home:shell('miniapp_cli start '+home+' index')
        tab_home=args.tab_departure_actions and evidence['outcome']==success
        ime_home=args.y07_ime_actions and evidence['outcome']==success
        performance_home=y07_performance and evidence['outcome']==success
        capture_home=args.capture_frame_actions and evidence['outcome']==success
        hevc_home=args.hevc_mse_actions and evidence['outcome']==success
        loss_home=args.gpu_process_loss_actions and evidence['outcome']=='verified-native-stock-gpu-process-loss'
        kernel_home=args.gpu_kernel_reset_actions and evidence['outcome']=='verified-native-stock-gpu-kernel-reset'
        pm_home=args.browser_pm_mode and evidence['outcome']=='verified-native-stock-browser-pm-'+args.browser_pm_mode
        stock_performance_home=stock_scope in ('performance','soak','physical-scroll') and evidence['outcome']=='verified-native-stock-gpu-'+stock_scope
        stock_frame_home=args.gpu_frame_integrity_actions and evidence['outcome']=='verified-native-stock-gpu-frame-integrity'
        stock_frame_home=stock_frame_home or (getattr(args,'system_av_actions',False) and evidence['outcome']=='verified-native-stock-gpu-system-av')
        if not (tab_home or ime_home or performance_home or capture_home or hevc_home or media_home or loss_home or kernel_home or pm_home or stock_performance_home or stock_frame_home):owned_stop()
        deadline=time.monotonic()+15
        while not stopped() and time.monotonic()<deadline:time.sleep(.1)
        if (tab_home or ime_home or performance_home or capture_home or hevc_home or media_home or loss_home or kernel_home or pm_home or stock_performance_home or stock_frame_home) and not stopped():
            database_error=AssertionError('Home did not orderly stop the active browser session')
            evidence.update(outcome='failed',error=str(database_error))
            owned_stop();deadline=time.monotonic()+15
            while not stopped() and time.monotonic()<deadline:time.sleep(.1)
        if stack_probe:
            remaining=shell('for p in $(pidof thread-stacks || true); do '
                'if [ "$(readlink /proc/$p/exe)" = '+q(remote+'/thread-stacks')+' ]; then echo "$p"; fi; done')
            evidence['stack_probe']['stopped']=not remaining
            if remaining:
                fixture_error=RuntimeError('Owned stack sampler still alive; preserve its directory')
                evidence['stack_probe_cleanup_error']=str(fixture_error)
        if map_probe:
            remaining=shell('for p in $(pidof proc-maps || true); do '
                'if [ "$(readlink /proc/$p/exe)" = '+q(remote+'/proc-maps')+' ]; then echo "$p"; fi; done')
            evidence['map_probe']['stopped']=not remaining
            if remaining:
                fixture_error=RuntimeError('Owned mapping probe still alive; preserve its directory')
                evidence['map_probe_cleanup_error']=str(fixture_error)
        if args.gpu_process_loss_actions:
            remaining=shell('for p in /proc/[0-9]*/exe; do '
                'if [ "$(readlink "$p" 2>/dev/null || true)" = '+q(remote+'/renderer-watch')+' ]; then echo "$p"; fi; done')
            evidence['renderer_observer_stopped']=not remaining
            if remaining:
                fixture_error=RuntimeError('Finite renderer observer still alive; preserve its directory')
                evidence['renderer_observer_cleanup_error']=str(fixture_error)
        if args.gpu_kernel_reset_actions:
            remaining=shell('for p in /proc/[0-9]*/exe; do '
                'if [ "$(readlink "$p" 2>/dev/null || true)" = '+q(remote+'/gpu-reset-control')+' ]; then echo "$p"; fi; done')
            evidence['kernel_reset_actor_stopped']=not remaining
            if remaining:
                fixture_error=RuntimeError('Kernel reset actor is still alive; preserve its state/directory')
                evidence['kernel_reset_actor_cleanup_error']=str(fixture_error)
        if args.gpu_fault_actions:
            remaining=shell('for p in /proc/[0-9]*/exe; do '
                'if [ "$(readlink "$p" 2>/dev/null || true)" = '+q(remote+'/gpu-fault-control')+' ]; then echo "$p"; fi; done')
            evidence['fault_actor_stopped']=not remaining
            if remaining:
                fixture_error=RuntimeError('Fault actor still alive; retain recovery state and directory')
                evidence['fault_actor_cleanup_error']=str(fixture_error)
        if fd_probe:
            remaining=shell('for p in $(pidof proc-fds || true); do '
                'if [ "$(readlink /proc/$p/exe)" = '+q(remote+'/proc-fds')+' ]; then echo "$p"; fi; done')
            evidence['fd_probe']['stopped']=not remaining
            if remaining:
                fixture_error=RuntimeError('Owned FD probe still alive; preserve its directory')
                evidence['fd_probe_cleanup_error']=str(fixture_error)
        if args.input_resync_actions:
            remaining=shell('for p in $(pidof touch-overrun || true); do '
                'if [ "$(readlink /proc/$p/exe)" = '+q(remote+'/touch-overrun')+' ]; then echo "$p"; fi; done')
            evidence['input_resync_helper_stopped']=not remaining
            if remaining:
                fixture_error=RuntimeError('Owned touch diagnostic remains alive; preserve its directory')
                evidence['input_resync_cleanup_error']=str(fixture_error)
        if resource_probe:
            remaining=shell('for p in $(pidof proc-resources || true); do '
                'if [ "$(readlink /proc/$p/exe)" = '+q(remote+'/proc-resources')+' ]; then echo "$p"; fi; done')
            evidence['resource_probe']['stopped']=not remaining
            if remaining:
                fixture_error=RuntimeError('Owned resource probe still alive; preserve its directory')
                evidence['resource_probe_cleanup_error']=str(fixture_error)
        if args.native_stock_power_rounds:
            remaining=shell('for p in /proc/[0-9]*/exe; do '
                'if [ "$(readlink "$p" 2>/dev/null || true)" = '+q(remote+'/input-activity')+' ]; then echo "$p"; fi; done')
            evidence['input_activity_helper_stopped']=not remaining
            if remaining:
                fixture_error=RuntimeError('Read-only activity observer still alive; preserve its directory')
                evidence['input_activity_helper_cleanup_error']=str(fixture_error)
        if stopped():
            if installed and getattr(args,'system_av_actions',False):
                for name in ('chromium.log','weston.log'):
                    subprocess.run(['adb','-s',args.serial,'pull',WORK+'/'+name,str(args.output/name)],
                        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
            if (ime_home or performance_home or capture_home or hevc_home) and not database_error:
                try:
                    from native_y07_ime_home_checks import orderly_home_receipt
                    evidence['ime_home_exit' if ime_home else 'capture_home_exit' if capture_home else 'hevc_mse_home_exit' if hevc_home else 'performance_home_exit']=orderly_home_receipt(shell('cat '+q(WORK+'/chromium.log')),current['session'])
                except BaseException as error:
                    database_error=error;evidence.update(outcome='failed',error='Orderly Home verification: '+str(error))
            if tab_home and not database_error:
                try:
                    rows=database('SELECT logical_id,active FROM tabs WHERE profile_id=1 ORDER BY position')
                    assert [[int(value) for value in row] for row in rows]==[list(row) for row in evidence['modes'][-1]['tab_departure_home_tabs']]
                    log=shell('cat '+q(WORK+'/chromium.log'))
                    raw=shell('cat '+q(WORK+'/browser-exit.json')+' 2>/dev/null || true')
                    if not raw:
                        statuses=re.findall(r'^Pen exit receipt: (\{[^\n]+\})$',log,re.MULTILINE)
                        raw=next((item for item in reversed(statuses) if json.loads(item).get('session')==current['session']),'')
                    status=json.loads(raw)
                    assert status['session']==current['session'] and status['reason']=='host_stop' and status['shutdown']=='orderly',status
                    mode_file=args.output/'tab-home-display-mode'
                    adb('pull',WORK+'/display-mode',mode_file)
                    mode_bytes=mode_file.read_bytes()
                    evidence['tab_departure_home_display_mode_bytes']=mode_bytes.decode('ascii')
                    evidence['tab_departure_home_exit']=status
                    assert mode_bytes==(current['mode']+'\n').encode('ascii'),'JSAPI display-mode protocol was not exercised'
                    assert status['browserMode']==current['mode'],'Exit receipt lost the current display direction'
                    assert 'storage callbacks completed' in log and 'orderly host shutdown' in log
                    evidence['tab_departure_home_cancelled']=True
                except BaseException as error:
                    database_error=error
                    evidence.update(outcome='failed',error='Tab Home verification: '+str(error))
            if (args.session_actions or args.home_confirm_actions) and evidence['outcome']==success:
                try:
                    if args.session_actions:
                        tabs=database('SELECT logical_id,position,url,active FROM tabs WHERE profile_id=1 ORDER BY position')
                        settings=database("SELECT key,value FROM profile_settings WHERE profile_id=1 AND key IN ('home_url','restore_tabs') ORDER BY key")
                        evidence['database_after_exit']={'tabs':tabs,'settings':settings}
                        assert len(tabs)==2 and all(row[2]==receipt['test_url'] for row in tabs),tabs
                        assert tabs[0][-1]=='0' and tabs[1][-1]=='1' and int(tabs[1][0])==evidence['session_before'][1],tabs
                        assert settings==[['home_url',receipt['test_url']],['restore_tabs','0']],settings
                    else:
                        home=database("SELECT value FROM profile_settings WHERE profile_id=1 AND key='home_url'")
                        evidence['physical_home_confirm']['stored_home']=home
                        assert home==[[evidence['physical_home_confirm']['expected_home']]],home
                except BaseException as error:
                    database_error=error
                    evidence.update(outcome='failed',error='Final database verification: '+str(error))
            native_gpu_returned=True
            if installed and native_owned:
                try:
                    if loss_home:verify_native_stock_loss_cleanup(shell,WORK,current['session'],module_guard,evidence)
                    elif kernel_home:verify_native_stock_loss_cleanup(shell,WORK,current['session'],module_guard,evidence,'native_gpu_kernel_reset')
                    elif pm_home:verify_native_stock_loss_cleanup(shell,WORK,current['session'],module_guard,evidence,'native_browser_pm')
                    elif stock_performance_home or stock_frame_home:
                        from native_y07_ime_home_checks import orderly_home_receipt
                        log=shell('cat '+q(WORK+'/chromium.log'))
                        evidence['stock_performance_home_exit']=orderly_home_receipt(log,current['session'])
                        assert 'retrying CPU once' not in log, 'Performance Home must not fall back to CPU'
                        if getattr(args,'system_av_actions',False):
                            from native_capture_frame_checks import capture_sources_idle
                            assert capture_sources_idle(shell,capture_profile), 'Home retained a camera or microphone source'
                            evidence['system_av_home_exit']=evidence['stock_performance_home_exit']
                            evidence['modes'][0]['native_stock_capture']['home_completed']=True
                        module_guard.capture_terminal()
                    else:module_guard.capture_terminal()
                    if args.gpu_fault_actions and evidence.get('diagnostic_gpu_fault',{}).get('verified'):
                        evidence['diagnostic_gpu_fault']['cleanup_verified']=True
                except BaseException as error:
                    native_gpu_returned=False;fixture_error=error;evidence['native_gpu_return_error']=str(error)
            if args.browser_pm_mode:
                # Preserve terminal ownership proof even if a subsequent host
                # transport or package cleanup operation fails.
                (args.output/'cleanup-resource-return.json').write_text(json.dumps(evidence,indent=2)+'\n')
                if native_gpu_returned and evidence.get('browser_pm_operation'):
                    from native_browser_pm_control import cleanup_control
                    try:evidence['browser_pm_control_cleanup']=cleanup_control(shell,evidence['browser_pm_operation'])
                    except Exception as error:
                        native_gpu_returned=False;fixture_error=error;evidence['browser_pm_control_cleanup_error']=str(error)
            if installed and native_gpu_returned:shell(f'miniapp_cli uninstall {APP}')
            if not fixture_error:shell(f'rm -rf {q(remote)}')
        if forwarded:
            if args.browser_pm_mode:
                from native_browser_pm_transport import remove_forward
                try:evidence['browser_pm_forward_cleanup']=remove_forward(adb,args.serial)
                except Exception as error:
                    fixture_error=error;evidence['forward_cleanup_error']=str(error)
            else:adb('forward','--remove','tcp:19381')
        for guard,label in ((mic_route,'microphone'),(camera_format,'camera')):
            if guard:
                try:guard.__exit__(None,None,None)
                except Exception as error:
                    fixture_error=error;evidence[label+'_restore_error']=str(error)
        if native_owned:
            evidence['test_app_absent']=shell(f'if test ! -e {q(PKG+"/a")} -a ! -e {q(PKG+"/b")}; then echo absent; else echo retained; fi')=='absent'
        else:
            evidence['test_app_absent']=shell(f'test ! -e {q(PKG+"/a")} -a ! -e {q(PKG+"/b")} && echo absent')=='absent'
        install_settled=not installed or evidence.get('install_response_confirmed',False)
        evidence['restored']=not remote_error and not fixture_error and install_settled and evidence['test_app_absent'] and stopped() and shell('pidof miniapp')==miniapp and shell(f"awk '{{print $22}}' /proc/{miniapp}/stat")==birth
        if args.host_scene_actions:
            scenes=[row['system_scene'] for row in evidence['modes'] if 'system_scene' in row]
            evidence['system_scene_restored']=all(row.get('restored',False) for row in scenes)
            evidence['restored']=evidence['restored'] and evidence['system_scene_restored']
        evidence['kernel_taint']=shell('cat /proc/sys/kernel/tainted')
        if args.device_profile=='y07' or args.chrome_actions or args.capture_frame_actions or getattr(args,'system_av_actions',False) or args.remote_send_actions or args.host_scene_actions:
            evidence['crash_counter_before']=crash_before
            evidence['crash_counter_after']=read_crash_counter(shell)
            evidence['restored']=evidence['restored'] and evidence['crash_counter_after']==crash_before and evidence['kernel_taint']==taint_before
        evidence['owned_modules_remaining']=shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true")
        finalize_trial_receipt(module_guard,evidence,args.output/'receipt.json')
        if database_error:raise database_error
    print(json.dumps({'outcome':evidence['outcome'],'receipt':str(args.output/'receipt.json'),
        'modes':[{'mode':item['mode'],'panel':item['panel'],'ready_seconds':item['ready_seconds']} for item in evidence['modes']],
        'restored':evidence['restored']},indent=2))

if __name__=='__main__':main()

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Independent H264/Opus/DataChannel output; generated sources, never GUM."""
import re
import shlex
import time
from urllib.parse import urlparse,urlunparse,urlencode
from cdp_client import Client,get_json
from collect_gpu_scope import checked_mappings
from native_media_resources import sample_media_resources,owned_fd_listing
from native_process_sample import stat_identity
from native_capture_audio_checks import mic_path
from native_mpp_codec_trial import read_encoder_sessions


def validate_send_log(log):
    frames=[int(value) for value in re.findall(r'PenMppVideoEncoder output frames=(\d+)',log)]
    assert frames and max(frames)>=120,'Native encoder init is not sustained output'
    assert 'PenMppVideoEncoder ready codec=H264' in log
    assert 'PenMppVideoEncoder failed stage=' not in log,'Native encoder error/fallback'
    assert 'Pen capture consent opened' not in log and 'Pen capture started id=' not in log,'Synthetic sender opened physical capture'
    return {'output_frame_reports':frames,'actual_native_output':True}


def run_remote_send_checks(endpoint,fixture_url,shell,runtime,work,current,inject,evidence,receiver):
    result={'accepted':False,'synthetic_sources_only':True,'independent_receiver':True,'samples':[]}
    evidence['remote_send']=result
    q=shlex.quote
    assert shell('cat /proc/asound/card0/pcm1c/sub0/status').strip()=='closed'
    assert mic_path(shell)=='MIC OFF' and not read_encoder_sessions(shell).strip(),'A foreign capture/encoder must not be disturbed'
    prefix=shell('cat '+q(work+'/chromium.log'))
    session=receiver.prepare();result['signaling_session']=session
    url=urlunparse(urlparse(fixture_url)._replace(path='/remote-rtc-seat.html',
        query=urlencode({'role':'sender','producer':'pen','session':session}),fragment=''))
    target=next(row for row in get_json(endpoint+'/json/list') if row['type']=='page')
    page=Client(target['webSocketDebuggerUrl'])
    def read():return page.call('Runtime.evaluate',{'expression':'window.mediaResult?.()','returnByValue':True})['result'].get('value')
    try:
        page.call('Page.navigate',{'url':url});deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            state=read()
            if state and state.get('ready'):break
            time.sleep(.1)
        else:raise AssertionError('Pen synthetic sender not ready')
        assert state['role']=='sender' and state['producer']=='pen' and not state['started'],state
        inject('tap',(200,current['toolbar']+106))
        deadline=time.monotonic()+25;last=None
        while time.monotonic()<deadline:
            time.sleep(.5);state=read();remote=receiver.observe()
            assert state and not state['error'] and not state['finished'] and state['trusted'],state
            assert remote and not remote['error'] and not remote['finished'],remote
            resources=sample_media_resources(shell,runtime);gpu=resources['gpu'];pid=gpu['pid']
            libraries=sorted({line.split()[-1] for line in checked_mappings(shell('cat /proc/'+pid+'/maps'))
                if any(name in line for name in ('libpen_mpp_encoder.so','librockchip_mpp.so','libmali','libv4l-rkmpp'))})
            descriptors,retries=owned_fd_listing(shell,runtime,pid,gpu['birth'])
            assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==gpu['birth']
            assert not any('libpen_mpp_encoder.so' in name and name!=runtime+'/lib/libpen_mpp_encoder.so.2' for name in libraries),'Mixed or old encoder ABI'
            native=(runtime+'/lib/libpen_mpp_encoder.so.2' in libraries and
                any(name.startswith(runtime+'/lib/librockchip_mpp.so') for name in libraries) and ' -> /dev/mpp_service' in descriptors)
            assert not any('libmali' in name or 'libv4l-rkmpp' in name for name in libraries),'CPU sender loaded a forbidden driver/plugin'
            log=shell('cat '+q(work+'/chromium.log'));assert log.startswith(prefix)
            fresh=log[len(prefix):]
            result['samples'].append({'sender':state,'receiver':remote,'resources':resources,
                'native':dict(pid=pid,birth=gpu['birth'],libraries=libraries,mpp_fd=native,descriptor_snapshot_retries=retries)})
            last=(state,remote,fresh)
            frames=[int(value) for value in re.findall(r'PenMppVideoEncoder output frames=(\d+)',fresh)]
            if (native and frames and max(frames)>=120 and state['encoded']>=120 and remote['decoded']>=120 and
                remote['markerUnique']>=8 and remote['received']==remote['echoed']==8 and remote['audioPackets']>100):break
        assert last,'No independent RTP samples'
        sender,remote,fresh=last
        assert sender['connection']=='connected' and sender['videoCodec'].lower()=='video/h264'
        assert (sender['sentWidth'],sender['sentHeight'])==(640,480) and sender['encoded']>=120,sender
        assert sender['audioCodec'].lower()=='audio/opus' and sender['received']==sender['echoed']==8,sender
        assert result['samples'][-1]['native']['mpp_fd'],'No active native encoder service evidence'
        assert 0<=sender['generatedFrames']-remote['lastMarker']<=60,'Remote ordinal is not recent source content'
        result['encoder']=validate_send_log(fresh);result['host_receiver']=receiver.verify()
        assert shell('cat /proc/asound/card0/pcm1c/sub0/status').strip()=='closed' and mic_path(shell)=='MIC OFF','Synthetic transmission opened the PDM'
        result['accepted']=True
    finally:
        try:page.call('Runtime.evaluate',{'expression':'window.stopRemoteMedia?.()','returnByValue':True})
        finally:page.close()
    page=Client(target['webSocketDebuggerUrl'])
    try:page.call('Page.navigate',{'url':fixture_url})
    finally:page.close()
    deadline=time.monotonic()+6
    while read_encoder_sessions(shell).strip() and time.monotonic()<deadline:time.sleep(.1)
    assert not read_encoder_sessions(shell).strip(),'Native encoder session remained after stopping the synthetic peer'
    result['encoder_sessions_released']=True

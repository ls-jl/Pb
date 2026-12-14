# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Explicit synthetic-page pause/seek/EOS/reinitialization acceptance."""
import re
import time
import hashlib
import json
import subprocess


def describe_transition_sample(directory):
    path=directory/'test-720p30.mp4'
    result=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','stream=codec_name,profile,width,height,has_b_frames,duration,nb_frames',
        '-of','json',str(path)],stdin=subprocess.DEVNULL,text=True,timeout=10))
    assert len(result['streams'])==1,result
    stream=result['streams'][0]
    assert stream['codec_name']=='h264' and stream['profile']=='High' and stream['has_b_frames']>0,stream
    assert (stream['width'],stream['height'])==(1280,720) and float(stream['duration'])>=29,stream
    with path.open('rb') as data:digest=hashlib.file_digest(data,'sha256').hexdigest()
    return {'sha256':digest,'stream':stream}


def run_transitions(page, result):
    def value():
        state=page.call('Runtime.evaluate',{'expression':'window.mediaResult()','returnByValue':True})['result']['value']
        assert not state['error'] and not state['finished'],state
        return state
    def action(name):
        response=page.call('Runtime.evaluate',{'expression':'window.mediaTransition('+repr(name)+')',
            'awaitPromise':True,'returnByValue':True})
        assert not response.get('exceptionDetails') and response['result'].get('value') is True,response
    def wait(predicate, reason, seconds=8):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            current=value()
            if predicate(current):return current
            time.sleep(.1)
        raise AssertionError(reason+': '+repr(current))

    evidence={};result['transitions']=evidence
    initial=wait(lambda row:row['frames']>=30 and row['time']>1 and row['duration']>=29,'Initial B-frame playback did not progress')
    evidence['initial']=initial
    action('pause');time.sleep(.5);before=value()
    assert before['paused']
    started=time.monotonic();time.sleep(11.2);after=value()
    assert after['paused'] and abs(after['time']-before['time'])<.1 and after['frames']<=before['frames']+1
    evidence['pause']={'seconds':time.monotonic()-started,'before':before,'after':after}
    action('play')
    resumed=wait(lambda row:row['time']>after['time']+1 and row['frames']>after['frames']+20,'Resume stalled')
    evidence['resume']=resumed
    assert any(start<=resumed['duration']-1.5<=end for start,end in resumed['seekable']),resumed
    action('seek_end')
    sought=wait(lambda row:not row['seeking'] and row['seekedEvents']>resumed['seekedEvents'] and
        row['time']>=row['duration']-1.7,'Seek did not reach the end region')
    ended=wait(lambda row:row['ended'] and row['endedEvents']>0,'EOS not reached')
    evidence['seek']=sought;evidence['eos']=ended
    action('replay')
    replayed=wait(lambda row:1<row['time']<8 and row['frames']>ended['frames']+20 and not row['ended'],'Replay after EOS stalled')
    evidence['replay']=replayed
    action('reload')
    reloaded=wait(lambda row:row['sourceEpoch']==1 and row['time']>1 and row['frames']>replayed['frames']+20,'New source/decoder stalled')
    evidence['reload']=reloaded


def validate_transition_decode(log, transitions):
    assert transitions['pause']['seconds']>=11 and transitions['pause']['after']['paused']
    assert transitions['eos']['ended'] and transitions['eos']['endedEvents']>=1
    assert transitions['reload']['sourceEpoch']==1
    assert log.count('PenMppVideoDecoder initialized codec=H264')>=2,'Reload did not initialize a new native decoder'
    assert 'low_delay=0' in log,'Ordinary reorder-capable playback was not exercised'
    assert 'PenMppVideoDecoder reset held=' in log and 'PenMppVideoDecoder flushed frames=' in log
    assert 'PenMppVideoDecoder failed stage=' not in log,'Native decoder failed during a transition'
    tail=log.rsplit('PenMppVideoDecoder initialized codec=H264',1)[-1]
    frames=[int(count) for count in re.findall(r'PenMppVideoDecoder frames=(\d+)',tail)]
    assert frames and max(frames)>=120,'The replacement decoder did not sustain output'
    return {'verified':True,'replacement_frame_reports':frames}

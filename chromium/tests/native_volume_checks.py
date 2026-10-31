"""First-SKU system control-center volume; restore before returning to caller."""
import re
import time

def volume_values(shell):
    raw=shell('amixer -D hw:0 cget name="Master Playback Volume"')
    match=re.search(r': values=(\d+),(\d+)',raw)
    assert match and 'min=0,max=255' in raw,'Unexpected firmware softvol control'
    return tuple(map(int,match.groups()))


def system_volume_trial(shell,observe,evidence):
    before=volume_values(shell)
    assert before==(0,0),'Physical low-volume fixture is validated only from this SKU mute state'
    result={'before':before,'steps':[],'observations':[],'restored':False,'acoustic_measurement':False}
    evidence['system_volume']=result
    def swipe(points):
        try:
            shell(f'send_event touch press {points[0][0]} {points[0][1]}')
            for x,y in points[1:]:time.sleep(.04);shell(f'send_event touch slip {x} {y}')
        finally:shell('send_event touch release')
    def center(opened):
        coordinates=(114,144,184,224,264,304) if opened else (376,350,304,254,204,154,114)
        swipe([(x,480) for x in coordinates])
    def slider(endpoint):
        points=[(203,round((1-x/959)*960)) for x in range(680,endpoint+(1 if endpoint>680 else -1),5 if endpoint>680 else -5)]
        swipe(points)
    baseline=observe();opened=False
    try:
        center(True);opened=True
        for endpoint in (680,650):
            slider(endpoint);time.sleep(.1)
            current=volume_values(shell)
            result['observations'].append({'logical_endpoint':endpoint,'control_values':current})
            assert 0<=min(current)<=max(current)<=64,'Low-volume GUI trial escaped the validated range'
            state=observe()
            assert state['audioContext']=='running' and state['frames']>baseline['frames'],state
            result['steps'].append({'logical_endpoint':endpoint,'control_values':current,
                'audio_packets':state['audioPackets'],'video_frames':state['frames']})
        assert min(result['steps'][0]['control_values'])>0 and result['steps'][1]['control_values']==before
    finally:
        if opened:
            try:
                slider(650);time.sleep(.1)
                result['after']=volume_values(shell);result['restored']=result['after']==before
            finally:center(False)
    assert result['restored'],'System volume not restored to its original mute state'
    final=observe()
    assert final['audioPackets']>baseline['audioPackets'] and final['frames']>baseline['frames'],final
    result['before_media']=baseline;result['after_media']=final
    return result

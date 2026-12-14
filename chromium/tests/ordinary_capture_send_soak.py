# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded independent post-fault progress/resources; never forced collection."""
import math
import json
import time
from ordinary_capture_send_gpu_loss import validate_live
from native_fd_snapshot import snapshot_dma_objects,validate_dma_snapshot
from native_media_resources import sample_media_resources
from native_capture_frame_checks import capture_sources_idle
from native_mpp_codec_trial import read_encoder_sessions


def cohort(resources):
    result={role:sorted((pid,row['birth']) for pid,row in resources['processes'].items() if row['role']==role)
        for role in ('browser','renderer','gpu','weston','supervisor')}
    assert all(result.values())
    assert result['gpu']==[(resources['gpu']['pid'],resources['gpu']['birth'])]
    return result


def resource_fields(sample):
    r=sample['resources'];g=r['gpu']
    assert g['descriptor_census']=='complete' and g['descriptor_method']=='native-proc-v1'
    validate_dma_snapshot(g['dma_object_snapshot'],g['pid'],g['birth'])
    assert all(g[key]==g['dma_object_snapshot'][key] for key in ('fd_count','named_dma_buf_fds','mpp_fds')), \
        'Resource totals differ from the complete native descriptor census'
    assert r['pss_kb']+r['swap_pss_kb']<=640*1024 and r['system']['MemAvailable']>=80*1024
    return dict(fds=g['fd_count'],dma_fds=g['named_dma_buf_fds'],pss_swap_kib=r['pss_kb']+r['swap_pss_kb'])


def summarize(samples,complete=False):
    assert samples
    first=samples[0];previous=None;identity=cohort(first['resources'])
    for sample in samples:
        s,h=sample['sender'],sample['receiver'];r=sample['resources']
        assert type(sample['at']) in (int,float) and math.isfinite(sample['at']) and sample['at']>=0
        validate_live(s,'sender');validate_live(h,'receiver')
        assert s['gpuSoakSeconds']==h['gpuSoakSeconds']==900
        assert s['rtcIdentity']==first['sender']['rtcIdentity'] and h['rtcIdentity']==first['receiver']['rtcIdentity']
        assert s['received']==s['echoed']==h['sent']==h['received']==h['echoed']==sample['ordinal']
        assert type(sample['ordinal']) is int and 10<=sample['ordinal']<=256
        assert cohort(r)==identity,'Post-fault process replacement'
        assert r['gpu']['mpp_fds']>0
        resource_fields(sample)
        if previous:
            assert 0<sample['at']-previous['at']<=10,'Missing post-fault observation interval'
            assert sample['ordinal']==previous['ordinal']+1,'Missing new round-trip heartbeat'
            assert s['encoded']>previous['sender']['encoded'] and h['decoded']>previous['receiver']['decoded']
            assert h['advancingFrames']>previous['receiver']['advancingFrames']
            assert h['decodedAudioFrames']>previous['receiver']['decodedAudioFrames'] and h['audioPackets']>previous['receiver']['audioPackets']
        previous=sample
    warm=[row for row in samples if row['at']>=first['at']+10]
    growth=floor_growth=None
    if len(warm)>=3:
        baseline=resource_fields(warm[0])
        growth={key:max(resource_fields(row)[key] for row in warm)-baseline[key] for key in baseline}
        def floor(group):return {key:min(resource_fields(row)[key] for row in group) for key in baseline}
        base=floor(warm[:3]);windows=[floor(warm[i:i+3]) for i in range(len(warm)-2)]
        floor_growth={key:max(row[key] for row in windows)-base[key] for key in base}
        assert floor_growth['fds']<=8 and floor_growth['dma_fds']<=4 and floor_growth['pss_swap_kib']<=32*1024,'Post-fault sustained resource floor exceeded'
    elapsed=samples[-1]['at']-first['at']
    encoded=(samples[-1]['sender']['encoded']-first['sender']['encoded'])/elapsed if elapsed else None
    decoded=(samples[-1]['receiver']['decoded']-first['receiver']['decoded'])/elapsed if elapsed else None
    if complete:
        assert 900<=elapsed<=910 and len(samples)>=91 and floor_growth is not None
        assert encoded>=14.25 and decoded>=14.25,'15fps source lost more than five percent of throughput'
    return dict(policy='independent-postfault-steady-active-required-release-v1',seconds=elapsed,samples=len(samples),
        raw_peak_growth=growth,sustained_floor_growth=floor_growth,encoded_fps=encoded,decoded_fps=decoded,
        continuous_window_complete=complete)


def validate_release(samples,released):
    warm=[row for row in samples if row['at']>=samples[0]['at']+10][:3]
    assert len(warm)==len(released)==3
    identity=cohort(warm[0]['resources']);objects=set()
    for sample in warm:
        for row in sample['resources']['gpu']['dma_object_snapshot']['dma_objects']:
            objects.add((row['device'],row['inode'],row['bytes']))
    baseline={key:min(resource_fields(row)[key] for row in warm) for key in resource_fields(warm[0])}
    for sample in released:
        assert cohort(sample['resources'])==identity and sample['resources']['gpu']['mpp_fds']==0
        values=resource_fields(sample)
        assert values['fds']-baseline['fds']<=8 and values['dma_fds']-baseline['dma_fds']<=4 and values['pss_swap_kib']-baseline['pss_swap_kib']<=32*1024
        current={(row['device'],row['inode'],row['bytes']) for row in sample['resources']['gpu']['dma_object_snapshot']['dma_objects']}
        assert current<=objects,'New recognized export remains after post-fault source release'
    return dict(verified=True,comparison='Same new-GPU active warm baseline versus source-idle, not the pre-fault GPU',
        no_new_recognized_exports=True,limits='Named descriptors/exports only; not all physical GPU allocations or zero cached last-frame storage')


class PostFaultSoak:
    def __init__(self,shell,work,runtime,profile,probe,clock=time.monotonic,sleep=time.sleep):
        self.shell,self.work,self.runtime,self.profile,self.probe=shell,work,runtime,profile,probe
        self.clock,self.sleep=clock,sleep

    def resources(self):
        details={}
        def reader(pid,birth,executable):
            value=snapshot_dma_objects(self.shell,self.probe,pid,birth,executable);details['value']=value
            return dict(version=1,**{key:item for key,item in value.items() if key not in ('version','dma_objects','consistent_passes')})
        value=sample_media_resources(self.shell,self.runtime,fd_reader=reader)
        value['gpu']['dma_object_snapshot']=details['value']
        return value

    def run(self,read,receiver,result,fault):
        assert fault['verified'] and fault['crash_requests']==1
        gpu=next(row for row in fault['gpu_after']['scope']['processes'] if row['role']=='gpu')
        samples=[];result.update(completed=False,samples=samples)
        began=self.clock();next_due=began;ordinal=9;last_report=-30
        while True:
            self.sleep(max(0,next_due-self.clock()));ordinal+=1
            assert receiver.ping(ordinal)==ordinal
            deadline=self.clock()+4
            while True:
                sender=read();remote=receiver.observe()
                validate_live(sender,'sender');validate_live(remote,'receiver')
                if sender['received']==sender['echoed']==remote['sent']==remote['received']==remote['echoed']==ordinal:break
                assert self.clock()<deadline,'Post-fault heartbeat did not return'
                self.sleep(.1)
            resources=self.resources();sender=read();remote=receiver.observe()
            assert (resources['gpu']['pid'],resources['gpu']['birth'])==(str(gpu['pid']),gpu['birth']),'Recovery GPU changed before the window'
            sample=dict(at=self.clock()-began,ordinal=ordinal,sender=sender,receiver=remote,resources=resources)
            samples.append(sample);result['summary']=summarize(samples)
            if sample['at']-last_report>=30:
                print('POST_FAULT_SOAK '+json.dumps(dict(seconds=round(sample['at'],1),samples=len(samples),
                    encoded=sender['encoded'],decoded=remote['decoded'],echo=ordinal,
                    pss_swap_kib=resources['pss_kb']+resources['swap_pss_kb'],available_kib=resources['system']['MemAvailable'],
                    fds=resources['gpu']['fd_count'],dma_fds=resources['gpu']['named_dma_buf_fds'])),flush=True)
                last_report=sample['at']
            for key in ('camera_before','audio_before'):
                owner=fault[key];assert resources['processes'][owner['pid']]['birth']==owner['birth'],'Capture utility was replaced'
            if samples[-1]['at']-samples[0]['at']>=900:break
            next_due=max(next_due+5,self.clock()+.1)
        result['summary']=summarize(samples,complete=True)
        result['receiver_final']=receiver.verify(ordinal)

    def release(self,result):
        assert result['summary']['continuous_window_complete']
        released=[];result['released']=released
        for _ in range(3):
            assert capture_sources_idle(self.shell,self.profile) and not read_encoder_sessions(self.shell).strip()
            released.append(dict(resources=self.resources()));self.sleep(.2)
        result['release']=validate_release(result['samples'],released)
        result['completed']=True

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Direct shared-memory VPU evidence, never inferred from CPU/GPU preferences."""
import hashlib
import json
import re
import subprocess


def cpu_copy_timings(log):
    pattern=r'PenMppVideoDecoder cpu_copy samples=(\d+) total_avg_ms=([\d.]+) copy_avg_ms=([\d.]+) sync_avg_ms=([\d.]+) other_avg_ms=([\d.]+) max_ms=([\d.]+)'
    rows=[]
    for values in re.findall(pattern,log):
        count=int(values[0]);total,copy,sync,other,maximum=map(float,values[1:])
        assert count==120 and total>0 and maximum>=total and abs(copy+sync+other-total)<.01,'Invalid CPU stage timing window'
        rows.append({'samples':count,'total_ms':total,'copy_ms':copy,'sync_ms':sync,'other_ms':other,'max_ms':maximum})
    assert len(rows)>=2,'Insufficient completed CPU copy windows'
    return {'windows':rows,'frames':sum(row['samples'] for row in rows),
        'mean_ms':{key:sum(row[key] for row in rows)/len(rows) for key in ('total_ms','copy_ms','sync_ms','other_ms')},
        'max_ms':max(row['max_ms'] for row in rows)}


def compare_header(frame,reference,width=1280):
    header=frame['header'];rect=header['rect'];planes=header['planes'];data=bytes(header['bytes'])
    assert width in (640,1280) and rect=={'x':0,'y':0,'width':width,'height':24} and len(planes)==2
    actual=bytearray()
    for plane,height in zip(planes,(24,12)):
        assert plane['offset']>=0 and plane['stride']>=width
        for y in range(height):
            start=plane['offset']+plane['stride']*y
            row=data[start:start+width];assert len(row)==width
            actual.extend(row)
    assert len(actual)==len(reference)==width*36
    errors=[abs(a-b) for a,b in zip(actual,reference)]
    maximum=max(errors)
    assert maximum<=2,'Video header does not match the independently decoded frame timestamp: max_error='+str(maximum)
    return {'max_error':maximum,'mean_error':sum(errors)/len(errors),'bytes':len(actual)}


def verify_header(directory,frame):
    timestamp=frame['timestamp'];assert isinstance(timestamp,int) and 0<=timestamp<30000000
    index=round(timestamp*30/1000000)
    assert 0<=index<900 and abs(timestamp-round(index*1000000/30))<=2,'Frame timestamp is not on the controlled source grid'
    reference=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(directory/'test-720p30.mp4'),
        '-vf',f'select=eq(n\\,{index}),crop=1280:24:0:0,format=nv12','-frames:v','1',
        '-fps_mode','passthrough','-f','rawvideo','-'],stdin=subprocess.DEVNULL,timeout=20)
    return {'frame_index':index,'timestamp_us':timestamp,**compare_header(frame,reference),'verified':True}


def describe_cpu_vpu_fixture(directory):
    path=directory/'test-720p30.mp4'
    stream=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','stream=codec_name,profile,width,height,has_b_frames,duration,nb_frames,avg_frame_rate',
        '-of','json',str(path)],stdin=subprocess.DEVNULL,text=True,timeout=10))['streams'][0]
    assert stream['codec_name']=='h264' and stream['profile']=='High' and stream['has_b_frames']>0,stream
    assert (stream['width'],stream['height'])==(1280,720) and stream['avg_frame_rate']=='30/1'
    assert float(stream['duration'])>=30 and int(stream['nb_frames'])>=900
    samples={}
    for format in ('rgb24','nv12'):
        data=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-ss','1','-i',str(path),
            '-frames:v','1','-vf','crop=2:2:640:360,format='+format,'-f','rawvideo','-'],
            stdin=subprocess.DEVNULL,timeout=15)
        assert len(data)==(12 if format=='rgb24' else 6)
        samples[format]=list(data)
    assert max(abs(samples['rgb24'][i]-[33,150,243][i%3]) for i in range(12))<=8,'Source is not the controlled blue-center clip'
    with path.open('rb') as source:digest=hashlib.file_digest(source,'sha256').hexdigest()
    return {'sha256':digest,'stream':stream,'center':samples}


def validate_cpu_vpu(log,result):
    names=[item['value'] for event in result['media_events'] for item in event.get('params',{}).get('properties',[])
        if item['name']=='kVideoDecoderName']
    assert names and set(names)=={'PenMppVideoDecoder'},'CPU/VPU trial used a software fallback'
    initializations=re.findall(r'PenMppVideoDecoder initialized codec=H264[^\n]*output=(\w+)',log)
    assert initializations and set(initializations)=={'shm'},'Native shared-memory output was not selected'
    assert 'GPU process exited unexpectedly' not in log and 'PenMppVideoDecoder failed stage=' not in log
    assert result['gpu']['featureStatus']['gpu_compositing']=='disabled_software'
    color=result['color'];frame=color['frame']
    assert frame['format']=='NV12' and frame['visible']['width']==1280 and frame['visible']['height']==720,frame
    planes=frame['planes'];data=frame['bytes']
    assert len(planes)==2 and all(plane['stride']>=2 for plane in planes)
    y,uv=planes
    positions=[y['offset'],y['offset']+1,y['offset']+y['stride'],y['offset']+y['stride']+1,uv['offset'],uv['offset']+1]
    assert all(0<=position<len(data) for position in positions),'Incomplete NV12 sample'
    return {'verified':True,'decoder_names':names,'output':'shm','format':'NV12',
        'center_nv12':[data[position] for position in positions]}

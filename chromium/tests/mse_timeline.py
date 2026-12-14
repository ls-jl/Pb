# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Strict timing reader for the generated single-track fMP4 test assets only."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from functools import lru_cache

def boxes(data,start=0,end=None):
    end=len(data) if end is None else end
    while start<end:
        assert end-start>=8,'Truncated box header'
        size,kind=struct.unpack_from('>I4s',data,start);header=8
        if size==1:
            assert end-start>=16
            size=struct.unpack_from('>Q',data,start+8)[0];header=16
        assert size>=header and start+size<=end,'Invalid bounded box size'
        yield kind,start,start+header,start+size
        start+=size
    assert start==end

def single(data,container,kind):
    found=[box for box in boxes(data,container[2],container[3]) if box[0]==kind]
    assert len(found)==1,'Expected one '+kind.decode()+' box'
    return found[0]

def fragment_timeline(data):
    top=list(boxes(data));moov=[row for row in top if row[0]==b'moov'];assert len(moov)==1
    track=single(data,moov[0],b'trak')
    assert not any(row[0]==b'edts' for row in boxes(data,track[2],track[3])),'Edit lists are outside this generated fixture format'
    mdhd=single(data,single(data,track,b'mdia'),b'mdhd');payload=mdhd[2]
    version=data[payload];assert version in (0,1)
    timescale=struct.unpack_from('>I',data,payload+(12 if version==0 else 20))[0]
    assert timescale==90000
    regions=[row for row in top if row[0]==b'mdat'];samples=[]
    for moof in (row for row in top if row[0]==b'moof'):
        traf=single(data,moof,b'traf');tfhd=single(data,traf,b'tfhd')
        p=tfhd[2];assert data[p]==0
        flags=int.from_bytes(data[p+1:p+4],'big');p+=4
        track_id=struct.unpack_from('>I',data,p)[0];p+=4;assert track_id==1
        assert flags&0x20000 and not flags&~0x2003b,'Unsupported tfhd flags'
        base=moof[1]
        if flags&1:base=struct.unpack_from('>Q',data,p)[0];p+=8
        if flags&2:p+=4
        duration=size=0
        if flags&8:duration=struct.unpack_from('>I',data,p)[0];p+=4
        if flags&16:size=struct.unpack_from('>I',data,p)[0];p+=4
        if flags&32:p+=4
        assert p==tfhd[3]
        tfdt=single(data,traf,b'tfdt');p=tfdt[2];version=data[p];assert version in (0,1)
        dts=struct.unpack_from('>Q' if version else '>I',data,p+4)[0]
        for trun in (row for row in boxes(data,traf[2],traf[3]) if row[0]==b'trun'):
            p=trun[2];version=data[p];assert version in (0,1)
            flags=int.from_bytes(data[p+1:p+4],'big');p+=4
            assert flags&1 and not flags&~0xf05,'Unsupported trun flags'
            count=struct.unpack_from('>I',data,p)[0];p+=4;assert 0<count<=4096
            offset=base+struct.unpack_from('>i',data,p)[0];p+=4
            if flags&4:p+=4
            for _ in range(count):
                current_duration,current_size=duration,size
                if flags&0x100:current_duration=struct.unpack_from('>I',data,p)[0];p+=4
                if flags&0x200:current_size=struct.unpack_from('>I',data,p)[0];p+=4
                if flags&0x400:p+=4
                cts=0
                if flags&0x800:cts=struct.unpack_from('>i' if version else '>I',data,p)[0];p+=4
                assert current_duration>0 and current_size>0
                assert any(row[2]<=offset and offset+current_size<=row[3] for row in regions),'Sample escapes mdat'
                samples.append({'pts':dts+cts,'dts':dts,'cts':cts,'size':current_size,
                    'sha256':hashlib.sha256(data[offset:offset+current_size]).hexdigest()})
                dts+=current_duration;offset+=current_size
            assert p==trun[3]
    assert len(samples)==360 and len({row['pts'] for row in samples})==360
    assert sorted(row['pts'] for row in samples)==[index*3000 for index in range(360)],'Unexpected generated fixture presentation grid'
    return {'timescale':timescale,'samples':samples,
        'ffmpeg_dts_shift':max(0,-min(row['cts'] for row in samples))}

def verified_timeline(path,digest):
    with Path(path).open('rb') as source:assert hashlib.file_digest(source,'sha256').hexdigest()==digest
    return _verified_timeline(str(path),digest)

@lru_cache(maxsize=4)
def _verified_timeline(path,digest):
    path=Path(path);data=path.read_bytes();assert hashlib.sha256(data).hexdigest()==digest
    timeline=fragment_timeline(data)
    packets=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_packets','-show_entries','packet=pts,dts,size,data_hash','-show_data_hash','sha256','-of','json',str(path)],
        stdin=subprocess.DEVNULL,text=True,timeout=15))['packets']
    assert len(packets)==len(timeline['samples'])
    for packet,sample in zip(packets,timeline['samples']):
        assert int(packet['size'])==sample['size'] and packet['data_hash']=='SHA256:'+sample['sha256']
        assert int(packet['pts'])-sample['pts']==timeline['ffmpeg_dts_shift'],'Unexpected FFmpeg/ISO timestamp mapping'
    frames=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_frames','-show_entries','frame=best_effort_timestamp','-of','json',str(path)],
        stdin=subprocess.DEVNULL,text=True,timeout=15))['frames']
    stamps=[int(row['best_effort_timestamp']) for row in frames]
    assert stamps==sorted(int(row['pts']) for row in packets),'Decoded frames differ from container presentation order'
    timeline['presentation_us']=[round((pts-timeline['ffmpeg_dts_shift'])*1000000/timeline['timescale']) for pts in stamps]
    return timeline

"""Host-only AUD-delimited H264 packets for an independent RTP source."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from native_gpu_media_recovery import verify_fixture

def access_units(data):
    starts=list(re.finditer(b'\x00\x00(?:\x00)?\x01',data))
    assert starts and starts[0].start()==0
    rows=[];current=bytearray();has_aud=False;key=False;has_picture=False
    for index,match in enumerate(starts):
        end=starts[index+1].start() if index+1<len(starts) else len(data)
        assert match.end()<end,'Empty H264 NAL'
        kind=data[match.end()]&31
        assert 1<=kind<=23,'Invalid H264 NAL type'
        if kind==9:
            if has_aud:
                assert has_picture,'AUD without a coded picture'
                rows.append((bytes(current),key));current.clear();key=False;has_picture=False
            has_aud=True
        if kind in (1,5):
            assert has_aud,'Picture before AUD'
            has_picture=True
        key|=kind==5;current.extend(data[match.start():end])
    assert has_aud and has_picture and current;rows.append((bytes(current),key))
    return rows

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--fixture',type=Path,required=True)
    root=parser.parse_args().fixture;record=verify_fixture(root)
    tool=Path(shutil.which('ffmpeg')).resolve(strict=True)
    command=[str(tool),'-hide_banner','-loglevel','error','-i',str(root/'gpu-recovery-h264.mp4'),
        '-an','-c:v','copy','-bsf:v','h264_mp4toannexb,h264_metadata=aud=insert','-f','h264','pipe:1']
    data=subprocess.check_output(command,timeout=30);rows=access_units(data)
    assert len(rows)==720 and [index for index,(_,key) in enumerate(rows) if key]==list(range(0,720,30))
    value=dict(codec='h264-annexb',width=640,height=360,fps=15,host_encoding_only=True,
        generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        fixture_manifest_sha256=hashlib.sha256((root/'gpu-media-fixture.json').read_bytes()).hexdigest(),
        video_sha256=record['files']['gpu-recovery-h264.mp4'],command=command,
        frames=[dict(timestamp=round(index*1000000/15),key=key,data=base64.b64encode(payload).decode()) for index,(payload,key) in enumerate(rows)])
    path=root/'gpu-rtc-packets.json'
    with path.open('x') as stream:json.dump(value,stream);stream.write('\n')
    print(json.dumps(dict(path=str(path),frames=len(rows),bytes=path.stat().st_size)))

if __name__=='__main__':main()

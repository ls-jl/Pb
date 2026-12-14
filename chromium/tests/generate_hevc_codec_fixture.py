#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Generate synthetic Main8 HEVC on the host; never ship libx265 in a runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess


def access_units(data):
    starts=[];i=0
    while i+4<len(data):
        length=4 if data[i:i+4]==b'\0\0\0\1' else 3 if data[i:i+3]==b'\0\0\1' else 0
        if length:
            assert i+length+1<len(data)
            if (data[i+length]>>1)&63==35:starts.append(i)
            i+=length
        else:i+=1
    assert len(starts)==12,'Explicit HEVC AUD boundaries required'
    starts[0]=0
    return [data[start:end] for start,end in zip(starts,starts[1:]+[len(data)])]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    ffmpeg=Path(shutil.which('ffmpeg')).resolve(strict=True)
    frames=bytearray()
    for index in range(12):
        frames.extend(32+index*12 if x<32 and y<32 else 16+((x//16+y//16+index)%12)*16
            for y in range(240) for x in range(320))
        frames.extend(bytes((96,160))*(320*240//4))
    elementary=args.output/'synthetic-main8.hevc'
    command=[str(ffmpeg),'-hide_banner','-loglevel','error','-f','rawvideo','-pixel_format','nv12',
        '-video_size','320x240','-framerate','10','-i','pipe:0','-frames:v','12','-c:v','libx265',
        '-preset','ultrafast','-profile:v','main','-pix_fmt','yuv420p','-crf','18',
        '-x265-params','pools=1:frame-threads=1:bframes=0:keyint=6:min-keyint=6:scenecut=0:aud=1:repeat-headers=1:log-level=error',
        '-f','hevc',str(elementary)]
    subprocess.run(command,input=frames,check=True,timeout=30)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_name,profile,pix_fmt,width,height','-of','json',str(elementary)],text=True,timeout=10))
    assert len(probe['streams'])==1 and probe['streams'][0]=={
        'codec_name':'hevc','profile':'Main','width':320,'height':240,'pix_fmt':'yuv420p'},probe
    data=elementary.read_bytes();assert len(data)<8*1024*1024
    units=access_units(data);bundle=bytearray(b'PENCODE1'+struct.pack('<I',len(units)))
    for index,unit in enumerate(units):
        assert 0<len(unit)<=512*1024
        bundle.extend(struct.pack('<qI',index*100000,len(unit)));bundle.extend(unit)
    destination=args.output/'synthetic-hevc.bundle';destination.write_bytes(bundle)
    manifest={'kind':'synthetic-hevc-native-probe-fixture','generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'ffmpeg_sha256':hashlib.sha256(ffmpeg.read_bytes()).hexdigest(),
        'ffmpeg_version':subprocess.check_output([str(ffmpeg),'-version'],text=True).splitlines()[0],
        'command':command,'metadata':probe,'frames':12,'source':'host-generated NV12, no camera capture',
        'host_encoder_only':True,'files':{path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in (elementary,destination)}}
    (args.output/'fixture-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'directory':str(args.output),'frames':12,'bytes':len(bundle),'hardware_encoding':False}))


if __name__=='__main__':main()

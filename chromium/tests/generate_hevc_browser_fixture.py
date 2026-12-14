#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Host-only synthetic Main8 fixture; no encoder or test page enters runtime."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from generate_hevc_codec_fixture import access_units


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();root=args.output;root.mkdir(mode=0o700,parents=True,exist_ok=False)
    ffmpeg=Path(shutil.which('ffmpeg')).resolve(strict=True)
    patches=((64,64,100,90,200),(128,64,145,80,60),(192,64,80,200,100))
    frames=bytearray()
    for index in range(12):
        frame=bytearray([64])*(320*240)+bytearray([128])*(320*240//2)
        for y in range(32):frame[y*320:y*320+32]=bytes([32+index*12])*32
        for x,y,luma,u,v in patches:
            for row in range(y,y+32):frame[row*320+x:row*320+x+32]=bytes([luma])*32
            for row in range(y//2,(y+32)//2):
                offset=320*240+row*320+x;frame[offset:offset+32]=bytes([u,v])*16
        frames.extend(frame)
    elementary=root/'synthetic-main8.hevc'
    command=[str(ffmpeg),'-hide_banner','-loglevel','error','-f','rawvideo','-pixel_format','nv12',
        '-video_size','320x240','-framerate','10','-i','pipe:0','-frames:v','12','-c:v','libx265',
        '-preset','ultrafast','-profile:v','main','-level:v','2.1','-pix_fmt','yuv420p',
        '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-crf','18',
        '-x265-params','pools=1:frame-threads=1:level-idc=2.1:bframes=0:keyint=6:min-keyint=6:scenecut=0:aud=1:repeat-headers=1:log-level=error',
        '-f','hevc',str(elementary)]
    subprocess.run(command,input=frames,check=True,timeout=30)
    units=access_units(elementary.read_bytes())
    decode_commands={format:[str(ffmpeg),'-hide_banner','-loglevel','error','-i',str(elementary),
        '-an','-pix_fmt',format,'-f','rawvideo','pipe:1'] for format in ('rgb24','nv12')}
    decoded={format:subprocess.check_output(command,timeout=30) for format,command in decode_commands.items()}
    assert len(decoded['rgb24'])==12*320*240*3 and len(decoded['nv12'])==12*320*240*3//2
    def color_samples(index):
        rgb=decoded['rgb24'][index*320*240*3:(index+1)*320*240*3]
        nv12=decoded['nv12'][index*320*240*3//2:(index+1)*320*240*3//2]
        result=[]
        for x,y,*_ in patches:
            x+=8;y+=8
            values=[[],[],[],[],[],[]]
            for row in range(y,y+16):
                for col in range(x,x+16):
                    for c in range(3):values[c].append(rgb[(row*320+col)*3+c])
                    values[3].append(nv12[row*320+col]);uv=320*240+(row//2)*320+(col//2)*2
                    values[4].append(nv12[uv]);values[5].append(nv12[uv+1])
            assert all(max(v)-min(v)<=4 for v in values),'Color oracle is not spatially stable'
            means=[sum(v)/len(v) for v in values]
            result.append(dict(x=x,y=y,rgb=means[:3],yuv=means[3:]))
        return result
    packets={'codec':'hev1.1.6.L63.B0','width':320,'height':240,'frames':[
        {'timestamp':index*100000,'key':index in (0,6),'luma':32+index*12,
         'colors':color_samples(index),
         'data':base64.b64encode(data).decode('ascii')} for index,data in enumerate(units)]}
    (root/'hevc-packets.json').write_text(json.dumps(packets)+'\n')
    repeated=root/'repeated-main8.hevc';repeated.write_bytes(elementary.read_bytes()*5)
    common=[str(ffmpeg),'-hide_banner','-loglevel','error','-r','10','-i',str(repeated),'-an','-c:v','copy',
        '-tag:v','hev1','-movflags']
    mux=[*common,'+faststart',str(root/'hevc-main8.mp4')]
    fragmented=[*common,'+frag_keyframe+empty_moov+default_base_moof',str(root/'hevc-fragmented.mp4')]
    subprocess.run(mux,check=True,timeout=30)
    subprocess.run(fragmented,check=True,timeout=30)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_entries',
        'stream=codec_name,codec_tag_string,profile,pix_fmt,width,height,level,nb_read_frames','-of','json',
        str(root/'hevc-main8.mp4')],text=True,timeout=15))
    assert probe['streams']==[{'codec_name':'hevc','profile':'Main','codec_tag_string':'hev1',
        'width':320,'height':240,'pix_fmt':'yuv420p','level':63,'nb_read_frames':'60'}],probe
    shutil.copy2(Path(__file__).with_name('fixtures')/'hevc-seat.html',root/'hevc-seat.html')
    files=('hevc-seat.html','hevc-main8.mp4','hevc-fragmented.mp4','hevc-packets.json')
    assert all(0<(root/name).stat().st_size<65536 for name in files),'Loopback fixture size limit exceeded'
    record={'kind':'synthetic-hevc-browser-fixture','host_encoding_only':True,'frames':60,'packets':12,
        'generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'ffmpeg_sha256':hashlib.sha256(ffmpeg.read_bytes()).hexdigest(),'commands':[command,mux,fragmented],
        'color_oracle':{'decoder_commands':decode_commands,'patches':patches,'formats':['rgb24','nv12']},
        'metadata':probe,'files':{name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in files}}
    (root/'fixture-manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({'directory':str(root),'frames':60,'hardware_encoding':False}))


if __name__=='__main__':main()

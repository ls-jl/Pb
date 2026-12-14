# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Small host-generated H264 stream and independently decoded frame oracle."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    root=parser.parse_args().output;root.mkdir(mode=0o700,parents=True,exist_ok=False)
    ffmpeg=Path(shutil.which('ffmpeg')).resolve(strict=True)
    ffprobe=Path(shutil.which('ffprobe')).resolve(strict=True)
    # Upstream DecoderSelector deprioritizes platform H264 below360px high.
    video=root/'gpu-recovery-h264.mp4';frames=720;width,height=640,360
    command=[str(ffmpeg),'-hide_banner','-loglevel','error','-f','rawvideo','-pixel_format','rgb24',
        '-video_size',str(width)+'x'+str(height),'-framerate','15','-i','pipe:0','-frames:v',str(frames),'-an',
        '-vf','scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p',
        '-c:v','libx264','-preset','ultrafast','-profile:v','main','-g','30','-keyint_min','30',
        '-sc_threshold','0','-bf','0','-tune','zerolatency','-crf','18','-threads','1',
        '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv',
        '-movflags','+faststart',str(video)]
    process=subprocess.Popen(command,stdin=subprocess.PIPE)
    inputs=[bytes(color)*width*height for color in ((33,150,243),(230,100,50))];raw_hash=hashlib.sha256()
    try:
        for index in range(frames):
            data=inputs[(index//30)%2];raw_hash.update(data);process.stdin.write(data)
    finally:process.stdin.close()
    assert process.wait(timeout=30)==0
    assert 0<video.stat().st_size<65536,'Keep the bounded loopback HTTP fixture small'
    probe_command=[str(ffprobe),'-v','error','-select_streams','v:0','-show_entries',
        'stream=codec_name,profile,width,height,pix_fmt,time_base:frame=best_effort_timestamp','-of','json',str(video)]
    metadata=json.loads(subprocess.check_output(probe_command,text=True,timeout=30))
    stream=metadata['streams'][0]
    assert stream['codec_name']=='h264' and (stream['width'],stream['height'])==(width,height)
    assert stream['pix_fmt']=='yuv420p' and len(metadata['frames'])==frames
    decode_command=[str(ffmpeg),'-hide_banner','-loglevel','error','-i',str(video),'-vf','crop=2:2:320:180,format=rgb24',
        '-an','-f','rawvideo','pipe:1']
    decoded=subprocess.check_output(decode_command,timeout=30);assert len(decoded)==frames*12
    oracle=[]
    for index,row in enumerate(metadata['frames']):
        block=decoded[index*12:(index+1)*12]
        rgb=[sum(block[c::3])/4 for c in range(3)]
        expected=inputs[(index//30)%2][:3]
        assert max(abs(a-b) for a,b in zip(rgb,expected))<=8
        oracle.append(dict(timestamp_us=round(Fraction(int(row['best_effort_timestamp']))*Fraction(stream['time_base'])*1000000),rgb=rgb))
    source=Path(__file__).with_name('fixtures')/'gpu-recovery.html';shutil.copy2(source,root/source.name)
    record=dict(kind='gpu-media-recovery-h264-v1',host_encoding_only=True,width=width,height=height,fps=15,frames=frames,
        generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),raw_sha256=raw_hash.hexdigest(),
        tool_sha256={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in (ffmpeg,ffprobe)},
        commands=[command,probe_command,decode_command],metadata=stream,oracle=oracle,
        files={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in (source.name,video.name)})
    (root/'gpu-media-fixture.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(directory=str(root),bytes=video.stat().st_size,frames=frames)))

if __name__=='__main__':main()

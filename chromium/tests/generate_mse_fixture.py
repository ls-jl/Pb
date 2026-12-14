# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Generate isolated synthetic fMP4 representations, never browser assets."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

parser=argparse.ArgumentParser()
parser.add_argument('--output',required=True,type=Path)
parser.add_argument('--codec',choices=('h264','hevc'),default='h264')
args=parser.parse_args()
args.output.mkdir(parents=True,exist_ok=False)
ffmpeg=Path(shutil.which('ffmpeg')).resolve(strict=True)
manifest={'kind':'synthetic-mse-representations','codec':args.codec,'files':{},'commands':[],
    'generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'ffmpeg_sha256':hashlib.sha256(ffmpeg.read_bytes()).hexdigest()}
for name,width,height in (('mse-720.mp4',1280,720),('mse-360.mp4',640,360)):
    path=args.output/name
    command=[str(ffmpeg),'-nostdin','-v','warning','-n','-f','lavfi','-i',f'testsrc2=size={width}x{height}:rate=30',
        '-t','12','-an']
    if args.codec=='hevc':
        # Ten neutral-gray cells encode the source frame index, independent of
        # decoder timestamps; sample their interiors to avoid RGB chroma edges.
        barcode="geq=lum='if(lt(Y,24)*lt(X,320),32+176*mod(floor(N/pow(2,floor(X/32))),2),lum(X,Y))':cb='if(lt(Y,12)*lt(X,160),128,cb(X,Y))':cr='if(lt(Y,12)*lt(X,160),128,cr(X,Y))'"
        command+=['-vf',barcode,'-c:v','libx265','-preset','fast','-profile:v','main','-level:v','3.1',
            '-crf','24','-tag:v','hev1','-x265-params',
            'pools=1:frame-threads=2:bframes=3:b-adapt=0:keyint=30:min-keyint=30:scenecut=0:level-idc=3.1:log-level=error']
    else:
        command+=['-c:v','libx264','-threads','2','-preset','fast','-profile:v','high','-level:v','3.1',
            '-crf','24','-bf','2','-refs','3','-g','30']
    command+=['-pix_fmt','yuv420p','-video_track_timescale','90000',
        '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
        '-movflags','+frag_keyframe+empty_moov+default_base_moof+negative_cts_offsets',str(path)]
    subprocess.run(command,check=True,stdin=subprocess.DEVNULL,timeout=180)
    metadata=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','stream=codec_name,profile,level,width,height,start_time,duration,has_b_frames,time_base',
        '-of','json',str(path)],stdin=subprocess.DEVNULL,text=True,timeout=10))
    with path.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    manifest['files'][name]={'sha256':digest,'bytes':path.stat().st_size,'metadata':metadata}
    manifest['commands'].append(command)
shutil.copy2(Path(__file__).with_name('fixtures')/'mse-seat.html',args.output/'mse-seat.html')
manifest['fixture_sha256']=hashlib.sha256((args.output/'mse-seat.html').read_bytes()).hexdigest()
(args.output/'mse-fixture.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))

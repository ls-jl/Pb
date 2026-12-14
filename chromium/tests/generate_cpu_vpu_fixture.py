# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Synthetic H264 with a moving header and known center; never runtime assets."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from native_cpu_vpu_checks import describe_cpu_vpu_fixture

parser=argparse.ArgumentParser()
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
command=['ffmpeg','-nostdin','-v','warning','-n','-f','lavfi','-i',
    'testsrc2=size=1280x720:rate=30,drawbox=x=0:y=24:w=iw:h=ih-24:color=0x2196f3:t=fill',
    '-t','30','-an','-c:v','libx264','-threads','2','-preset','fast','-profile:v','high',
    '-level:v','3.1','-crf','22','-bf','2','-refs','3','-g','60','-pix_fmt','yuv420p',
    '-color_primaries','bt709','-color_trc','bt709','-colorspace','smpte170m','-color_range','tv',
    '-movflags','+faststart',str(args.output/'test-720p30.mp4')]
subprocess.run(command,check=True,stdin=subprocess.DEVNULL,timeout=180)
shutil.copy2(Path(__file__).with_name('fixtures')/'media-seat.html',args.output/'media-seat.html')
manifest={'command':command,'source':describe_cpu_vpu_fixture(args.output)}
(args.output/'cpu-vpu-fixture.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))

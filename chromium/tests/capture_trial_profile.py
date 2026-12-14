# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Explicit measured capture oracles, never production device-name detection."""
from dataclasses import dataclass,replace
import re
import shlex


@dataclass(frozen=True)
class CaptureTrialProfile:
    serial: str
    screen: tuple
    crop: tuple
    inset: int
    card: int
    device: int
    link: int
    camera: str
    size: tuple
    touch_offsets: tuple = (0, 0)

    @property
    def endpoint(self):return f'plughw:{self.card},{self.device}'

    @property
    def status(self):return f'/proc/asound/card{self.card}/pcm{self.device}c/sub0/status'

    @property
    def pcm_line(self):
        name=f'ff830000.pdm-rk817-hifi rk817-hifi-{self.link}'
        return f'{self.card:02}-{self.device:02}: {name} : {name} : capture 1'

    def validate(self,serial,screen):
        assert serial==self.serial,'Capture profile belongs to another physical pen'
        assert tuple(screen[key] for key in ('width','height','direction'))==self.screen
        expected=(self.screen[2],*self.touch_offsets)
        assert tuple(screen[key] for key in ('tp_direction','tp_xoffset','tp_yoffset'))==expected


def capture_trial_profile(name):
    assert name in ('meb','y07','y02'),'Unmeasured capture profile'
    if name=='meb':
        return CaptureTrialProfile('MEB0400008900794',(960,266,270),(113,378,0,960),44,0,1,1,'/dev/video30',(960,720),(113,0))
    if name=='y02':
        return CaptureTrialProfile('MEA2300009007113',(936,280,270),(0,279,0,935),44,1,0,0,'/dev/video30',(960,720))
    return CaptureTrialProfile('7G12000010905426',(568,1210,180),(0,568,0,1210),80,1,0,0,'/dev/video30',(3264,2448))


def camera_format_fields(raw):
    def field(pattern):
        values=re.findall(pattern,raw)
        assert len(values)==1,'Ambiguous or missing native camera format field'
        return values[0]
    width,height=map(int,field(r'Width/Height\s*:\s*([0-9]+)/([0-9]+)\b'))
    assert field(r"Pixel Format\s*:\s*'([^']+)'")=='NV12','Unverified native camera pixel format'
    assert field(r'Number of planes\s*:\s*([0-9]+)\b')=='1','Camera oracle requires one-plane NV12'
    stride=int(field(r'Bytes per Line\s*:\s*([0-9]+)\b'))
    size=int(field(r'Size Image\s*:\s*([0-9]+)\b'))
    assert 64<=width<=4096 and 64<=height<=4096 and width%2==height%2==0,'Unbounded native camera dimensions'
    assert width<=stride<=16384 and stride*height*3//2<=size<=64*1024*1024,'Invalid native NV12 storage'
    return dict(size=[width,height],pixel_format='NV12',planes=1,stride=stride,bytes=size,format=raw)


def current_camera_profile(shell,profile):
    """Independent pre-browser G_FMT oracle; never derive size from webpage data."""
    raw=shell('timeout 5 v4l2-ctl -d '+shlex.quote(profile.camera)+' --get-fmt-video')
    fields=camera_format_fields(raw)
    return replace(profile,size=tuple(fields['size'])),dict(fields,node=profile.camera,query_only=True)

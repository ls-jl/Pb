# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Measured public first-SKU Chinese keys, not a production keyboard backend.

Regions exclude preedit/candidate text, Space's changing label and rounded edges.
Measured in profile-input-20261025-cz: partial panel fails; both the public hao
candidate and committed-character captures have these identical static keys.
"""
import hashlib
from pathlib import Path
import time

KEY_REGIONS=((0,80,960,198),(0,198,690,260))
KEY_HASHES=('64be2fe804c54406d0c3ae0e4ffcf942629d836dfbc1945acb2f638d7f8c57db',
            '413ea7f8b11a12fb1d0695218622ebe295a032f0bf9f3a46dc98a23b3eceb734')
PINYIN_POINTS=((339,390),(225,326),(281,423),(281,843),(225,241))


def read_key_hashes(path):
    from PIL import Image
    with Image.open(path) as source:
        image=source.convert('RGB')
        assert image.size==(960,266),'Another framework direction needs measured public keys'
        return tuple(hashlib.sha256(image.crop(box).tobytes()).hexdigest() for box in KEY_REGIONS)


class MeasuredChineseKeyboard:
    def __init__(self,request,session,current,owns_input,tap,capture,progress,*,clock=time.monotonic,sleep=time.sleep):
        assert request.get('session')==session and request.get('kind') in ('new_profile','web_input')
        assert isinstance(request.get('text'),str) and request.get('inputType')=='ZhCNPreferred'
        self.request,self.session,self.current=request,session,current
        self.owns_input,self.tap,self.capture=owns_input,tap,capture
        self.progress,self.clock,self.sleep=progress,clock,sleep
        self.ready=False
        progress.update(request_id=request['id'],regions=KEY_REGIONS,expected_key_hashes=KEY_HASHES,
            captures=[],keys_sent=0,physical_input=True,diagnostic_timing=True)

    def guard(self,require_input=True):
        active=self.current()
        assert active and active.get('id')==self.request['id'] and active.get('session')==self.session and \
            active.get('kind')==self.request['kind'],'Stale keyboard target; no further keys'
        assert not require_input or self.owns_input(),'Keyboard no longer owns input'

    def image(self,stage):
        self.guard();path=Path(self.capture(stage))
        hashes=read_key_hashes(path)
        self.progress['captures'].append(dict(stage=stage,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),key_hashes=hashes))
        return hashes

    def wait(self):
        began=self.clock();deadline=began+12;index=0
        while self.clock()<deadline and index<64:
            self.guard(False)
            if self.owns_input() and self.image('ready-'+str(index))==KEY_HASHES:break
            index+=1;self.sleep(.2)
        else:raise AssertionError('Measured public Chinese keys not visible; no keys sent')
        self.progress.update(ready_capture=index,ready_wait_seconds=round(self.clock()-began,3))
        self.ready=True
        return self

    def key(self,point):
        assert self.ready,'Wait for the public keys before any action'
        self.guard();self.tap(*point);self.progress['keys_sent']+=1

    def type_nihao(self):
        assert self.request.get('text')==''
        self.wait()
        for point in PINYIN_POINTS:self.key(point)
        self.image('pinyin');self.key((339,195));self.image('selected');self.key((339,64))
        # The caller must verify the natural terminal and actual control value.
        return '\u4f60\u597d'

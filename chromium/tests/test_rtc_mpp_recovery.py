# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run actual new production methods under ASan/UBSan with task/codec boundaries mocked."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
PATCH=ROOT/'chromium/patches/0500-recover-pen-rtc-mpp-gpu-loss.patch'


def additions():
    active=False;lines=[]
    for line in PATCH.read_text().splitlines():
        if line.startswith('diff --git '):active=line.endswith('/rtc_video_decoder_adapter.cc')
        elif active and line.startswith('+') and not line.startswith('+++'):lines.append(line[1:])
    return '\n'.join(lines)


def block(source,start):
    begin=source.index(start);brace=source.index('{',begin);depth=1;end=brace+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[begin:end]


class RecoverySourceTests(unittest.TestCase):
    def test_real_methods_with_sequences_cancellation_timeout_and_stale_init(self):
        source=additions()
        begin=source.index('scoped_refptr<base::SingleThreadTaskRunner>\nRTCVideoDecoderAdapter::PenMainTaskRunner()')
        end=source.index('\n#endif',begin)
        methods=source[begin:end]
        fixture=(Path(__file__).with_name('rtc_mpp_recovery_fixture.cc')).read_text()
        init=block(source,'if (decoder_generation != decoder_generation_ || !video_decoder_)')
        drop=block(source,'if (pen_recovering_ || !video_decoder_)')
        outer=re.search(r'if \(status_ == Status::kRecovering\)\s+return DecodeResult::kOk;',source).group()
        observe=re.search(r'if \(video_decoder_ && video_decoder_->GetDecoderType\(\).*?pen_gpu_output_seen_ = true;',source,re.S).group()
        fixture=fixture.replace('PRODUCTION_METHODS',methods).replace('INIT_GUARD',init).replace('DROP_GUARD',drop).replace('OUTER_GUARD',outer).replace('OBSERVE_GPU_OUTPUT',observe)
        self.assertIn('if (BeginPenRecovery(status))',source)
        self.assertIn('&RTCVideoDecoderAdapter::Impl::OnInitializeDone, weak_decoder_this_',PATCH.read_text())
        with tempfile.TemporaryDirectory(prefix='rtc-mpp-recovery-') as directory:
            root=Path(directory);cc=root/'test.cc';binary=root/'test';cc.write_text(fixture)
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(cc),'-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=10)


if __name__=='__main__':unittest.main()

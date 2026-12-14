# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual encoder-recovery methods and guards with task/codec boundaries."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
PATCH=ROOT/'chromium/patches/0510-recover-pen-rtc-mpp-encoder-gpu-loss.patch'


def additions():
    active=False;lines=[]
    for line in PATCH.read_text().splitlines():
        if line.startswith('diff --git '):active=line.endswith('/rtc_video_encoder.cc')
        elif active and line.startswith('+') and not line.startswith('+++'):lines.append(line[1:])
    return '\n'.join(lines)


def block(source,start):
    begin=source.index(start);brace=source.index('{',begin);depth=1;end=brace+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[begin:end]


class EncoderRecoveryTests(unittest.TestCase):
    def test_actual_methods_callbacks_wait_guards_and_retained_mapping_under_sanitizers(self):
        source=additions()
        begin=source.index('scoped_refptr<base::SingleThreadTaskRunner>\nRTCVideoEncoder::PenMainTaskRunner()')
        methods=source[begin:source.index('\n#endif',begin)]
        error=block(source,'if (pen_recovering_) {\n    FailPenRecovery(pen_epoch_);\n    return;')
        error+='\n  if (BeginPenRecovery(status))\n    return;'
        self.assertIn(error,source)
        key=source.index('bool force_keyframe = frame_chunk.force_keyframe;')
        values={
            'PRODUCTION_METHODS':methods,
            'ERROR_GATE':error,
            'EVENT_VALIDITY':block(source,'bool IsValid()'),
            'INFO_GATE':block(source,'if (pen_recovering_) {\n    if (info.implementation_name'),
            'READY_GATE':block(source,'if (pen_recovering_ && !pen_recovery_info_seen_)'),
            'READY_RESULT':block(source,'if (pen_recovering_) {\n    pen_recovering_ = false;'),
            'DROP_GATE':block(source,'if (pen_recovering_) {\n    base::AutoLock lock(lock_);'),
            'RATE_CACHE':'if (pen_config_)\n    pen_rates_ = parameters;',
            'CONFIG_CACHE':block(source,'if (pen_config_) {\n    pen_config_->input_visible_size'),
            'SIZE_GATE':block(source,'if (pen_recovering_) {\n    FailPenRecovery(pen_epoch_);\n    event.Set('),
            'ABORT_GATE':'if (pen_recovering_)\n    FailPenRecovery(pen_epoch_);',
            'KEYFRAME_GATE':source[key:source.index('\n#endif',key)+len('\n#endif')],
            'RETAINED_CALLBACK':block(source,'[](scoped_refptr<base::RefCountedData<base::MappedReadOnlyRegion>>,'),
        }
        self.assertIn(values['RATE_CACHE'],source)
        self.assertEqual(source.count(values['ABORT_GATE']),2)
        fixture=Path(__file__).with_name('rtc_mpp_encoder_recovery_fixture.cc').read_text()
        for name,value in values.items():fixture=fixture.replace(name,value)
        with tempfile.TemporaryDirectory(prefix='rtc-mpp-encoder-recovery-') as temporary:
            root=Path(temporary);source_path=root/'test.cc';binary=root/'test'
            source_path.write_text(fixture)
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(source_path),'-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=10)


if __name__=='__main__':unittest.main()

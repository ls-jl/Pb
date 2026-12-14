# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile the actual toolbar entry/callback methods under ASan/UBSan."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]


def run(source=None,output=None):
    units = ('toolbar', 'gestures', 'session')
    raw = source.read_bytes() if source else b'\n'.join(
        (ROOT / f'chromium/embedder/pen_window_{unit}.cc').read_bytes() for unit in units)
    text = raw.decode()
    signatures=('void Window::SetToolbarVisible(', 'void Window::QueueCapsuleSettle(',
        'void Window::CancelToolbarVisibility(', 'void Window::ResetToolbarTouchTracking(',
        'bool Window::CanDragCapsule(', 'void Window::OnInputEvent(',
        'void Window::OnInputEventAck(', 'void Window::OnTouchEvent(',
        'void Window::RenderWidgetHostDestroyed(', 'bool Window::BeginRestart(',
        'void Window::ExpandCapsuleManually(', 'void Window::OnGestureEvent(')
    methods='\n'.join(method(text,signature) for signature in signatures)
    template=Path(__file__).with_name('toolbar_lifecycle_fixture.cc').read_text()
    with tempfile.TemporaryDirectory(prefix='pen-toolbar-lifecycle-') as directory:
        cc=Path(directory)/'test.cc';binary=cc.with_suffix('')
        cc.write_text(template.replace('PRODUCTION_METHODS',methods))
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'chromium/embedder'),str(cc),'-o',str(binary)],check=True,timeout=60)
        result=subprocess.run([str(binary)],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    report=dict(kind='actual_toolbar_lifecycle',source_sha256=hashlib.sha256(raw).hexdigest(),
        methods_sha256=hashlib.sha256(methods.encode()).hexdigest(),exit=result.returncode,
        stdout=result.stdout,stderr=result.stderr,
        limits='Actual production methods, mocked Views/Content/timers/clock; not whole-engine or GPU hardware/performance acceptance.')
    if output:
        with output.open('x') as handle:json.dump(report,handle,indent=2);handle.write('\n')
    print(json.dumps(report,indent=2));return result.returncode


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path);parser.add_argument('--output',type=Path)
    args=parser.parse_args();raise SystemExit(run(args.source,args.output))

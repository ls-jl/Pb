# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the production resume reply against mocked manager/network boundaries.

Real descriptor duplication; stale task, cancellation and shutdown gates run
under ASan/UBSan. This does not certify Chromium HTTP transport or device IO.
"""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
source=(ROOT/'chromium/embedder/pen_downloads.cc').read_text()
header=(ROOT/'chromium/embedder/pen_downloads.h').read_text()
methods = [
    'bool Active(', 'bool Strong(', 'Downloads::Job* Downloads::Find(',
    'Downloads::Job* Downloads::ByGuid(', 'void Downloads::ClearGuid(',
    'void Downloads::AssignGuid(', 'bool Downloads::AtCapacity(',
    'void Downloads::CheckDownloadAllowed(', 'void Downloads::PrepareDownloadFile(',
    'bool Downloads::AdmitResume(', 'void Downloads::Resume(', 'void Downloads::ResumePrepared(',
    'void Downloads::FailStart(', 'void Downloads::Pump(', 'void Downloads::Reject(',
    'void Downloads::Cancel(', 'void Downloads::DiscardPartial(',
    'void Downloads::Snapshot(', 'void Downloads::SampleItem(',
    'void Downloads::OnDownloadCreated(', 'void Downloads::OnDownloadUpdated(',
    'void Downloads::Pause(', 'void Downloads::Tick()', 'void Downloads::Notify(',
    'void Downloads::RefreshFiles()', 'bool Downloads::CanForgetFinished()',
    'void Downloads::ForgetFinished()', 'void Downloads::Stop(',
]
with tempfile.TemporaryDirectory(prefix='pb-download-reply-') as folder:
    path=Path(__file__).with_name('download_manager_fixture.cc')
    binary=Path(folder)/'test'
    (Path(folder)/'download_methods.inc').write_text('\n'.join(method(source,s) for s in methods))
    (Path(folder)/'download_row.inc').write_text(method(header,'struct DownloadRow {')+';')
    (Path(folder)/'download_job.inc').write_text(
        method(source,'bool CanForget() const')+'\n'+method(source,'bool CanReopen() const'))
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                    '-fno-pie','-no-pie','-I'+folder,'-I'+str(ROOT/'chromium/embedder'),
                    str(path),str(ROOT/'chromium/embedder/pen_download_files.cc'),
                    '-o',str(binary)],check=True,timeout=120)
    subprocess.run([str(binary)],check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production download admission, lifetime, queue refill, UI, persistence and directory refresh passed; transport mocked')

# Keep the scheduler regression on the same existing download-test entry point.
import runpy
runpy.run_path(str(Path(__file__).with_name('test_download_queue.py')), run_name='__main__')

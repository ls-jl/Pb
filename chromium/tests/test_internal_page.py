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
"""Production internal-page presentation and renderer methods; fake DOM/IPC.

Exercises navigation coalescing and document-bound text updates under ASan/UBSan.
Not a renderer, accessibility or device integration test.
"""
import os
import argparse
from pathlib import Path
import subprocess
import tempfile

from test_mpp_video_encoder_rates import method

root = Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--render-dir',type=Path,help='Emit production HTML with mocked navigation, for host layout inspection')
args=parser.parse_args()
if args.render_dir:args.render_dir.mkdir(parents=True,exist_ok=True)
embedder = root / 'chromium/embedder'
source = (embedder / 'pen_internal_page.cc').read_text()
fixture = Path(__file__).with_name('internal_page_fixture.cc').read_text()
for placeholder, signature in (
    ('PRODUCTION_PRESENT', 'void InternalPage::Present('),
    ('PRODUCTION_UPDATE', 'void InternalPage::UpdateRows('),
    ('PRODUCTION_LOADED', 'void InternalPage::DidStopLoading('),
    ('PRODUCTION_COMMITTED', 'void InternalPage::DidFinishNavigation('),
    ('PRODUCTION_DISPATCH', 'void InternalPage::Dispatch('),
    ('PRODUCTION_IMAGE', 'std::string InternalPage::ImageUrl('),
):
    fixture = fixture.replace(placeholder, method(source, signature))
header = (embedder / 'pen_internal_page.h').read_text()
fixture = fixture.replace('PRODUCTION_ROW', method(header, 'struct InternalPageRow') + ';\n' +
                          method(header, 'inline constexpr const char* kInternalRowKinds') + ';\n' +
                          method(header, 'inline bool InternalRowGrouped('))
delegate = (embedder / 'pen_main_delegate.cc').read_text()
receiver = '\n'.join(method(delegate, 'void ' + name + '(') for name in (
    'UpdateInternalPage', 'DidChangeScrollOffset', 'DidCreateNewDocument',
    'ScheduleVisibleRows', 'ReportVisibleRows'))
fields = delegate[delegate.index('mojo::AssociatedRemote<mojom::InternalPageHost> host_;'):
                  delegate.index('base::WeakPtrFactory<CenteredImeFrame>')]
fixture = fixture.replace('PRODUCTION_RECEIVER', receiver + '\n' + fields)
with tempfile.TemporaryDirectory(prefix='pen-internal-page-') as temporary:
    path = Path(temporary) / 'fixture.cc'
    binary = Path(temporary) / 'fixture'
    path.write_text(fixture)
    subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-I', str(embedder),
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', str(path), str(embedder/'pen_strings.cc'),
                    '-o', str(binary)], check=True, timeout=180)
    subprocess.run([str(binary),*([str(args.render_dir)] if args.render_dir else [])], check=True, timeout=15, env=dict(os.environ,
                   ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Actual internal presentation: text/structure/style/scale updates do not navigate; '
      'row roles normalized and joined into cards; '
      'native history restored, action tokens versioned, stale/non-internal documents rejected')

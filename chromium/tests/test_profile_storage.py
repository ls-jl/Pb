# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the actual storage entry/helper, with explicit Base/crypto boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

PROJECT=Path(__file__).resolve().parents[2]


def run(source,include,output):
    original=source.read_bytes();text=original.decode()
    if 'BrowserContext::Create(' in text:
        body=method(text,'std::unique_ptr<BrowserContext> BrowserContext::Create(')
    else:
        start=text.index('BrowserContext::BrowserContext(')
        body=text[start:text.index('  std::vector<',start)]+'}\n'
        body+='std::unique_ptr<BrowserContext> BrowserContext::Create(base::FilePath path,bool guest,Preferences preferences) { return std::unique_ptr<BrowserContext>(new BrowserContext(std::move(path),guest,preferences)); }'
    template=Path(__file__).with_name('profile_storage_fixture.cc').read_text()
    code=template.replace('PRODUCTION_STORAGE_ENTRY',body)
    with tempfile.TemporaryDirectory(prefix='pen-profile-storage-') as directory:
        root=Path(directory);file=root/'test.cc';binary=root/'test';file.write_text(code)
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(include),str(file),'-o',str(binary)],check=True,timeout=45)
        result=subprocess.run([str(binary),directory],text=True,capture_output=True,timeout=10,
            env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    report=dict(kind='actual_profile_storage_entry',source_sha256=hashlib.sha256(original).hexdigest(),
        guest_directory_sha256=hashlib.sha256((include/'pen_guest_directory.h').read_bytes()).hexdigest(),
        key_header_sha256=hashlib.sha256((include/'pen_cookie_key.h').read_bytes()).hexdigest(),
        exit=result.returncode,stdout=result.stdout,stderr=result.stderr,
        limits='Old constructor filesystem prologue/new factory and actual key helper execute. Base filesystem/entropy/CHECK/network/crypto boundaries are explicit mocks; not whole-engine sanitizer or hardware coverage.')
    if output:
        with output.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
    print(json.dumps(report,indent=2));return result.returncode


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,default=PROJECT/'chromium/embedder/pen_browser_context.cc')
    parser.add_argument('--include',type=Path,default=PROJECT/'chromium/embedder');parser.add_argument('--output',type=Path)
    args=parser.parse_args();raise SystemExit(run(args.source,args.include,args.output))

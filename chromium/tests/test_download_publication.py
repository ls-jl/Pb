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
"""Execute the real final-name adoption block; DownloadItem boundary mocked."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
patch=(ROOT/'chromium/patches/0920-adopt-owned-download-publication-name.patch').read_text()
added='\n'.join(line[1:] for line in patch.splitlines() if line.startswith('+') and not line.startswith('+++'))
block=method(added,'if (delegate_->OwnsDownloadFileOperations())')
fixture=r'''
#include <cassert>
#include <filesystem>
#include <string>
struct Path {
  std::filesystem::path value;
  Path()=default;Path(const char* s):value(s){}Path(std::filesystem::path s):value(std::move(s)){}
  bool empty()const{return value.empty();}
  bool ReferencesParent()const{for(const auto& part:value)if(part=="..")return true;return false;}
  Path DirName()const{return Path(value.parent_path());}Path BaseName()const{return Path(value.filename());}
  bool operator==(const Path&)const=default;
};
constexpr int DOWNLOAD_INTERRUPT_REASON_FILE_ACCESS_DENIED=13;
struct Delegate {bool owned=true;bool OwnsDownloadFileOperations(){return owned;}};
struct Item {
  Delegate owner;Delegate* delegate_=&owner;
  struct Destination {Path target_path="/downloads/file.bin";} destination_info_;
  Path current,display;int failure=0,notifications=0;
  const Path& GetTargetFilePath(){return destination_info_.target_path;}
  void SetDisplayName(Path name){display=std::move(name);}
  void InterruptAndDiscardPartialState(int reason){failure=reason;}
  void UpdateObservers(){++notifications;}
  void Finish(const Path& full_path) {
    PRODUCTION
    assert(GetTargetFilePath()==full_path);current=full_path;
  }
};
int main() {
  {Item item;item.Finish(Path("/downloads/file (1).bin"));assert(!item.failure &&
      item.current==Path("/downloads/file (1).bin") && item.display==Path("file (1).bin"));}
  for(const char* path:{"/outside/file.bin","/downloads/../outside/file.bin",""}) {
    Item item;item.Finish(Path(path));assert(item.failure==13 && item.notifications==1 &&
        item.GetTargetFilePath()==Path("/downloads/file.bin") && item.current.empty());
  }
  {Item item;item.owner.owned=false;item.Finish(Path("/downloads/file.bin"));assert(!item.failure && item.display.empty());}
}
'''
with tempfile.TemporaryDirectory(prefix='pb-download-publication-') as folder:
    path=Path(folder)/'test.cc';binary=Path(folder)/'test';path.write_text(fixture.replace('PRODUCTION',block))
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                    '-fno-pie','-no-pie',str(path),'-o',str(binary)],check=True,timeout=60)
    subprocess.run([str(binary)],check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Actual publication patch: collision target/display name adopted; external/parent paths rejected; native boundary mocked')

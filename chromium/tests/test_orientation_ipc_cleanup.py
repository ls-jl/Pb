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
"""Execute supervisor cleanup with live-rotation records and hostile entries."""
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

root=Path(__file__).resolve().parents[2]
actual=method((root/'chromium/runtime/pen-supervisor.cc').read_text(),
              'bool clearIpcDirectory(')
source=r'''
#include <string>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include <cerrno>
#include <cstring>
#include <dirent.h>
#include <cassert>
#include "cleanup.inc"
int main(int argc,char **argv) {
  assert(argc==2);const std::string path=argv[1];
  assert(!mkdir(path.c_str(),0700));int fd=open(path.c_str(),O_DIRECTORY|O_CLOEXEC);assert(fd>=0);
  for(auto name:{"orientation-state.v1","orientation-request.v1","orientation-ui-ready.v1","orientation-keyboard.v1",
                 "web-sensor-demand.v1","web-sensor-sample.v1",
                 ".web-sensor-demand.v1.1234.tmp",".web-sensor-sample.v1.5678.tmp"}) {
    int f=openat(fd,name,O_CREAT|O_EXCL|O_WRONLY,0600);assert(f>=0);close(f);
  }
  assert(clearIpcDirectory(path,fd));close(fd);
  assert(!mkdir(path.c_str(),0700));fd=open(path.c_str(),O_DIRECTORY|O_CLOEXEC);assert(fd>=0);
  assert(!symlinkat("/dev/null",fd,"orientation-state.v1"));
  assert(!clearIpcDirectory(path,fd));
  assert(!unlinkat(fd,"orientation-state.v1",0));
  assert(!symlinkat("/dev/null",fd,".web-sensor-demand.v1.999.tmp"));
  assert(!clearIpcDirectory(path,fd));assert(!unlinkat(fd,".web-sensor-demand.v1.999.tmp",0));
  int malformed=openat(fd,".web-sensor-demand.v1.user.tmp",O_CREAT|O_EXCL|O_WRONLY,0600);assert(malformed>=0);close(malformed);
  assert(!clearIpcDirectory(path,fd));assert(!unlinkat(fd,".web-sensor-demand.v1.user.tmp",0));
  int f=openat(fd,"unknown-record",O_CREAT|O_EXCL|O_WRONLY,0600);assert(f>=0);close(f);
  assert(!clearIpcDirectory(path,fd));assert(!unlinkat(fd,"unknown-record",0));
  assert(clearIpcDirectory(path,fd));close(fd);
}
'''
with tempfile.TemporaryDirectory(prefix='pen-rotation-cleanup-') as temporary:
    p=Path(temporary);(p/'cleanup.inc').write_text(actual);(p/'test.cc').write_text(source)
    subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-O1','-g',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(p),str(p/'test.cc'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test'),str(p/'ipc')],check=True)
print('orientation IPC: known receipts removed, links and unknown entries refused')

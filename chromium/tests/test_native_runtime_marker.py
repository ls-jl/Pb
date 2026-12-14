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
"""Actual supervisor marker IO: long values remain exact, bounded and nofollow."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[2]


class RuntimeMarker(unittest.TestCase):
    def test_actual_marker_file_checks(self):
        source=(PROJECT/'chromium/runtime/pen-supervisor.cc').read_text()
        start=source.index('bool runtimeMarker(')
        actual=source[start:source.index('\n}\n',start)+3]
        code='''#include <cassert>
#include <cerrno>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
'''+actual+'''
int main(int argc,char **argv) {
  assert(argc==2);std::string root=argv[1];bool on=true;
  const std::string longValue="g29p1-gles-browser-experiment-v1\\n";
  assert(runtimeMarker(root,"absent",longValue,on) && !on);
  assert(!runtimeMarker(root,"absent",std::string(65,'a'),on) && !on);
  assert(!runtimeMarker(root,"absent","",on) && !on);
  const auto write=[&](const std::string& value) {
    int fd=open((root+"/marker").c_str(),O_CREAT|O_EXCL|O_WRONLY,0600);assert(fd>=0);
    assert(::write(fd,value.data(),value.size())==(ssize_t)value.size());assert(!close(fd));
  };
  write(longValue);assert(runtimeMarker(root,"marker",longValue,on) && on);
  assert(!runtimeMarker(root,"marker",longValue.substr(0,16),on) && !on);
  assert(!chmod((root+"/marker").c_str(),0666));
  assert(!runtimeMarker(root,"marker",longValue,on) && !on);
  assert(!unlink((root+"/marker").c_str()));
  write(longValue+"extra");assert(!runtimeMarker(root,"marker",longValue,on) && !on);
  assert(!unlink((root+"/marker").c_str()));
  write("native-v1\\n");assert(runtimeMarker(root,"marker","native-v1\\n",on) && on);
  assert(!symlink("marker",(root+"/link").c_str()));
  assert(!runtimeMarker(root,"link","native-v1\\n",on) && !on);
}
'''
        with tempfile.TemporaryDirectory(prefix='pen-runtime-marker-') as temporary:
            root=Path(temporary);cc=root/'test.cc';cc.write_text(code);binary=root/'test'
            subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-pie','-no-pie',str(cc),'-o',str(binary)],check=True,timeout=30)
            subprocess.run([str(binary),str(root)],check=True,timeout=10,env={**os.environ,
                'ASAN_OPTIONS':'halt_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'})


if __name__=='__main__':unittest.main()

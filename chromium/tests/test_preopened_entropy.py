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
"""Run the actual entropy patch with real Linux device descriptors."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]


class EntropyTests(unittest.TestCase):
    def test_actual_zygote_mapping_adjusts_embedder_keys_not_native_sandbox_fd(self):
        patch=(ROOT/'chromium/patches/0850-delegate-preopened-kernel-entropy.patch').read_text()
        tail=patch.split('@@ -327,10 +327,14 @@',1)[1]
        body='\n'.join(line[1:] for line in tail.splitlines() if line.startswith((' ','+')))
        body=body[body.index('  std::unique_ptr'):]
        program=r'''
#include <cassert>
#include <memory>
#include <utility>
#include <vector>
namespace base {struct GlobalDescriptors {static constexpr int kBaseDescriptor=3;};}
struct Command{};
struct PosixFileDescriptorInfo {
  std::vector<std::pair<int,int>> pairs;
  void Share(int key,int fd){pairs.emplace_back(fd,key);}
  auto GetMappingWithIDAdjustment(int n){auto result=pairs;for(auto& p:result)p.second+=n;return result;}
};
struct PosixFileDescriptorInfoImpl {static auto* Create(){return new PosixFileDescriptorInfo;}};
struct Browser {
  void GetAdditionalMappedFilesForChildProcess(const Command&,int id,PosixFileDescriptorInfo* f){
    assert(id==-1);f->Share(200,99);
  }
};
struct Client {Browser b;Browser* browser(){return &b;}} client;
auto* GetContentClient(){return &client;}
struct SandboxHostLinux {
  static SandboxHostLinux* GetInstance(){static SandboxHostLinux s;return &s;}
  int GetChildSocket(){return 45;}
};
int GetSandboxFD(){return 5;}
struct ZygoteHostImpl {
  static ZygoteHostImpl* GetInstance(){static ZygoteHostImpl z;return &z;}
  int LaunchZygote(Command*,int*,std::vector<std::pair<int,int>> mappings){
    assert(mappings.size()==2);
    assert(mappings[0]==std::make_pair(99,203));
    assert(mappings[1]==std::make_pair(45,5));return 7;
  }
};
int Launch(Command* cmd_line,int* control_fd){
BODY
int main(){Command command;int fd=0;assert(Launch(&command,&fd)==7);}
'''.replace('BODY',body)
        with tempfile.TemporaryDirectory(prefix='pb-zygote-entropy-') as temporary:
            source=Path(temporary)/'test.cc';binary=source.with_suffix('')
            source.write_text(program)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(source),'-o',str(binary)],
                check=True,timeout=45)
            subprocess.run([str(binary)],check=True,timeout=10)

    def test_kernel_source_validation_copy_ownership_and_one_time_init(self):
        patch=(ROOT/'chromium/patches/0850-delegate-preopened-kernel-entropy.patch').read_text()
        text='\n'.join(line[1:] for line in patch.splitlines()
                       if line.startswith((' ','+')) and not line.startswith('+++'))
        functions=method(text,'int OpenURandom() {')+'\n'+method(text,'bool SetUrandomFDForSandbox(int fd) {')
        program=r'''
#include <atomic>
#include <cassert>
#include <cerrno>
#include <dirent.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/wait.h>
#include <unistd.h>
static constexpr int kOpenFlags=O_RDONLY|O_CLOEXEC;
std::atomic<int> g_preopened_urandom{-1};
int opens=0;bool deny=false;
int NodeOpen(const char* name,int flags){++opens;if(deny){errno=EACCES;return -1;}return open(name,flags);}
#define HANDLE_EINTR(call) (call)
#define open NodeOpen
FUNCTIONS
#undef open
int Count(){DIR* d=opendir("/proc/self/fd");assert(d);int n=0;while(readdir(d))++n;closedir(d);return n;}
void Read(int fd){unsigned char data[32];assert(read(fd,data,sizeof(data))==sizeof(data));}
void Case(int mode){
  int source=open("/dev/urandom",O_RDONLY|O_CLOEXEC);assert(source>=0);
  if(mode==0){
    assert(!SetUrandomFDForSandbox(-1));
    for(const char* name:{"/dev/null","/dev/zero","/etc/hosts"}){
      int wrong=open(name,O_RDONLY);assert(wrong>=0);assert(!SetUrandomFDForSandbox(wrong));close(wrong);
    }
    int writable=open("/dev/urandom",O_RDWR);assert(writable>=0);
    assert(!SetUrandomFDForSandbox(writable));close(writable);
    int pipefd[2];assert(!pipe(pipefd));assert(!SetUrandomFDForSandbox(pipefd[0]));close(pipefd[0]);close(pipefd[1]);
    assert(SetUrandomFDForSandbox(source));close(source);
    deny=true;int delegated=OpenURandom();assert(delegated>=0 && opens==0);
    assert(fcntl(delegated,F_GETFD)&FD_CLOEXEC);Read(delegated);
    int before=Count();for(int n=0;n<1024;++n)assert(!SetUrandomFDForSandbox(delegated));
    assert(before==Count());close(delegated);
  }else{
    int original=OpenURandom();assert(original>=0 && opens==1);
    assert(!SetUrandomFDForSandbox(source));Read(original);close(original);close(source);
  }
}
int main(){for(int n=0;n<2;++n){pid_t child=fork();assert(child>=0);if(!child){Case(n);_exit(0);}
  int status=0;assert(waitpid(child,&status,0)==child);assert(WIFEXITED(status)&&WEXITSTATUS(status)==0);}}
'''.replace('#include <atomic>','#include <atomic>\n#include <initializer_list>').replace('FUNCTIONS',functions)
        with tempfile.TemporaryDirectory(prefix='pb-preopened-entropy-') as temporary:
            source=Path(temporary)/'test.cc';binary=source.with_suffix('')
            source.write_text(program)
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(source),'-o',str(binary)],
                check=True,timeout=45)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))


if __name__=='__main__':unittest.main()

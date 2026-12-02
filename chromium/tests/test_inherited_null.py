"""Exercise the actual launch-patch block, including denied device-node opens."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
PATCH=ROOT/'chromium/patches/0840-inherited-null-for-nonroot-child-launch.patch'


class InheritedNullTests(unittest.TestCase):
    def test_real_fd_validation_and_failure_paths(self):
        lines=PATCH.read_text().split('@@ -402,5 +407,20 @@',1)[1].splitlines()[1:]
        code='\n'.join(line[1:] for line in lines if line.startswith((' ','+')))
        start=code.index('base::ScopedFD null_fd')
        end=code.index('      if (!null_fd.is_valid())',start)
        block=code[start:end]
        program=r'''
#include <cassert>
#include <cerrno>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>
namespace base {
class ScopedFD {
 public:
  explicit ScopedFD(int fd):fd_(fd){}
  ~ScopedFD(){if(fd_>=0)close(fd_);}
  bool is_valid()const{return fd_>=0;}
  int get()const{return fd_;}
  void reset(int fd){if(fd_>=0)close(fd_);fd_=fd;}
 private:int fd_;
};
}
int denied=0;
int NodeOpen(const char* path,int flags){
  if(denied){errno=denied;return -1;}return open(path,flags);
}
#define open NodeOpen
#define HANDLE_EINTR(call) (call)
#define BUILDFLAG(flag) 1
bool Select(){
BLOCK
  if(!null_fd.is_valid())return false;
  struct stat info{};
  assert(!fstat(null_fd.get(),&info));
  assert(S_ISCHR(info.st_mode) && major(info.st_rdev)==1 && minor(info.st_rdev)==3);
  char c=0;assert(read(null_fd.get(),&c,1)==0);
  if(denied)assert(fcntl(null_fd.get(),F_GETFD)&FD_CLOEXEC);
  return true;
}
#undef open
void Stdin(const char* path,int mode){int fd=open(path,mode);assert(fd>=0);assert(dup2(fd,0)==0);if(fd)close(fd);}
int main(){
  Stdin("/dev/null",O_RDONLY);
  denied=0;assert(Select());
  for(int error:{EACCES,EPERM}){denied=error;assert(Select());}
  denied=EMFILE;assert(!Select());
  denied=EACCES;
  Stdin("/dev/null",O_WRONLY);assert(!Select());
  Stdin("/dev/zero",O_RDONLY);assert(!Select());
  int ends[2];assert(!pipe(ends));assert(dup2(ends[0],0)==0);close(ends[0]);close(ends[1]);assert(!Select());
  Stdin("/etc/hosts",O_RDONLY);assert(!Select());
  close(0);assert(!Select());
}
'''.replace('#include <cassert>','#include <cassert>\n#include <initializer_list>').replace('BLOCK',block)
        with tempfile.TemporaryDirectory(prefix='pb-inherited-null-') as temporary:
            source=Path(temporary)/'test.cc';binary=Path(temporary)/'test'
            source.write_text(program)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-O1','-g',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(source),'-o',str(binary)],
                check=True,timeout=45)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))


if __name__=='__main__':unittest.main()

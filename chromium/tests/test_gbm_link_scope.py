#!/usr/bin/env python3
"""Exercise the real compatibility shim through RTLD_LOCAL and global vendor scope."""
import os
import subprocess
import tempfile
from pathlib import Path

project = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(dir='/srv/chromium-build/chromium-pen/build', prefix='gbm-scope-test-') as temp:
    root = Path(temp)
    (root / 'vendor.c').write_text('''#include <unistd.h>
static int device;
void *gbm_create_device(int fd) { device = fd; return &device; }
int gbm_device_get_fd(void *p) { return dup(*(int *)p); }
void gbm_device_destroy(void *p) { (void)p; }
''')
    (root / 'backend.c').write_text('''#include <fcntl.h>
#include <unistd.h>
extern void *gbm_create_device(int);
extern int gbm_device_get_fd(void *);
extern void gbm_device_destroy(void *);
int probe(void) {
  int fd = open("/dev/null", O_RDONLY); void *d = gbm_create_device(fd);
  if (!d) { close(fd); return 1; }
  for (int i=0;i<500;i++) if (gbm_device_get_fd(d) != fd) return 2;
  gbm_device_destroy(d);
  int valid = fcntl(fd, F_GETFD) >= 0; close(fd); return valid ? 0 : 3;
}
''')
    (root / 'main.c').write_text('''#include <dlfcn.h>
#include <stdlib.h>
int main(int argc,char **argv) {
  if(argc!=3)return 9; void *h=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);
  if(!h)return 8; int (*probe)(void)=dlsym(h,"probe"); if(!probe)return 7;
  int result=probe(); dlclose(h); return result==atoi(argv[2]) ? 0 : 6;
}
''')
    commands = [
        ['cc', '-shared', '-fPIC', str(root / 'vendor.c'), '-Wl,-soname,libvendor.so', '-o', str(root / 'libvendor.so')],
        ['cc', '-shared', '-fPIC', str(root / 'backend.c'), '-L' + str(root), '-lvendor', '-o', str(root / 'backend.so')],
        ['cc', '-shared', '-fPIC', str(project / 'chromium/gpu/mali-gbm-compat.c'), '-ldl', '-lpthread', '-o', str(root / 'shim.so')],
        ['cc', str(root / 'main.c'), '-ldl', '-o', str(root / 'main')],
    ]
    for command in commands:
        subprocess.run(command, check=True)
    env = dict(os.environ, LD_LIBRARY_PATH=str(root), LD_PRELOAD=str(root / 'shim.so'))
    subprocess.run([str(root / 'main'), str(root / 'backend.so'), '1'], env=env, check=True)
    env['LD_PRELOAD'] += ':' + str(root / 'libvendor.so')
    subprocess.run([str(root / 'main'), str(root / 'backend.so'), '0'], env=env, check=True)
print('real GBM shim: local-scope failure and global-vendor/fd-ownership success verified')

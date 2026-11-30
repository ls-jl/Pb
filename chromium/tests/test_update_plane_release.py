"""Real C backend receipt writer: private ownership, success-only and one-shot."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CODE = r'''
#define _GNU_SOURCE
#include "pen-plane-release.h"
#include <assert.h>
#include <stdlib.h>
int main(void) {
  char dir[]="/tmp/pen-plane-release-XXXXXX";assert(mkdtemp(dir));
  const char *session="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
  assert(!pen_write_plane_release(dir,session,"1",false));
  assert(!pen_write_plane_release(dir,session,"0",true));
  assert(!pen_write_plane_release(dir,"foreign","1",true));
  assert(!chmod(dir,0755));assert(!pen_write_plane_release(dir,session,"1",true));
  assert(!chmod(dir,0700));assert(pen_write_plane_release(dir,session,"1",true));
  assert(!pen_write_plane_release(dir,session,"1",true));
  int parent=open(dir,O_DIRECTORY|O_RDONLY);assert(parent>=0);
  int fd=openat(parent,"plane-release",O_RDONLY);assert(fd>=0);
  struct stat st;assert(!fstat(fd,&st)&&(st.st_mode&07777)==0600);
  char text[128],expected[128];ssize_t n=read(fd,text,sizeof(text)-1);assert(n>0);text[n]=0;
  snprintf(expected,sizeof(expected),"%s\n1\n%ld\nreleased",session,(long)getpid());
  assert(!strcmp(text,expected));close(fd);assert(!unlinkat(parent,"plane-release",0));
  close(parent);assert(!rmdir(dir));return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='pen-update-plane-test-') as scratch:
    source = Path(scratch)/'plane.c'
    source.write_text(CODE)
    binary = source.with_suffix('')
    subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O1', '-g',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                    '-I'+str(ROOT/'chromium/shared'), str(source), '-o', str(binary)],
                   check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=15)
    print('Actual plane release C writer: failed/unknown cleanup denied, private one-shot ACK passed')

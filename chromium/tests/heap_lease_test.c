/* SPDX-License-Identifier: GPL-2.0-only */
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/dma-buf.h>
#include <linux/dma-heap.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#include <dirent.h>
#include <poll.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include <drm_fourcc.h>

static int opened, closed, ioctls, polls, reads;
static unsigned int deadline;
static int fake_open(const char *path, int flags, ...)
{
    assert(!strcmp(path,"/dev/dma_heap/system") && flags & O_NOFOLLOW && !opened);
    ++opened;return 17;
}
static int fake_fstat(int fd, struct stat *info) { assert(fd==17);memset(info,0,sizeof(*info));info->st_mode=S_IFCHR;return 0; }
static int fake_close(int fd) { assert(fd==17 && !closed);++closed;return 0; }
static unsigned int fake_alarm(unsigned int seconds) { deadline=seconds;return 0; }
static long fake_sysconf(int name) { assert(name==_SC_PAGESIZE);return 4096; }
static int fake_ioctl(int fd, unsigned long request, ...) { (void)fd;(void)request;++ioctls;abort(); }
static int fake_poll(struct pollfd *input, nfds_t count, int timeout)
{
    assert(count==1 && input->fd==STDIN_FILENO && timeout==-1);++polls;
    const char *mode=getenv("PEN_LEASE_CASE");
    if(mode && !strcmp(mode,"error")) {errno=EIO;return -1;}
    input->revents=mode && !strcmp(mode,"hup")?POLLHUP:POLLIN;return 1;
}
static ssize_t fake_read(int fd, void *buffer, size_t count)
{
    assert(fd==STDIN_FILENO && count==1);++reads;
    const char *mode=getenv("PEN_LEASE_CASE");
    if(mode && !strcmp(mode,"eof"))return 0;
    *(char *)buffer=mode && !strcmp(mode,"bad")?'x':'s';return 1;
}
#define main actual_probe_main
#define open fake_open
#define fstat fake_fstat
#define close fake_close
#define alarm fake_alarm
#define sysconf fake_sysconf
#define ioctl fake_ioctl
#define poll fake_poll
#define read fake_read
#include "../../tools/diagnostics/pen_dma_heap_probe.c"
#undef main
#undef open
#undef fstat
#undef close
#undef alarm
#undef sysconf
#undef ioctl
#undef poll
#undef read
static void summary(void)
{
    printf("{\"opened\":%d,\"closed\":%d,\"ioctls\":%d,\"polls\":%d,\"reads\":%d,\"deadline\":%u}\n",
        opened,closed,ioctls,polls,reads,deadline);
}
int main(int argc,char **argv) { assert(!atexit(summary));return actual_probe_main(argc,argv); }

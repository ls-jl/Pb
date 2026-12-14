// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
/*
 * Gsensor lease protocol adapted from Camera's sensor_guard.cpp. EOF on the
 * owning platform's pipe restores only reporting enabled by this helper.
 */
#define _GNU_SOURCE
#include "../shared/pen-orientation.h"
#include "../shared/pen-orientation-sensor-protocol.h"
#include <errno.h>
#include <dirent.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

static int report_state(const char *path)
{
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    char value[16]={0};ssize_t n=fd<0?-1:read(fd,value,sizeof(value)-1);
    if(fd>=0)close(fd);
    return n>0 && (value[0]=='0' || value[0]=='1')?value[0]-'0':-1;
}
static bool report_set(const char *path,int state)
{
    int fd=open(path,O_WRONLY|O_NOFOLLOW|O_CLOEXEC);
    char value=(char)('0'+state);
    bool ok=fd>=0 && write(fd,&value,1)==1;
    if(fd>=0)close(fd);
    return ok;
}
static bool sample_read(const char *path,struct pen_orientation_sample *sample)
{
    char text[256]={0},tail;int x,y,z;
    int fd=open(path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    ssize_t n=fd>=0?read(fd,text,sizeof(text)-1):-1;
    if(fd>=0)close(fd);
    if(n<=0 || n==(ssize_t)sizeof(text)-1 || sscanf(text,"x=%d;y=%d;z=%d %c",&x,&y,&z,&tail)!=3 ||
       x < -32768 || x > 32767 || y < -32768 || y > 32767 || z < -32768 || z > 32767)return false;
    struct timespec now;
    if(clock_gettime(CLOCK_MONOTONIC,&now))return false;
    *sample=(struct pen_orientation_sample){x,y,z,1,(uint64_t)now.tv_sec*1000000000u+now.tv_nsec};
    return true;
}
static int report_error(int result)
{
    struct pen_orientation_sample sample={0};
    sample.valid=PEN_ORIENTATION_SAMPLE_ERROR|pen_orientation_sensor_for_exit(result);
    (void)send(STDOUT_FILENO,&sample,sizeof(sample),MSG_NOSIGNAL|MSG_DONTWAIT);
    return result;
}
int main(int argc,char **argv)
{
    const char *report="/sys/kernel/gsensor/report_active",*axis="/sys/kernel/gsensor/axis_data";
    const char *lock_path="/tmp/miniapp-camera-sensor.lock";
#ifdef PEN_ORIENTATION_SENSOR_TEST
    if(argc==4){report=argv[1];axis=argv[2];lock_path=argv[3];}
#else
    (void)argv;if(argc!=1)return 2;
#endif
    DIR *fds=opendir("/proc/self/fd");
    if(!fds)return 2;
    struct dirent *entry;
    while((entry=readdir(fds))) {
        int fd=atoi(entry->d_name);
        if(fd>2 && fd!=dirfd(fds))close(fd);
    }
    closedir(fds);
    int lock=open(lock_path,O_CREAT|O_RDWR|O_NOFOLLOW|O_CLOEXEC,0600);
    struct stat st;
    if(lock<0 || fstat(lock,&st) || !S_ISREG(st.st_mode) || st.st_uid!=geteuid() || st.st_nlink!=1 ||
        flock(lock,LOCK_EX|LOCK_NB)) {if(lock>=0)close(lock);return report_error(3);}
    int original=report_state(report);
    bool owned=original==0;
    if(original<0 || (owned && !report_set(report,1)) || report_state(report)!=1){
        if(owned)report_set(report,0);
        close(lock);return report_error(4);
    }
    unsigned failures=0;int result=0;
    for(;;) {
        struct pollfd control={STDIN_FILENO,POLLIN|POLLHUP,0};
        int rc=poll(&control,1,failures?200:0);
        if(rc<0 && errno==EINTR)continue;
        if(rc<0 || control.revents)break;
        struct pen_orientation_sample sample={0};
        if(!sample_read(axis,&sample)) {
            if(++failures>=3){result=5;break;}
        } else {
            failures=0;
            if(send(STDOUT_FILENO,&sample,sizeof(sample),MSG_NOSIGNAL|MSG_DONTWAIT)<0 && errno!=EAGAIN)break;
        }
        control.revents=0;
        rc=poll(&control,1,200);
        if((rc<0 && errno!=EINTR) || control.revents)break;
    }
    if(owned && report_state(report)==1 && !report_set(report,0))result=6;
    close(lock);return result?report_error(result):0;
}

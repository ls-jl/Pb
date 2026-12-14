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
 * Test-only real guard lease and error transport. Never packaged in the app.
 */
#define _GNU_SOURCE
#include "../../chromium/shared/pen-orientation-sensor-protocol.h"
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <spawn.h>
#include <stdio.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

struct guard {pid_t pid;int control,samples;};
static int reporting(void)
{
    char text[16]={0};int fd=open("/sys/kernel/gsensor/report_active",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    ssize_t n=fd>=0?read(fd,text,sizeof(text)-1):-1;
    if(fd>=0)close(fd);
    return n>0 && (text[0]=='0' || text[0]=='1')?text[0]-'0':-1;
}
static int start(struct guard *g,const char *helper)
{
    int control[2],samples[2];
    if(pipe2(control,O_CLOEXEC))return -1;
    if(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,samples)){
        close(control[0]);close(control[1]);return -1;
    }
    posix_spawn_file_actions_t actions;posix_spawn_file_actions_init(&actions);
    posix_spawn_file_actions_adddup2(&actions,control[0],0);
    posix_spawn_file_actions_adddup2(&actions,samples[1],1);
    char *args[]={(char *)helper,NULL},*env[]={"PATH=/usr/bin:/bin",NULL};
    pid_t pid=-1;int rc=posix_spawn(&pid,helper,&actions,NULL,args,env);
    posix_spawn_file_actions_destroy(&actions);close(control[0]);close(samples[1]);
    if(rc){close(control[1]);close(samples[0]);errno=rc;return -1;}
    *g=(struct guard){pid,control[1],samples[0]};return 0;
}
static int packet(struct guard *g,struct pen_orientation_sample *sample)
{
    struct pollfd p={g->samples,POLLIN,0};int rc;
    do {rc=poll(&p,1,3000);} while(rc<0 && errno==EINTR);
    return rc>0 && recv(g->samples,sample,sizeof(*sample),MSG_TRUNC)==sizeof(*sample)?0:-1;
}
static int reap(struct guard *g)
{
    int status;
    for(unsigned i=0;i<120;++i){
        pid_t result=waitpid(g->pid,&status,WNOHANG);
        if(result==g->pid){g->pid=-1;return WIFEXITED(status)?WEXITSTATUS(status):-1;}
        if(result<0 && errno!=EINTR)return -1;
        struct timespec delay={0,25000000};nanosleep(&delay,NULL);
    }
    return -1;
}
static void close_guard(struct guard *g)
{
    if(g->control>=0){close(g->control);g->control=-1;}
    if(g->pid>0)(void)reap(g);
    if(g->samples>=0){close(g->samples);g->samples=-1;}
}
int main(int argc,char **argv)
{
    if(argc!=2 || argv[1][0]!='/')return 2;
    int before=reporting(),result=1,code=-1;unsigned error=0;
    struct guard first={-1,-1,-1},busy={-1,-1,-1};
    struct pen_orientation_sample sample={0};
    if(before<0 || start(&first,argv[1]) || packet(&first,&sample) || sample.valid!=1 || reporting()!=1)goto done;
    if(start(&busy,argv[1]))goto done;
    code=reap(&busy); /* Deliberately consume SIGCHLD status before the packet. */
    if(packet(&busy,&sample))goto done;
    error=pen_orientation_sample_error(&sample);
    if(code!=3 || error!=PEN_SENSOR_BUSY || reporting()!=1)goto done;
    close_guard(&first);
    if(reporting()==before)result=0;
done:
    close_guard(&busy);close_guard(&first);
    printf("{\"passed\":%s,\"report_before\":%d,\"report_after\":%d,\"busy_status\":%u,\"busy_exit\":%d}\n",
        result?"false":"true",before,reporting(),error,code);
    return result;
}

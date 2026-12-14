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
 * Deliberately invalid private peer, never a runtime or hardware probe.
 */
#define _GNU_SOURCE
#include "../platform/pen-alpha-wire.h"
#include "../platform/pen-time.h"
#include <fcntl.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/prctl.h>
#include <time.h>
#ifndef ALPHA_FAULT
#define ALPHA_FAULT 0
#endif
int main(void)
{
    pid_t parent=getppid();
    if(parent<=1 || prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent)return 2;
    for(;;){
        struct pen_alpha_request r;int fds[2];unsigned count=0;
        ssize_t bytes=pen_copy_receive(3,&r,sizeof(r),fds,&count);
        if(!bytes && !count)return 0;
        if(bytes!=sizeof(r) || count!=1)return 3;
        struct timespec stamp;uint64_t received,completed;
        if(!pen_time_now(&stamp,&received))return 8;
        if(ALPHA_FAULT==12){
            char ready=0;
            while(!ready){
                if(pread(fds[0],&ready,1,0)!=1)return 7;
                struct timespec delay={0,1000000};if(!ready)nanosleep(&delay,NULL);
            }
        }
        close(fds[0]);
        if(ALPHA_FAULT==1 || (ALPHA_FAULT==11 && r.sequence>1)){
            struct timespec delay={1,0};nanosleep(&delay,NULL);return 0;
        }
        if(ALPHA_FAULT==2)return 0;
        if(!pen_time_now(&stamp,&completed))return 8;
        struct pen_alpha_reply reply={.magic=PEN_ALPHA_MAGIC,.version=PEN_ALPHA_VERSION,.sequence=r.sequence,
            .timing={.received_ns=received,.mapped_ns=completed,.synced_ns=completed,.scanned_ns=completed,
                .ended_ns=completed,.completed_ns=completed}};
        if(ALPHA_FAULT==3)reply.sequence=0;
        if(ALPHA_FAULT==4)reply.covered=2;
        if(ALPHA_FAULT==5)reply.reserved=1;
        if(ALPHA_FAULT==6)reply.scan_ns=UINT64_MAX;
        if(ALPHA_FAULT==7)reply.magic=PEN_COPY_MAGIC;
        if(ALPHA_FAULT==8)reply.version=1;
        if(ALPHA_FAULT==13)reply.timing.received_ns=0;
        if(ALPHA_FAULT==14)reply.timing.mapped_ns=received-1;
        if(ALPHA_FAULT==15)reply.timing.synced_ns=received-1;
        if(ALPHA_FAULT==16)reply.timing.scanned_ns=received-1;
        if(ALPHA_FAULT==17)reply.timing.ended_ns=received-1;
        if(ALPHA_FAULT==18)reply.timing.completed_ns=received-1;
        if(ALPHA_FAULT==19)reply.timing.cpu_ns=UINT64_MAX-1;
        if(ALPHA_FAULT==20)reply.scan_ns=1;
        if(ALPHA_FAULT==21){
            reply.timing.received_ns=reply.timing.mapped_ns=reply.timing.synced_ns=reply.timing.scanned_ns=
                reply.timing.ended_ns=reply.timing.completed_ns=UINT64_MAX;
        }
        int fd=open("/dev/null",O_RDONLY|O_CLOEXEC);
        ssize_t result=pen_copy_send(3,&reply,sizeof(reply)-(ALPHA_FAULT==9),&fd,ALPHA_FAULT==10);
        close(fd);if(result<=0)return 4;
        if(ALPHA_FAULT!=11 && ALPHA_FAULT!=12)return 0;
    }
}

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
 * Invoke in an owned tmpfs directory with an empty assets path, the packaged
 * worker renamed "worker", and a fixture consent epoch. No real credentials.
 */
#include <fcntl.h>
#include <stdint.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

int main(void) {
    int grant=open("auto-network.v1",O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
    if(grant<0 || write(grant,"allow",5)!=5 || close(grant))return 10;
    int pair[2],status;
    if(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair))return 2;
    pid_t child=fork();if(child<0)return 3;
    if(!child){
        char work[4096];
        if(dup2(pair[1],0)!=0 || !getcwd(work,sizeof(work)))_exit(4);
        execl("./worker","worker",work,"/nonexistent-pen-offline-fixture",
            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",(char*)0);
        _exit(5);
    }
    close(pair[1]);
    if(waitpid(child,&status,0)!=child || status)return 6;
    struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))return 7;
    uint64_t ns=(uint64_t)t.tv_sec*1000000000+t.tv_nsec;
    if(send(pair[0],&ns,sizeof(ns),MSG_NOSIGNAL)!=sizeof(ns))return 8;
    for(int i=0;i<100 && access("launch-input.v1",F_OK);++i)usleep(50000);
    if(access("launch-input.v1",F_OK))return 9;
    usleep(800000);close(pair[0]);
    for(int i=0;i<100 && !access("launch-input.v1",F_OK);++i)usleep(50000);
    return !access("launch-input.v1",F_OK);
}

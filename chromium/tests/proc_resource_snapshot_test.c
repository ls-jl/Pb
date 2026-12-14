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
#define _GNU_SOURCE
#include <assert.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
static unsigned links, clocks;
static int fault;
static int controlled_actor;
static char replacement_stat[4096];
static ssize_t controlled_link(int directory, const char *name, char *data, size_t size)
{
    if (++links == 2 && fault == 1) { const char changed[]="/changed/executable"; assert(size>sizeof(changed)); memcpy(data,changed,sizeof(changed)-1);return sizeof(changed)-1; }
    return readlinkat(directory,name,data,size);
}
static int controlled_clock(clockid_t id, struct timespec *now)
{
    ++clocks;
    if (fault==2) { errno=EIO;return -1; }
    int result=clock_gettime(id,now);
    if (!result && clocks==2 && fault>=5) {
        const char command[]="pen_browser\0--type=gpu-process\0";
        const char *name=fault==6?"cmdline":"stat";
        const char *data=fault==6?command:replacement_stat;
        size_t length=fault==6?sizeof(command)-1:strlen(data);
        int fd=openat(controlled_actor,name,O_WRONLY|O_TRUNC);assert(fd>=0);
        assert(write(fd,data,length)==(ssize_t)length && !close(fd));
    }
    if (!result && clocks>1 && fault==3) now->tv_sec+=3;
    if (!result && clocks>1 && fault==4) now->tv_sec=0;
    return result;
}
#define RESOURCE_NO_MAIN
#define RESOURCE_CLOCK controlled_clock
#define RESOURCE_READLINKAT controlled_link
#include "../../tools/diagnostics/pen_proc_resource_snapshot.c"
static unsigned fds(void)
{
    DIR *directory=opendir("/proc/self/fd");assert(directory);unsigned count=0;struct dirent *entry;
    while ((entry=readdir(directory))) count+=entry->d_name[0]!='.';
    assert(!closedir(directory));return count;
}
static void put(int directory,const char *name,const char *data,size_t size)
{
    int fd=openat(directory,name,O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW,0600);assert(fd>=0);
    assert(write(fd,data,size)==(ssize_t)size && !close(fd));
}
static void stat_line(char *data,size_t capacity,char state,const char *birth,const char *user)
{
    size_t used=(size_t)snprintf(data,capacity,"42 (unit ) actor) %c",state);
    for (unsigned field=4;field<=52;++field) used+=(size_t)snprintf(data+used,capacity-used," %s",field==14?user:field==22?birth:"0");
    assert(used+2<capacity);strcat(data,"\n");
}
int main(int argc,char **argv)
{
    assert(argc==3);
    int proc=open(argv[1],O_RDONLY|O_DIRECTORY),root=open(argv[2],O_RDONLY|O_DIRECTORY);assert(proc>=0 && root>=0);
    int actor=openat(proc,"42",O_RDONLY|O_DIRECTORY);assert(actor>=0);
    controlled_actor=actor;
    char data[4096];struct resource_identity id;
    stat_line(data,sizeof(data),'S',"99","123");assert(!resource_stat_parse(data,42,&id));assert(id.birth==99 && id.ticks==123);
    for (unsigned i=0;i<4;++i) {
        stat_line(data,sizeof(data),i==0?'T':'S',i==1?"0":i==2?"bad":"99",i==3?"-1":"0");
        assert(resource_stat_parse(data,42,&id)==-1);
    }
    uint64_t number;assert(!resource_decimal("01",&number) && !resource_decimal("18446744073709551616",&number));
    const char good[]="Pss: 100 kB\nRss: 120 kB\nSwap: 0 kB\nSwapPss: 0 kB\n";
    const char command[]="pen_browser\0--type=renderer\0https://private.invalid/SECRET\0";
    put(actor,"smaps_rollup",good,sizeof(good)-1);put(actor,"cmdline",command,sizeof(command)-1);
    stat_line(data,sizeof(data),'S',"99","123");put(actor,"stat",data,strlen(data));
    struct resource_snapshot *snapshot=calloc(1,sizeof(*snapshot));assert(snapshot);
    unsigned pids[]={42,43};unsigned baseline=fds();
    for (unsigned i=0;i<32;++i) {
        links=clocks=0;assert(!resource_collect(proc,root,argv[2],pids,2,snapshot));
        assert(snapshot->count==1 && snapshot->foreign==1 && !strcmp(snapshot->rows[0].role,"renderer"));
        assert(snapshot->rows[0].memory[0]==100 && snapshot->available==300000);
        resource_clear(snapshot);assert(fds()==baseline);
    }
    for (int i=1;i<=8;++i) {
        stat_line(data,sizeof(data),'S',"99","123");put(actor,"stat",data,strlen(data));
        put(actor,"cmdline",command,sizeof(command)-1);
        stat_line(replacement_stat,sizeof(replacement_stat),i==8?'T':'S',i==5?"100":"99",i==7?"122":"123");
        fault=i;links=clocks=0;assert(resource_collect(proc,root,argv[2],pids,1,snapshot)==-1);
        assert(!snapshot->count && fds()==baseline);
    }
    fault=0;
    stat_line(data,sizeof(data),'S',"99","123");put(actor,"stat",data,strlen(data));
    put(actor,"cmdline",command,sizeof(command)-1);
    char flattened[PATH_MAX+128];
    int length=snprintf(flattened,sizeof(flattened),"%s/pen_browser --type=renderer --private-url=SECRET",argv[2]);
    assert(length>0 && (size_t)length<sizeof(flattened));
    put(actor,"cmdline",flattened,(size_t)length+1);links=clocks=0;
    assert(!resource_collect(proc,root,argv[2],pids,1,snapshot));
    assert(!strcmp(snapshot->rows[0].role,"renderer"));resource_clear(snapshot);assert(fds()==baseline);
    length=snprintf(flattened,sizeof(flattened),"%s/pen_browser --type=renderer --type=gpu-process",argv[2]);
    put(actor,"cmdline",flattened,(size_t)length+1);links=clocks=0;
    assert(resource_collect(proc,root,argv[2],pids,1,snapshot)==-1 && fds()==baseline);
    length=snprintf(flattened,sizeof(flattened),"%s/pen_browser --type=renderer",argv[2]);
    const char extra[]="--type=gpu-process";
    memcpy(flattened+length+1,extra,sizeof(extra));
    put(actor,"cmdline",flattened,(size_t)length+1+sizeof(extra));links=clocks=0;
    assert(resource_collect(proc,root,argv[2],pids,1,snapshot)==-1 && fds()==baseline);
    put(actor,"cmdline",command,sizeof(command)-1);
    const char *bad[]={"Pss: -1 kB\n", "Pss: 1 MB\n", "Pss: 1 kB\nPss: 2 kB\n", "Pss: 18446744073709551616 kB\n", "Pss: 1 kB trailing\n"};
    for (unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);++i) {
        put(actor,"smaps_rollup",bad[i],strlen(bad[i]));links=clocks=0;
        assert(resource_collect(proc,root,argv[2],pids,1,snapshot)==-1 && !snapshot->count && fds()==baseline);
    }
    put(actor,"smaps_rollup",good,sizeof(good)-1);
    const char duplicate_type[]="pen_browser\0--type=renderer\0--type=gpu-process\0";
    put(actor,"cmdline",duplicate_type,sizeof(duplicate_type)-1);links=clocks=0;
    assert(resource_collect(proc,root,argv[2],pids,1,snapshot)==-1 && fds()==baseline);
    put(actor,"cmdline",command,sizeof(command)-1);
    unsigned duplicate[]={42,42};links=clocks=0;
    assert(resource_collect(proc,root,argv[2],duplicate,2,snapshot)==-1 && fds()==baseline);
    assert(!unlinkat(actor,"smaps_rollup",0) && !symlinkat("/etc/passwd",actor,"smaps_rollup"));
    links=clocks=0;assert(resource_collect(proc,root,argv[2],pids,1,snapshot)==-1 && fds()==baseline);
    free(snapshot);assert(!close(actor) && !close(proc) && !close(root));
    puts("Resource snapshot actual-source ASan/UBSan: identity, clock, role, counters, symlink and FD lifetime passed");
    return 0;
}

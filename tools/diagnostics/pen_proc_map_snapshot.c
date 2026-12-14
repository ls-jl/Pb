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
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define MAX_MAPS 8192
#define MAX_PATH_BYTES (2u * 1024u * 1024u)
#define BUDGET_NS UINT64_C(250000000)
#ifndef MAP_READLINKAT
#define MAP_READLINKAT readlinkat
#endif
#ifndef MAP_CLOCK
#define MAP_CLOCK clock_gettime
#endif
struct entry { uint64_t start, end; size_t size; char *path; };
struct census { struct entry entries[MAX_MAPS]; unsigned count; size_t bytes; };

static uint64_t now_ns(void)
{
    struct timespec t;
    if (MAP_CLOCK(CLOCK_MONOTONIC, &t)) return 0;
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}
static bool decimal(const char *s, uint64_t *out)
{
    if (!s || !*s) return false;
    for (const char *p=s; *p; ++p) if (*p<'0' || *p>'9') return false;
    errno=0; char *end; *out=strtoull(s,&end,10);
    return !errno && !*end;
}
static bool range(const char *s, uint64_t *start, uint64_t *end)
{
    const char *dash=strchr(s,'-');
    if (!dash || dash==s || dash-s>16 || !dash[1] || strlen(dash+1)>16) return false;
    for (const char *p=s; *p; ++p)
        if (p!=dash && !((*p>='0' && *p<='9') || (*p>='a' && *p<='f'))) return false;
    char *last; errno=0; *start=strtoull(s,&last,16);
    if (errno || last!=dash) return false;
    *end=strtoull(dash+1,&last,16);
    return !errno && !*last && *start<*end;
}
static int identity(int process, uint64_t birth, const char *executable)
{
    char data[4096], path[PATH_MAX];
    int fd=openat(process,"stat",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if (fd<0) return -1;
    ssize_t n;
    do { n=read(fd,data,sizeof(data)-1); } while (n<0 && errno==EINTR);
    int saved=errno;
    if (close(fd) && n>=0) return -1;
    errno=saved;
    if (n<=0 || n==(ssize_t)sizeof(data)-1) { if(n>=0)errno=EPROTO; return -1; }
    data[n]=0; char *end=strrchr(data,')'), *context=NULL;
    if (!end || end[1]!=' ') { errno=EPROTO; return -1; }
    char *token=strtok_r(end+2," \t\r\n",&context);
    if (!token || strlen(token)!=1 || strchr("ZTXxt",token[0])) { errno=ESTALE; return -1; }
    for (unsigned field=4; field<=22; ++field) {
        token=strtok_r(NULL," \t\r\n",&context);
        if (!token) { errno=EPROTO; return -1; }
    }
    uint64_t value;
    if (!decimal(token,&value) || value!=birth) { errno=ESTALE; return -1; }
    n=MAP_READLINKAT(process,"exe",path,sizeof(path)-1);
    if (n<0) return -1;
    if ((size_t)n==sizeof(path)-1) { errno=EOVERFLOW; return -1; }
    path[n]=0;
    if (strcmp(path,executable)) { errno=ESTALE; return -1; }
    return 0;
}
static void clear(struct census *c)
{
    for (unsigned i=0; i<c->count; ++i) free(c->entries[i].path);
    memset(c,0,sizeof(*c));
}
static int order(const void *a, const void *b)
{
    const struct entry *x=a,*y=b;
    return (x->start>y->start)-(x->start<y->start);
}
static int scan(int process, struct census *c, uint64_t deadline)
{
    int fd=openat(process,"map_files",O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);
    if (fd<0) return -1;
    DIR *directory=fdopendir(fd);
    if (!directory) { int error=errno;close(fd);errno=error;return -1; }
    int error=0;
    for (;;) {
        errno=0;struct dirent *d=readdir(directory);
        if (!d) { error=errno;break; }
        if (!strcmp(d->d_name,".") || !strcmp(d->d_name,"..")) continue;
        uint64_t start,end;
        if (!range(d->d_name,&start,&end)) { error=EPROTO;break; }
        if (c->count==MAX_MAPS) { error=EOVERFLOW;break; }
        char path[PATH_MAX];
        ssize_t n=MAP_READLINKAT(dirfd(directory),d->d_name,path,sizeof(path)-1);
        if (n<0) { error=errno;break; }
        if (!n || (size_t)n==sizeof(path)-1 || c->bytes+(size_t)n>MAX_PATH_BYTES) { error=EOVERFLOW;break; }
        char *copy=malloc((size_t)n);
        if (!copy) { error=ENOMEM;break; }
        memcpy(copy,path,(size_t)n);
        c->entries[c->count++]=(struct entry){start,end,(size_t)n,copy};c->bytes+=(size_t)n;
        uint64_t now=now_ns();
        if (!now || now>=deadline) { error=ETIMEDOUT;break; }
    }
    if (closedir(directory) && !error) error=errno;
    if (!error) {
        qsort(c->entries,c->count,sizeof(c->entries[0]),order);
        for (unsigned i=1; i<c->count; ++i)
            if (c->entries[i-1].end>c->entries[i].start) { error=EAGAIN;break; }
        if (!c->count) error=EPROTO;
    }
    if (error) { errno=error;return -1; }
    return 0;
}
static bool same(const struct census *a, const struct census *b)
{
    if (a->count!=b->count || a->bytes!=b->bytes) return false;
    for (unsigned i=0; i<a->count; ++i) {
        const struct entry *x=&a->entries[i],*y=&b->entries[i];
        if (x->start!=y->start || x->end!=y->end || x->size!=y->size || memcmp(x->path,y->path,x->size)) return false;
    }
    return true;
}
static int snapshot(unsigned pid, uint64_t birth, const char *executable,
                    struct census *result, unsigned *retries, uint64_t *duration)
{
    uint64_t began=now_ns();
    if (!began) { errno=EIO;return -1; }
    char path[64];snprintf(path,sizeof(path),"/proc/%u",pid);
    int process=open(path,O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);
    if (process<0) return -1;
    struct census *first=calloc(1,sizeof(*first));
    if (!first) { close(process);errno=ENOMEM;return -1; }
    int error=0;
    for (unsigned attempt=0; attempt<3; ++attempt) {
        clear(first);clear(result);
        if (identity(process,birth,executable)) { error=errno;break; }
        int read_error=0;
        if (scan(process,first,began+BUDGET_NS) || scan(process,result,began+BUDGET_NS)) read_error=errno;
        if (identity(process,birth,executable)) { error=errno;break; }
        if (!read_error && !same(first,result)) read_error=EAGAIN;
        uint64_t now=now_ns();
        if (!now || now<began || now-began>=BUDGET_NS) { error=ETIMEDOUT;break; }
        if (!read_error) { *duration=now-began;*retries=attempt;error=0;break; }
        error=read_error;
        if ((error!=ENOENT && error!=EAGAIN) || attempt==2) break;
        struct timespec delay={.tv_nsec=2000000};
        if (nanosleep(&delay,NULL)) { error=errno;break; }
    }
    clear(first);free(first);
    if (close(process) && !error) error=errno;
    if (error) { clear(result);errno=error;return -1; }
    return 0;
}
#ifndef PROC_MAP_NO_MAIN
int main(int argc, char **argv)
{
    uint64_t pid,birth;
    if (argc!=4 || !decimal(argv[1],&pid) || pid<=1 || pid>INT_MAX ||
        !decimal(argv[2],&birth) || !birth || argv[3][0]!='/') return 2;
    struct census *c=calloc(1,sizeof(*c));unsigned retries=0;uint64_t duration=0;
    if (!c) return 1;
    if (snapshot((unsigned)pid,birth,argv[3],c,&retries,&duration)) {
        fprintf(stderr,"file mapping snapshot failed: %s\n",strerror(errno));free(c);return 1;
    }
    printf("{\"version\":1,\"pid\":%u,\"birth\":\"%" PRIu64 "\",\"complete\":true,\"atomic\":false,"
        "\"consistent_passes\":2,\"retries\":%u,\"duration_ns\":%" PRIu64 ",\"mappings\":[",(unsigned)pid,birth,retries,duration);
    for (unsigned i=0; i<c->count; ++i) {
        const struct entry *e=&c->entries[i];
        printf("%s{\"start\":\"%016" PRIx64 "\",\"end\":\"%016" PRIx64 "\",\"path_hex\":\"",i?",":"",e->start,e->end);
        for (size_t j=0; j<e->size; ++j) printf("%02x",(unsigned char)e->path[j]);
        printf("\"}");
    }
    printf("]}\n");clear(c);free(c);return 0;
}
#endif

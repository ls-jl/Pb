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
 * Private read-bandwidth experiment, never an input authority or DRM writer.
 * Exercise the actual visibility mapping/scan implementation and official
 * IM2D headers. All RGA destinations belong to this process, never scanout.
 */
#include "../platform/pen-visibility.c"
#include "../platform/pen-time.h"
#include <dlfcn.h>
#include <linux/dma-heap.h>
#include <stdio.h>
#include <sys/stat.h>
#ifndef PEN_VIS_COPY_ABI
#define PEN_VIS_COPY_ABI <im2d.h>
#endif
#include PEN_VIS_COPY_ABI

struct heap_buffer { int fd; uint8_t *pixels; size_t bytes; uint32_t width,height,pitch; rga_buffer_handle_t handle; };
struct scan_result { uint32_t combined; uint64_t scan_ns,sync_ns; bool equal; };
struct rga_api {
    void *library;
    __typeof__(&importbuffer_fd) import;
    __typeof__(&wrapbuffer_handle_t) wrap;
    __typeof__(&releasebuffer_handle) release;
    __typeof__(&imcopy_t) copy;
};
_Static_assert(sizeof(rga_buffer_t)==96 && sizeof(im_handle_param_t)==12,"Unexpected IM2D ABI");
static const char *failure_stage="startup";

static bool geometry(uint32_t width,uint32_t height,struct heap_buffer *b)
{
    if(width<16 || width>4096 || height<16 || height>4096 || (uint64_t)width*height>4u*1024*1024)return false;
    b->width=width;b->height=height;b->pitch=(width*4+63)&~63u;
    b->bytes=((size_t)b->pitch*height+4095)&~(size_t)4095;
    return b->bytes && b->bytes<=64u*1024*1024;
}
static bool cpu_access(int fd,uint64_t flags)
{
    struct dma_buf_sync sync={.flags=flags};int status;
    do {status=ioctl(fd,DMA_BUF_IOCTL_SYNC,&sync);}while(status<0 && errno==EINTR);
    return !status;
}
static void heap_close(struct rga_api *api,struct heap_buffer *b)
{
    if(b->handle)api->release(b->handle);
    if(b->pixels)munmap(b->pixels,b->bytes);
    if(b->fd>=0)close(b->fd);
    memset(b,0,sizeof(*b));b->fd=-1;
}
static bool heap_open(const char *path,uint32_t width,uint32_t height,struct heap_buffer *b)
{
    memset(b,0,sizeof(*b));b->fd=-1;
    if(!geometry(width,height,b))return false;
    int heap=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);if(heap<0)return false;
    struct dma_heap_allocation_data allocation={.len=b->bytes,.fd_flags=O_RDWR|O_CLOEXEC};
    int status=ioctl(heap,DMA_HEAP_IOCTL_ALLOC,&allocation);int saved=errno;close(heap);errno=saved;
    if(status)return false;
    b->fd=(int)allocation.fd;b->pixels=mmap(NULL,b->bytes,PROT_READ|PROT_WRITE,MAP_SHARED,b->fd,0);
    if(b->pixels==MAP_FAILED){b->pixels=NULL;close(b->fd);b->fd=-1;return false;}
    return true;
}
static bool import_heap(struct rga_api *api,struct heap_buffer *b)
{
    im_handle_param_t p={.width=b->pitch/4,.height=b->height,.format=RK_FORMAT_BGRA_8888};
    b->handle=api->import(b->fd,&p);return b->handle!=0;
}
static bool copy_buffer(struct rga_api *api,rga_buffer_handle_t source,uint32_t pitch,
    struct heap_buffer *destination,uint64_t *duration)
{
    struct timespec stamp;uint64_t begin,end;
    rga_buffer_t src=api->wrap(source,destination->width,destination->height,pitch/4,destination->height,RK_FORMAT_BGRA_8888);
    rga_buffer_t dst=api->wrap(destination->handle,destination->width,destination->height,
        destination->pitch/4,destination->height,RK_FORMAT_BGRA_8888);
    if(!pen_time_now(&stamp,&begin))return false;
    IM_STATUS result=api->copy(src,dst,1);
    if(!pen_time_now(&stamp,&end) || end<begin)return false;
    *duration=end-begin;return result==IM_STATUS_SUCCESS;
}
static uint32_t scan_full(const uint8_t *pixels,uint32_t pitch,uint32_t width,uint32_t height)
{
    uint32_t combined=0;
    for(uint32_t y=0;y<height;++y)combined|=row_pixels((const void *)(pixels+(size_t)y*pitch),0,width);
    return combined;
}
static bool scan_read(int fd,const uint8_t *pixels,uint32_t pitch,uint32_t width,uint32_t height,
    struct scan_result *result,uint8_t *copy,const uint8_t *compare)
{
    struct timespec stamp;uint64_t a,b,c,d,e;
    if(!pen_time_now(&stamp,&a))return false;
    if(!cpu_access(fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ))return false;
    bool ok=pen_time_now(&stamp,&b) && b>=a;
    if(ok){result->combined=scan_full(pixels,pitch,width,height);ok=pen_time_now(&stamp,&c) && c>=b;}
    result->equal=true;
    for(uint32_t y=0;ok && y<height;++y){
        const uint8_t *row=pixels+(size_t)y*pitch;
        if(copy)memcpy(copy+(size_t)y*width*4,row,(size_t)width*4);
        if(compare && memcmp(compare+(size_t)y*width*4,row,(size_t)width*4))result->equal=false;
    }
    bool end_clock=pen_time_now(&stamp,&d);
    bool synced=cpu_access(fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ);
    bool after_clock=pen_time_now(&stamp,&e);
    if(!ok || !end_clock || !synced || !after_clock || d<c || e<d)return false;
    result->scan_ns=c-b;result->sync_ns=b-a+e-d;return true;
}
static uint32_t pattern(uint32_t x,uint32_t y,bool transparent)
{
    uint32_t n=(x+1)*0x9e3779b9u^(y+7)*0x85ebca6bu;n^=n>>16;n*=0x7feb352du;n^=n>>15;
    return transparent?n&0x00ffffffu:n;
}
static bool owned_patterns(struct rga_api *api)
{
    const uint32_t sizes[][2]={{568,1210},{1210,568},{960,266}};
    for(unsigned shape=0;shape<3;++shape){
        struct heap_buffer source={.fd=-1},destination={.fd=-1};bool ok=false;
        uint32_t width=sizes[shape][0],height=sizes[shape][1];
        uint8_t *expected=malloc((size_t)width*height*4);
        failure_stage="owned-allocation-import";
        if(!expected || !heap_open("/dev/dma_heap/system-uncached-dma32",width,height,&source) ||
            !heap_open("/dev/dma_heap/system-dma32",width,height,&destination) ||
            !import_heap(api,&source) || !import_heap(api,&destination))goto done;
        for(unsigned transparent=0;transparent<2;++transparent){
            failure_stage="owned-write-sync";
            if(!cpu_access(source.fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_WRITE))goto done;
            memset(source.pixels,0xa5,source.bytes);
            for(uint32_t y=0;y<height;++y)for(uint32_t x=0;x<width;++x){
                uint32_t v=pattern(x,y,transparent);
                memcpy(expected+((size_t)y*width+x)*4,&v,4);
                memcpy(source.pixels+(size_t)y*source.pitch+x*4,&v,4);
            }
            if(!cpu_access(source.fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_WRITE))goto done;
            failure_stage="owned-copy-verify";
            uint64_t copy_ns;struct scan_result direct,cached,verified;
            if(!scan_read(source.fd,source.pixels,source.pitch,width,height,&direct,NULL,NULL) ||
                !copy_buffer(api,source.handle,source.pitch,&destination,&copy_ns) ||
                !scan_read(destination.fd,destination.pixels,destination.pitch,width,height,&cached,NULL,expected) ||
                !cached.equal || direct.combined!=cached.combined)goto done;
            if(!scan_read(source.fd,source.pixels,source.pitch,width,height,&verified,NULL,expected) || !verified.equal)goto done;
            printf("{\"kind\":\"owned_pattern\",\"width\":%u,\"height\":%u,\"transparent\":%s,\"all_pixel_words_equal\":true,"
                "\"source_unchanged\":true,\"direct_scan_ns\":%llu,\"direct_sync_ns\":%llu,\"copy_ns\":%llu,"
                "\"cached_scan_ns\":%llu,\"cached_sync_ns\":%llu}\n",width,height,
                transparent?"true":"false",(unsigned long long)direct.scan_ns,(unsigned long long)direct.sync_ns,
                (unsigned long long)copy_ns,(unsigned long long)cached.scan_ns,(unsigned long long)cached.sync_ns);
        }
        ok=true;
done:
        free(expected);heap_close(api,&source);heap_close(api,&destination);
        if(!ok)return false;
    }
    return true;
}
static bool host_owns_master(void)
{
    FILE *file=fopen("/sys/kernel/debug/dri/0/clients","re");if(!file)return false;
    char line[512];bool valid=fgets(line,sizeof(line),file) && strstr(line,"master"),own=false,host=false;
    unsigned rows=0,masters=0;
    while(valid && fgets(line,sizeof(line),file)){
        char command[64],master,auth,extra;unsigned long pid,dev,uid,magic;
        if(++rows>256 || sscanf(line," %63s %lu %lu %c %c %lu %lu %c",command,&pid,&dev,&master,&auth,&uid,&magic,&extra)!=7 ||
            dev || (master!='y' && master!='n') || (auth!='y' && auth!='n')){valid=false;break;}
        if(pid==(unsigned long)getpid()){if(own || master!='n')valid=false;own=true;}
        if(master=='y'){++masters;host=!strcmp(command,"miniapp") && pid>1 && pid!=(unsigned long)getpid();}
    }
    if(ferror(file))valid=false;
    fclose(file);return valid && own && host && masters==1;
}
static bool bound(struct pen_visibility *guard,const struct plane *before,const struct mapping *map)
{
    struct plane after;struct mapping check={.prime=-1};struct stat a,b;
    bool same=snapshot(guard,&after)==PEN_VISIBLE_CLEAR && !memcmp(before,&after,sizeof(after)) &&
        mapping_open(guard,(uint32_t)after.value[FB],&check,NULL) && !fstat(map->prime,&a) && !fstat(check.prime,&b) &&
        a.st_ino && a.st_ino==b.st_ino && a.st_dev==b.st_dev && map->pitch==check.pitch && map->offset==check.offset;
    mapping_close(&check);return same;
}
static bool primary(struct rga_api *api,int plane_id,int width,int height,int rounds)
{
    failure_stage="primary-open";
    int fd=open("/dev/dri/card0",O_RDWR|O_CLOEXEC|O_NOFOLLOW);if(fd<0)return false;
    struct pen_kms kms={.fd=fd,.width=width,.height=height};kms.mode.hdisplay=width;kms.mode.vdisplay=height;
    struct pen_visibility *guard=pen_visibility_create(&kms);struct heap_buffer destination={.fd=-1};
    struct plane initial;bool ok=false;uint8_t *expected=malloc((size_t)width*height*4);
    failure_stage="primary-binding-allocation";
    if(!guard || !expected || !host_owns_master() || drmSetClientCap(fd,DRM_CLIENT_CAP_UNIVERSAL_PLANES,1) ||
        drmSetClientCap(fd,DRM_CLIENT_CAP_ATOMIC,1) || inspect(guard,(uint32_t)plane_id,&initial))goto done;
    kms.crtc=(uint32_t)initial.value[CRTC];
    if(initial.value[TYPE]!=DRM_PLANE_TYPE_PRIMARY || !kms.crtc || initial.value[CRTC]!=kms.crtc ||
        !heap_open("/dev/dma_heap/system-dma32",width,height,&destination) || !import_heap(api,&destination))goto done;
    for(int round=0;round<rounds;++round){
        failure_stage="primary-map";
        struct plane before;struct mapping source={.prime=-1};rga_buffer_handle_t handle=0;
        bool passed=false;uint64_t copy_ns,begin,end;struct scan_result direct,cached,verified;
        struct timespec stamp;
        if(!host_owns_master() || snapshot(guard,&before)!=PEN_VISIBLE_CLEAR || before.id!=(uint32_t)plane_id ||
            !mapping_open(guard,(uint32_t)before.value[FB],&source,NULL) || source.offset)goto release;
        failure_stage="primary-before-copy";
        if(!scan_read(source.prime,source.pixels,source.pitch,width,height,&direct,expected,NULL))goto release;
        im_handle_param_t parameters={.width=source.pitch/4,.height=height,.format=RK_FORMAT_BGRA_8888};
        if(!pen_time_now(&stamp,&begin))goto release;
        handle=api->import(source.prime,&parameters);
        if(!pen_time_now(&stamp,&end) || end<begin || !handle)goto release;
        uint64_t import_ns=end-begin;
        failure_stage="primary-copy-verify-stability";
        if(!copy_buffer(api,handle,source.pitch,&destination,&copy_ns) ||
            !scan_read(destination.fd,destination.pixels,destination.pitch,width,height,&cached,NULL,expected) ||
            !cached.equal || direct.combined!=cached.combined || !bound(guard,&before,&source) ||
            !scan_read(source.prime,source.pixels,source.pitch,width,height,&verified,NULL,expected) ||
            !verified.equal || direct.combined!=verified.combined || !bound(guard,&before,&source))goto release;
        printf("{\"kind\":\"primary_copy\",\"round\":%d,\"width\":%d,\"height\":%d,\"fb\":%u,\"source_pitch\":%u,"
            "\"direct_scan_ns\":%llu,\"direct_sync_ns\":%llu,\"import_ns\":%llu,\"copy_ns\":%llu,"
            "\"cached_scan_ns\":%llu,\"cached_sync_ns\":%llu,"
            "\"all_pixel_words_equal\":true,\"source_stable_samples\":2,\"binding_and_object_stable\":true,\"alpha_or\":%u}\n",
            round,width,height,(uint32_t)before.value[FB],source.pitch,(unsigned long long)direct.scan_ns,
            (unsigned long long)direct.sync_ns,(unsigned long long)import_ns,(unsigned long long)copy_ns,
            (unsigned long long)cached.scan_ns,(unsigned long long)cached.sync_ns,cached.combined>>24);
        passed=true;
release:
        if(handle)api->release(handle);
        mapping_close(&source);
        if(!passed)goto done;
    }
    ok=true;
done:
    free(expected);heap_close(api,&destination);pen_visibility_destroy(guard);close(fd);return ok;
}
static bool decimal(const char *text,int *value,int low,int high)
{
    if(!text || !*text || strspn(text,"0123456789")!=strlen(text))return false;
    char *end;errno=0;long n=strtol(text,&end,10);if(errno || *end || n<low || n>high)return false;
    *value=(int)n;return true;
}
int main(int argc,char **argv)
{
    int plane=0,width=0,height=0,rounds=0;struct stat st;
    if((argc!=2 && argc!=6) || argv[1][0]!='/' || lstat(argv[1],&st) || !S_ISREG(st.st_mode) ||
        (argc==6 && (!decimal(argv[2],&plane,1,INT32_MAX) || !decimal(argv[3],&width,64,4096) ||
        !decimal(argv[4],&height,64,4096) || !decimal(argv[5],&rounds,1,16) || (uint64_t)width*height>4u*1024*1024)))return 2;
    struct rga_api api={.library=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL)};if(!api.library)return 1;
    api.import=dlsym(api.library,"importbuffer_fd");api.wrap=dlsym(api.library,"wrapbuffer_handle_t");
    api.release=dlsym(api.library,"releasebuffer_handle");api.copy=dlsym(api.library,"imcopy_t");
    bool ok=api.import && api.wrap && api.release && api.copy && owned_patterns(&api);
    if(ok && argc==6)ok=primary(&api,plane,width,height,rounds);
    dlclose(api.library);
    if(!ok)fprintf(stderr,"Visibility copy diagnostic failed stage=%s errno=%d; no input or DRM write was requested\n",failure_stage,errno);
    return ok?0:1;
}

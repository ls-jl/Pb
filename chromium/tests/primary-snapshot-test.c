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
 * Execute the real tool with fake DRM metadata and real mapped file/FD/output.
 */
#define _GNU_SOURCE
#include <assert.h>
#include <dirent.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
int snapshot_open(const char *,int,...);
int snapshot_ioctl(int,unsigned long,...);
int snapshot_pause(const struct timespec *,struct timespec *);
void *snapshot_map(void *,size_t,int,int,int,off_t);
FILE *snapshot_clients(const char *,const char *);
#define main primary_snapshot_main
#define open snapshot_open
#define ioctl snapshot_ioctl
#define nanosleep snapshot_pause
#define mmap snapshot_map
#define fopen snapshot_clients
#include "../../tools/diagnostics/pen_primary_snapshot.c"
#undef main
#undef open
#undef ioctl
#undef nanosleep
#undef mmap
#undef fopen

static int card,pixels,alternate,current,live,handles,sync_start,sync_end,inspections,exports;
static bool master,bad_plane,bad_geometry,bad_format,bad_modifier,bad_pitch,bad_size;
static bool changed,aba,paint,padding,export_fail,map_fail,start_fail,end_fail;
static bool missing_client,other_master,bad_clients,cap_fail;
static bool render_client,render_master,unknown_minor;
static int caps;
static uint32_t format=DRM_FORMAT_ARGB8888;
int snapshot_open(const char *path,int flags,...)
{ assert(!strcmp(path,"/dev/dri/card0") && flags==(O_RDWR|O_CLOEXEC|O_NOFOLLOW)); caps=0;current=dup(card); return current; }
FILE *snapshot_clients(const char *path,const char *mode)
{
    assert(!strcmp(path,"/sys/kernel/debug/dri/0/clients") && !strcmp(mode,"re"));
    FILE *f=tmpfile();assert(f);
    fprintf(f,"%s\n%s 3037 0 y y 0 0\n",bad_clients?"unknown":"command pid dev master a uid magic",other_master?"other":"miniapp");
    if(!missing_client)fprintf(f,"snapshot %lu 0 %c y 0 0\n",(unsigned long)getpid(),master?'y':'n');
    if(render_client)fprintf(f,"ThreadPoolSingl 3993 %u %c y 0 0\n",unknown_minor?64u:128u,render_master?'y':'n');
    rewind(f);return f;
}
int drmSetClientCap(int fd,uint64_t cap,uint64_t value)
{
    assert(fd==current && value==1 && cap==(caps==0?DRM_CLIENT_CAP_UNIVERSAL_PLANES:DRM_CLIENT_CAP_ATOMIC));
    ++caps;return cap_fail?-1:0;
}
drmModeObjectProperties *drmModeObjectGetProperties(int fd,uint32_t plane,uint32_t type)
{
    assert(fd==current && caps==2 && plane==54 && type==DRM_MODE_OBJECT_PLANE); ++inspections;
    drmModeObjectProperties *p=calloc(1,sizeof(*p)); assert(p); ++live;
    p->count_props=COUNT; p->props=calloc(COUNT,sizeof(uint32_t)); p->prop_values=calloc(COUNT,sizeof(uint64_t));
    assert(p->props && p->prop_values);
    for(unsigned i=0;i<COUNT;++i) p->props[i]=i+1;
    p->prop_values[TYPE]=bad_plane ? DRM_PLANE_TYPE_OVERLAY : DRM_PLANE_TYPE_PRIMARY;
    p->prop_values[FB]=changed && inspections>1 ? 126 : 125; p->prop_values[CRTC]=68;
    p->prop_values[SW]=p->prop_values[SH]=8u<<16;
    p->prop_values[DW]=p->prop_values[DH]=8; p->prop_values[ROTATION]=DRM_MODE_ROTATE_0;
    if(bad_geometry)p->prop_values[DX]=1;
    return p;
}
void drmModeFreeObjectProperties(drmModeObjectProperties *p) { --live;free(p->props);free(p->prop_values);free(p); }
drmModePropertyRes *drmModeGetProperty(int fd,uint32_t id)
{ assert(fd==current && id && id<=COUNT); drmModePropertyRes *p=calloc(1,sizeof(*p));assert(p);++live;strcpy(p->name,names[id-1]);return p; }
void drmModeFreeProperty(drmModePropertyRes *p) { --live;free(p); }
drmModeCrtc *drmModeGetCrtc(int fd,uint32_t id)
{ assert(fd==current && id==68);drmModeCrtc *p=calloc(1,sizeof(*p));assert(p);++live;p->crtc_id=id;p->mode_valid=1;p->mode.hdisplay=p->mode.vdisplay=8;p->mode.clock=80000;return p; }
void drmModeFreeCrtc(drmModeCrtc *p) { --live;free(p); }
drmModeFB2 *drmModeGetFB2(int fd,uint32_t id)
{
    assert(fd==current && id==125);drmModeFB2 *p=calloc(1,sizeof(*p));assert(p);++live;
    p->fb_id=id;p->width=p->height=8;p->pixel_format=bad_format ? DRM_FORMAT_NV12 : format;
    p->handles[0]=5;p->pitches[0]=bad_pitch ? 12 : 40;p->modifier=bad_modifier ? 123 : DRM_FORMAT_MOD_LINEAR;
    if(bad_size)p->height=4096;
    return p;
}
void drmModeFreeFB2(drmModeFB2 *p) { --live;free(p); }
int drmPrimeHandleToFD(int fd,uint32_t handle,uint32_t flags,int *prime)
{
    assert(fd==current && handle==5 && flags==(DRM_CLOEXEC|DRM_RDWR));++exports;
    if(export_fail) { errno=EACCES;return -1; }
    *prime=dup(aba && exports>1 ? alternate : pixels);return *prime<0 ? -1 : 0;
}
void *snapshot_map(void *at,size_t bytes,int prot,int flags,int fd,off_t offset)
{
    assert(!at && bytes==320 && prot==PROT_READ && flags==MAP_SHARED && offset==0);
    if(map_fail) { errno=ENOMEM;return MAP_FAILED; }
    return mmap(at,bytes,prot,flags,fd,offset);
}
int snapshot_ioctl(int fd,unsigned long request,...)
{
    if(request==DRM_IOCTL_GEM_CLOSE) {
        va_list args;va_start(args,request);struct drm_gem_close *close=va_arg(args,void*);va_end(args);
        assert(fd==current && close->handle==5 && !close->pad);
        ++handles;return 0;
    }
    assert(fd>=0 && request==DMA_BUF_IOCTL_SYNC);
    va_list args;va_start(args,request);struct dma_buf_sync *s=va_arg(args,void*);va_end(args);
    assert(s->flags & DMA_BUF_SYNC_READ);
    if(s->flags & DMA_BUF_SYNC_END) { ++sync_end;if(end_fail) {errno=EIO;return -1;} }
    else { ++sync_start;if(start_fail) {errno=EIO;return -1;} }
    return 0;
}
int snapshot_pause(const struct timespec *request,struct timespec *remaining)
{
    (void)remaining;assert(request->tv_sec==0 && request->tv_nsec==40000000);
    uint8_t byte=200;
    if(paint)assert(pwrite(pixels,&byte,1,2)==1);
    if(padding)assert(pwrite(pixels,&byte,1,32)==1);
    return 0;
}
static unsigned descriptor_count(void)
{ DIR *d=opendir("/proc/self/fd");assert(d);unsigned n=0;while(readdir(d))++n;closedir(d);return n; }
static void reset_pixels(void)
{
    uint8_t data[320];memset(data,0,sizeof(data));
    for(unsigned y=0;y<8;++y)for(unsigned x=0;x<8;++x) {
        data[y*40+x*4]=(uint8_t)x;data[y*40+x*4+1]=100;data[y*40+x*4+2]=(uint8_t)y;data[y*40+x*4+3]=255;
    }
    assert(pwrite(pixels,data,sizeof(data),0)==sizeof(data));
}
static void run(const char *path,int expected)
{
    reset_pixels();handles=sync_start=sync_end=inspections=exports=0;
    char *args[]={"snapshot","/dev/dri/card0","54","8","8",(char*)path,NULL};
    unsigned before=descriptor_count();int code=primary_snapshot_main(6,args);
    assert(code==expected && !live && descriptor_count()==before);
    if(!code) {
        struct stat st;assert(!stat(path,&st) && (st.st_mode&0777)==0600);
        FILE *file=fopen(path,"rb");assert(file);unsigned char data[203];
        assert(fread(data,1,sizeof(data),file)==sizeof(data));assert(fgetc(file)==EOF);fclose(file);
        assert(!memcmp(data,"P6\n8 8\n255\n",11));
        assert(data[11+(3*8+2)*3]==3 && data[11+(3*8+2)*3+1]==100 && data[11+(3*8+2)*3+2]==2);
        assert(sync_start==2 && sync_end==2 && handles==3);
    } else assert(access(path,F_OK)<0);
}
int main(void)
{
    char card_path[]="/tmp/primary-card-XXXXXX",pixel_path[]="/tmp/primary-pixels-XXXXXX",other[]="/tmp/primary-other-XXXXXX";
    card=mkstemp(card_path);pixels=mkstemp(pixel_path);alternate=mkstemp(other);
    assert(card>=0 && pixels>=0 && alternate>=0);unlink(card_path);unlink(pixel_path);unlink(other);
    assert(!ftruncate(pixels,320) && !ftruncate(alternate,320));
    char directory[]="/tmp/primary-snapshot-XXXXXX";assert(mkdtemp(directory));char path[256];
    snprintf(path,sizeof(path),"%s/pixels.ppm",directory);
    run(path,0);
    int existing=open(path,O_RDONLY);assert(existing>=0);char saved[203];assert(read(existing,saved,sizeof(saved))==sizeof(saved));close(existing);
    char *args[]={"snapshot","/dev/dri/card0","54","8","8",path,NULL};
    assert(primary_snapshot_main(6,args)==1);existing=open(path,O_RDONLY);assert(existing>=0);char after[203];
    assert(read(existing,after,sizeof(after))==sizeof(after) && !memcmp(saved,after,sizeof(saved)));close(existing);unlink(path);
    format=DRM_FORMAT_XRGB8888;run(path,0);unlink(path);format=DRM_FORMAT_ARGB8888;
    padding=true;run(path,0);unlink(path);padding=false;
    render_client=true;run(path,0);unlink(path);
    render_master=true;run(path,1);render_master=false;
    unknown_minor=true;run(path,1);unknown_minor=false;render_client=false;
    for(unsigned failure=0;failure<12;++failure) {
        bool *flags[]={&master,&bad_plane,&bad_geometry,&bad_format,&bad_modifier,&bad_pitch,&bad_size,
                      &export_fail,&map_fail,&start_fail,&end_fail,&paint};
        *flags[failure]=true;run(path,failure==11 ? 75 : 1);*flags[failure]=false;
    }
    changed=true;run(path,75);changed=false;
    aba=true;run(path,75);aba=false;
    bool *client_errors[]={&missing_client,&other_master,&bad_clients,&cap_fail};
    for(unsigned i=0;i<4;++i) { *client_errors[i]=true;run(path,1);*client_errors[i]=false; }
    char *invalid[]={"snapshot","/dev/dri/card0","54","0","8",path,NULL};assert(primary_snapshot_main(6,invalid)==2);
    assert(!live);close(card);close(pixels);close(alternate);assert(!rmdir(directory));
    puts("Primary snapshot: actual read-only sync, identity/ABA, changing pixels, formats, atomic no-overwrite and FD/GEM cleanup passed");
}

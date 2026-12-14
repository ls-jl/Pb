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
 * Static UI inspection only: no renderer call, modeset, master or plane write.
 * Equal sampled pixels are not a lease or physical-scanout/tearing proof.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include <linux/dma-buf.h>
#include <drm_fourcc.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include "../../chromium/platform/pen-drm-uapi.h"

enum { TYPE, FB, CRTC, SX, SY, SW, SH, DX, DY, DW, DH, ROTATION, COUNT };
static const char *const names[] = {"type","FB_ID","CRTC_ID","SRC_X","SRC_Y","SRC_W","SRC_H",
    "CRTC_X","CRTC_Y","CRTC_W","CRTC_H","rotation"};
struct binding { uint64_t value[COUNT]; uint32_t clock, htotal, vtotal, flags; };
struct source { int prime; void *map; size_t bytes; uint32_t pitch, format; dev_t dev; ino_t ino; };

static bool miniapp_owns_master(void)
{
    /* Vendor AUTHMAGIC may bypass its master check for root, making
     * drmIsMaster() a false positive. Inspect the kernel's actual client table.
     * Missing/unknown tables fail closed; never acquire/drop DRM master. */
    FILE *file=fopen("/sys/kernel/debug/dri/0/clients","re");
    if (!file) return false;
    char line[512]; bool own=false, host=false, valid=true; unsigned rows=0,masters=0;
    if (!fgets(line,sizeof(line),file) || !strstr(line,"command") || !strstr(line,"master")) valid=false;
    while (valid && fgets(line,sizeof(line),file)) {
        char command[64],master,auth,extra; unsigned long pid,dev,uid,magic;
        if (++rows>256 || sscanf(line," %63s %lu %lu %c %c %lu %lu %c",command,&pid,&dev,&master,&auth,&uid,&magic,&extra)!=7 ||
            (master!='y' && master!='n') || (auth!='y' && auth!='n')) { valid=false; break; }
        /* Render-node clients cannot own master; MPP may open these while
         * the MiniApp still owns card0. Reject unknown/control minors. */
        if (dev>=128 && dev<192 && master=='n' && pid!=(unsigned long)getpid()) continue;
        if (dev!=0) { valid=false; break; }
        if (pid==(unsigned long)getpid()) { if (own || master!='n') valid=false; own=true; }
        if (master=='y') { ++masters; host=!strcmp(command,"miniapp") && pid>1 && pid!=(unsigned long)getpid(); }
    }
    if (ferror(file)) valid=false;
    fclose(file);
    return valid && own && host && masters==1;
}

static bool number(const char *text, uint32_t *value)
{
    if (!*text || strspn(text,"0123456789") != strlen(text)) return false;
    errno=0; char *end=NULL; unsigned long n=strtoul(text,&end,10);
    if (errno || *end || !n || n>UINT32_MAX) return false;
    *value=(uint32_t)n; return true;
}

static bool inspect(int fd, uint32_t plane, uint32_t width, uint32_t height, struct binding *out)
{
    memset(out,0,sizeof(*out)); unsigned present=0;
    drmModeObjectProperties *props=drmModeObjectGetProperties(fd,plane,DRM_MODE_OBJECT_PLANE);
    if (!props) return false;
    bool valid=props->count_props<=128;
    for (uint32_t i=0; valid && i<props->count_props; ++i) {
        drmModePropertyRes *p=drmModeGetProperty(fd,props->props[i]);
        if (!p) { valid=false; break; }
        for (unsigned j=0;j<COUNT;++j) if (!strcmp(p->name,names[j])) {
            if (present & (1u<<j)) valid=false;
            out->value[j]=props->prop_values[i]; present|=1u<<j;
        }
        drmModeFreeProperty(p);
    }
    drmModeFreeObjectProperties(props);
    const uint64_t *v=out->value;
    if (!valid || present!=(1u<<COUNT)-1 || v[TYPE]!=DRM_PLANE_TYPE_PRIMARY || !v[FB] ||
        v[FB]>UINT32_MAX || !v[CRTC] || v[CRTC]>UINT32_MAX || v[SX] || v[SY] || v[DX] || v[DY] ||
        v[SW]!=(uint64_t)width<<16 || v[SH]!=(uint64_t)height<<16 || v[DW]!=width || v[DH]!=height ||
        v[ROTATION]!=DRM_MODE_ROTATE_0) return false;
    drmModeCrtc *crtc=drmModeGetCrtc(fd,(uint32_t)v[CRTC]);
    if (!crtc) return false;
    valid=crtc->mode_valid && crtc->mode.hdisplay==width && crtc->mode.vdisplay==height;
    out->clock=crtc->mode.clock; out->htotal=crtc->mode.htotal;
    out->vtotal=crtc->mode.vtotal; out->flags=crtc->mode.flags;
    drmModeFreeCrtc(crtc); return valid;
}

static void source_close(struct source *s)
{
    if (s->map) munmap(s->map,s->bytes);
    if (s->prime>=0) close(s->prime);
    memset(s,0,sizeof(*s)); s->prime=-1;
}

static bool source_open(int fd, uint32_t id, uint32_t width, uint32_t height, bool mapped, struct source *s)
{
    memset(s,0,sizeof(*s)); s->prime=-1;
    drmModeFB2 *fb=drmModeGetFB2(fd,id);
    if (!fb) return false;
    bool valid=fb->fb_id==id && fb->width==width && fb->height==height &&
        (fb->pixel_format==DRM_FORMAT_ARGB8888 || fb->pixel_format==DRM_FORMAT_XRGB8888) &&
        fb->modifier==DRM_FORMAT_MOD_LINEAR && fb->handles[0] && !fb->handles[1] && !fb->handles[2] &&
        !fb->handles[3] && !fb->offsets[0] && fb->pitches[0]>=width*4 && fb->pitches[0]<=65536 && !(fb->pitches[0]%4);
    if (valid) {
        s->pitch=fb->pitches[0]; s->format=fb->pixel_format; s->bytes=(size_t)s->pitch*height;
        valid=s->bytes<=64u*1024*1024 && !drmPrimeHandleToFD(fd,fb->handles[0],DRM_CLOEXEC|DRM_RDWR,&s->prime);
    }
    for (unsigned i=0;i<4;++i) {
        bool duplicate=false;
        for (unsigned j=0;j<i;++j) duplicate|=fb->handles[j]==fb->handles[i];
        if (fb->handles[i] && !duplicate && pen_drm_close_handle(fd,fb->handles[i])) valid=false;
    }
    drmModeFreeFB2(fb);
    struct stat st;
    if (valid) valid=!fstat(s->prime,&st) && st.st_ino && st.st_size>0 && (uint64_t)st.st_size>=s->bytes;
    if (valid) { s->dev=st.st_dev; s->ino=st.st_ino; }
    if (valid && mapped) {
        s->map=mmap(NULL,s->bytes,PROT_READ,MAP_SHARED,s->prime,0);
        if (s->map==MAP_FAILED) { s->map=NULL; valid=false; }
    }
    if (!valid) source_close(s);
    return valid;
}

static bool copy_pixels(struct source *s, uint8_t *to, uint32_t width, uint32_t height)
{
    struct dma_buf_sync sync={.flags=DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ}; int status;
    do { status=ioctl(s->prime,DMA_BUF_IOCTL_SYNC,&sync); } while (status<0 && errno==EINTR);
    if (status) return false;
    for (uint32_t y=0;y<height;++y) memcpy(to+(size_t)y*width*4,(uint8_t*)s->map+(size_t)y*s->pitch,width*4);
    sync.flags=DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ;
    do { status=ioctl(s->prime,DMA_BUF_IOCTL_SYNC,&sync); } while (status<0 && errno==EINTR);
    return !status;
}

static bool still_bound(int fd, uint32_t plane, uint32_t width, uint32_t height,
                        const struct binding *before, const struct source *source)
{
    struct binding after; struct source current;
    if (!inspect(fd,plane,width,height,&after) || memcmp(before,&after,sizeof(after))) return false;
    if (!source_open(fd,(uint32_t)after.value[FB],width,height,false,&current)) return false;
    bool same=current.dev==source->dev && current.ino==source->ino && current.pitch==source->pitch && current.format==source->format;
    source_close(&current); return same;
}

static bool write_all(int fd, const void *data, size_t size)
{
    const uint8_t *p=data;
    while (size) {
        ssize_t n=write(fd,p,size);
        if (n<0 && errno==EINTR) continue;
        if (n<=0) { if (!n) errno=EIO; return false; }
        p+=n; size-=(size_t)n;
    }
    return true;
}

static bool publish(const char *path, const uint8_t *pixels, uint32_t width, uint32_t height)
{
    char temporary[PATH_MAX],header[64];
    int length=snprintf(temporary,sizeof(temporary),"%s.snapshot-XXXXXX",path);
    if (length<0 || (size_t)length>=sizeof(temporary)) { errno=ENAMETOOLONG; return false; }
    int fd=mkostemp(temporary,O_CLOEXEC); if (fd<0) return false;
    length=snprintf(header,sizeof(header),"P6\n%u %u\n255\n",width,height);
    bool ok=!fchmod(fd,0600) && write_all(fd,header,(size_t)length);
    uint8_t *row=malloc((size_t)width*3); if (!row) ok=false;
    for (uint32_t y=0;ok && y<height;++y) {
        const uint8_t *p=pixels+(size_t)y*width*4;
        for (uint32_t x=0;x<width;++x) { row[x*3]=p[x*4+2]; row[x*3+1]=p[x*4+1]; row[x*3+2]=p[x*4]; }
        ok=write_all(fd,row,(size_t)width*3);
    }
    free(row);
    if (ok && fsync(fd)) ok=false;
    if (close(fd)) ok=false;
    if (ok && link(temporary,path)) ok=false;
    int saved=errno; unlink(temporary); errno=saved;
    return ok;
}

int main(int argc, char **argv)
{
    uint32_t plane,width,height;
    if (argc!=6 || strcmp(argv[1],"/dev/dri/card0") || !number(argv[2],&plane) ||
        !number(argv[3],&width) || !number(argv[4],&height) || width>4096 || height>4096 ||
        (uint64_t)width*height>4u*1024*1024) return 2;
    int fd=open(argv[1],O_RDWR|O_CLOEXEC|O_NOFOLLOW); if (fd<0) return 1;
    struct source source={.prime=-1}; struct binding binding;
    uint8_t *a=NULL,*b=NULL; size_t bytes=(size_t)width*height*4;
    int result=1; const char *stage="non-master-client";
    if (!miniapp_owns_master()) goto done;
    stage="read-properties-capabilities";
    /* ATOMIC exposes SRC/CRTC binding properties to this client; no commit. */
    if (drmSetClientCap(fd,DRM_CLIENT_CAP_UNIVERSAL_PLANES,1) ||
        drmSetClientCap(fd,DRM_CLIENT_CAP_ATOMIC,1)) goto done;
    stage="primary-binding";
    if (!inspect(fd,plane,width,height,&binding)) goto done;
    stage="read-only-source";
    if (!source_open(fd,(uint32_t)binding.value[FB],width,height,true,&source)) goto done;
    stage="snapshot-memory"; a=malloc(bytes); b=malloc(bytes); if (!a || !b) goto done;
    stage="first-read-sync"; if (!copy_pixels(&source,a,width,height)) goto done;
    struct timespec delay={.tv_sec=0,.tv_nsec=40000000};
    while (nanosleep(&delay,&delay)<0) if (errno!=EINTR) goto done;
    stage="binding-changed";
    if (!still_bound(fd,plane,width,height,&binding,&source)) { result=75; goto done; }
    stage="second-read-sync"; if (!copy_pixels(&source,b,width,height)) goto done;
    stage="pixels-or-binding-changed";
    if (memcmp(a,b,bytes) || !still_bound(fd,plane,width,height,&binding,&source)) { result=75; goto done; }
    stage="publish"; if (!publish(argv[5],b,width,height)) goto done;
    printf("{\"primary_snapshot\":true,\"plane\":%u,\"crtc\":%u,\"fb\":%u,\"width\":%u,\"height\":%u,"
           "\"stable_samples\":2,\"read_sync\":true,\"not_a_lease\":true}\n",plane,(uint32_t)binding.value[CRTC],
           (uint32_t)binding.value[FB],width,height);
    result=0;
done:
    if (result) fprintf(stderr,"{\"primary_snapshot\":false,\"stage\":\"%s\",\"errno\":%d,\"status\":%d}\n",stage,errno,result);
    free(a); free(b); source_close(&source); close(fd); return result;
}

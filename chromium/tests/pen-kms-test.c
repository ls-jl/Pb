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
 * Links the production KMS implementation to a fake libdrm transport.
 */
#define _GNU_SOURCE
#include "pen-kms.h"
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <drm_fourcc.h>
#include <xf86drm.h>
#include <stdarg.h>
#include <sys/ioctl.h>
#include <poll.h>

struct _drmModeAtomicReq { int count; uint32_t property[16]; uint64_t value[16]; };
static uint32_t occupied_fb, occupied_crtc;
static bool commit_failure, test_failure, changed_mode, missing_zpos, missing_property;
static bool occupied_overlay, caps_failure;
static int commit_count, test_count;
static int metadata_queries, plane_queries;
static bool property_read_failure, missing_fb, missing_crtc, duplicate_fb, wide_fb, wide_crtc, excessive_properties;
static uint64_t primary_zpos;
static uint32_t primary_format=DRM_FORMAT_ARGB8888;
static bool atomic_caps_failure, query_failure, reject_underlay, reject_atomic, vblank_failure;
static uintptr_t event_cookie;
static int probe_test_count, legacy_count;
static bool poll_timeout;
static bool flip_test,flip_event,missing_out_fence;
static bool inactive_crtc,probe_io_error,host_missing;
static int gem_closes;
static const char *window_name;
static bool candidate_primary;
static const char *names[] = { "FB_ID", "CRTC_ID", "SRC_X", "SRC_Y", "SRC_W", "SRC_H",
    "CRTC_X", "CRTC_Y", "CRTC_W", "CRTC_H", "zpos", "IN_FENCE_FD", "type", "NAME" };
drmVersionPtr drmGetVersion(int fd)
{assert(fd==7);drmVersionPtr v=calloc(1,sizeof(*v));v->name=strdup("mock");v->name_len=4;return v;}
void drmFreeVersion(drmVersionPtr v){free(v->name);free(v);}

int drmSetClientCap(int fd, uint64_t cap, uint64_t value)
{
    assert(fd == 7 && value == 1);
    assert(cap == DRM_CLIENT_CAP_ATOMIC || cap == DRM_CLIENT_CAP_UNIVERSAL_PLANES);
    return caps_failure || (atomic_caps_failure && cap==DRM_CLIENT_CAP_ATOMIC) ? -1 : 0;
}
drmModeRes *drmModeGetResources(int fd)
{
    assert(fd == 7);
    drmModeRes *res = calloc(1, sizeof(*res));
    res->count_crtcs = 1;
    res->count_connectors=2;
    res->connectors=malloc(2*sizeof(uint32_t));
    res->connectors[0]=21; res->connectors[1]=22;
    res->crtcs = malloc(sizeof(uint32_t)); res->crtcs[0] = 50;
    return res;
}
void drmModeFreeResources(drmModeRes *res) { free(res->connectors); free(res->crtcs); free(res); }
static bool unplugged;
drmModeConnector *drmModeGetConnectorCurrent(int fd,uint32_t id)
{
    assert(fd==7 && (id==21 || id==22));
    drmModeConnector *c=calloc(1,sizeof(*c));
    c->connector_type=id==21?DRM_MODE_CONNECTOR_HDMIA:DRM_MODE_CONNECTOR_DSI;
    c->connector_type_id=1; c->encoder_id=id+100;
    c->mmWidth=50;c->mmHeight=100;
    c->connection=(id==22 && unplugged)?DRM_MODE_DISCONNECTED:DRM_MODE_CONNECTED;
    return c;
}
void drmModeFreeConnector(drmModeConnector *c){free(c);}
drmModeEncoder *drmModeGetEncoder(int fd,uint32_t id)
{
    assert(fd==7 && (id==121 || id==122));
    drmModeEncoder *e=calloc(1,sizeof(*e)); e->crtc_id=id==122?50:51; return e;
}
void drmModeFreeEncoder(drmModeEncoder *e){free(e);}
drmModeCrtc *drmModeGetCrtc(int fd, uint32_t crtc)
{
    assert(fd == 7 && crtc == 50);
    drmModeCrtc *res = calloc(1, sizeof(*res));
    res->crtc_id = crtc; res->mode_valid = !inactive_crtc;
    res->mode.hdisplay = changed_mode ? 481 : 480;
    res->mode.vdisplay = 960; res->mode.vrefresh = 60;
    return res;
}
void drmModeFreeCrtc(drmModeCrtc *crtc) { free(crtc); }
drmModePlaneRes *drmModeGetPlaneResources(int fd)
{
    assert(fd == 7);
    drmModePlaneRes *res = calloc(1, sizeof(*res));
    res->count_planes = 2;
    res->planes = malloc(2 * sizeof(uint32_t)); res->planes[0] = 1; res->planes[1] = 2;
    return res;
}
void drmModeFreePlaneResources(drmModePlaneRes *res) { free(res->planes); free(res); }
drmModePlane *drmModeGetPlane(int fd, uint32_t plane)
{
    ++plane_queries;
    assert(fd == 7 && (plane == 1 || plane == 2));
    drmModePlane *res = calloc(1, sizeof(*res));
    res->plane_id = plane; res->possible_crtcs = 1;
    res->fb_id=plane==1?(host_missing?0:100):occupied_fb;
    res->crtc_id=plane==1?(host_missing?0:50):occupied_crtc;
    res->count_formats = 1; res->formats = malloc(sizeof(uint32_t));
    res->formats[0] = DRM_FORMAT_XRGB8888;
    return res;
}
void drmModeFreePlane(drmModePlane *plane) { if (plane) { free(plane->formats); free(plane); } }
drmModeObjectProperties *drmModeObjectGetProperties(int fd, uint32_t plane, uint32_t type)
{
    if(flip_test && type==DRM_MODE_OBJECT_CRTC) {
        assert(fd==7&&plane==50);
        drmModeObjectProperties *p=calloc(1,sizeof(*p));
        p->count_props=missing_out_fence?0:1;
        p->props=calloc(1,sizeof(uint32_t));p->prop_values=calloc(1,sizeof(uint64_t));
        p->props[0]=40;return p;
    }
    assert(fd == 7 && type == DRM_MODE_OBJECT_PLANE && (plane == 1 || plane == 2));
    if (plane == 2 && property_read_failure) { errno = EIO; return NULL; }
    drmModeObjectProperties *res = calloc(1, sizeof(*res));
    res->props = calloc(16, sizeof(uint32_t)); res->prop_values = calloc(16, sizeof(uint64_t));
    for (int i = 0; i < 13; ++i) {
        if ((missing_zpos && i == PEN_ZPOS) || (missing_property && i == PEN_DST_W)) continue;
        if (plane == 2 && ((missing_fb && i == PEN_FB) || (missing_crtc && i == PEN_CRTC))) continue;
        res->props[res->count_props] = 10 + i;
        uint64_t value = 0;
        if (i == PEN_FB) value = plane == 1 ? (host_missing?0:100) : occupied_overlay ? 99 : occupied_fb;
        if (i == PEN_CRTC) value = plane == 1 ? (host_missing?0:50) : occupied_overlay ? 50 : occupied_crtc;
        if (plane == 2 && ((wide_fb && i == PEN_FB) || (wide_crtc && i == PEN_CRTC))) value |= UINT64_C(1) << 32;
        if (i == PEN_ZPOS) value = plane == 1 ? primary_zpos : 0;
        if (i == 12) value = plane == 1 || candidate_primary ? DRM_PLANE_TYPE_PRIMARY : DRM_PLANE_TYPE_OVERLAY;
        res->prop_values[res->count_props++] = value;
    }
    if(plane==2 && window_name){res->props[res->count_props]=23;res->prop_values[res->count_props++]=1;}
    if (plane == 2 && duplicate_fb) {
        res->props[res->count_props] = 10 + PEN_FB;
        res->prop_values[res->count_props++] = occupied_fb;
    }
    if (plane == 2 && excessive_properties) res->count_props = 129;
    return res;
}
void drmModeFreeObjectProperties(drmModeObjectProperties *res)
{
    if (res) { free(res->props); free(res->prop_values); free(res); }
}
drmModePropertyRes *drmModeGetProperty(int fd, uint32_t id)
{
    ++metadata_queries;
    if(flip_test && id==40) {
        drmModePropertyRes *p=calloc(1,sizeof(*p));p->prop_id=40;
        strcpy(p->name,"OUT_FENCE_PTR");return p;
    }
    assert(fd == 7 && id >= 10 && id <= 23);
    drmModePropertyRes *res = calloc(1, sizeof(*res));
    res->prop_id = id; strcpy(res->name, names[id - 10]);
    if (id == PEN_ZPOS + 10) {
        res->flags = DRM_MODE_PROP_RANGE;
        res->count_values = 2; res->values = calloc(2, sizeof(uint64_t)); res->values[1] = 3;
    }
    if(id==23){res->flags=DRM_MODE_PROP_BITMASK;res->count_enums=1;
        res->enums=calloc(1,sizeof(*res->enums));snprintf(res->enums[0].name,sizeof(res->enums[0].name),"%s",window_name);}
    return res;
}
void drmModeFreeProperty(drmModePropertyRes *prop) { free(prop->enums);free(prop->values); free(prop); }
drmModeAtomicReq *drmModeAtomicAlloc(void) { return calloc(1, sizeof(drmModeAtomicReq)); }
void drmModeAtomicFree(drmModeAtomicReq *req) { free(req); }
int drmModeAtomicAddProperty(drmModeAtomicReq *req, uint32_t object, uint32_t prop, uint64_t value)
{
    if(flip_test && object==50) {
        assert(prop==40 && !value);return req->count++;
    }
    /* Reject anything involving primary, cursor, connector or CRTC objects. */
    assert(object == 2 && prop >= 10 && prop < 10 + PEN_PROPERTY_COUNT);
    assert(req->count < 16);
    req->property[req->count] = prop; req->value[req->count] = value;
    return req->count++;
}
int drmModeAtomicCommit(int fd, drmModeAtomicReq *req, uint32_t flags, void *data)
{
    const bool event=flags==(DRM_MODE_ATOMIC_NONBLOCK|DRM_MODE_PAGE_FLIP_EVENT);
    assert(fd==7 && (event?(flip_test&&data):!data));
    assert(flags==0 || flags==DRM_MODE_ATOMIC_TEST_ONLY || event);
    if (flags==DRM_MODE_ATOMIC_TEST_ONLY) {
        bool probe=false;uint64_t z=0;
        for(int i=0;i<req->count;++i){
            if(req->property[i]==PEN_FB+10 && req->value[i]==5000)probe=true;
            if(req->property[i]==PEN_ZPOS+10)z=req->value[i];
        }
        if(probe){++probe_test_count;if(probe_io_error){errno=EIO;return -1;}if(reject_atomic || (reject_underlay && !z)){errno=EINVAL;return -1;}}
        else {++test_count;if(test_failure){errno=EBUSY;return -1;}}
        return 0;
    }
    ++commit_count;
    if (commit_failure) { errno = EBUSY; return -1; }
    if(event){event_cookie=(uintptr_t)data;flip_event=true;}
    for (int i = 0; i < req->count; ++i) {
        if (req->property[i] == PEN_FB + 10) occupied_fb = req->value[i];
        if (req->property[i] == PEN_CRTC + 10) occupied_crtc = req->value[i];
    }
    return 0;
}

int ioctl(int fd,unsigned long op,...)
{
    assert(fd==7);va_list args;va_start(args,op);void *argument=va_arg(args,void*);va_end(args);
    if(op==DRM_IOCTL_MODE_GETFB2) {
        if(query_failure){errno=ENOTTY;return -1;}
        struct drm_mode_fb_cmd2 *fb=argument;assert(fb->fb_id==100);fb->pixel_format=primary_format;
        fb->handles[0]=fb->handles[1]=90;return 0;
    }
    if(op==DRM_IOCTL_MODE_CREATE_DUMB) {
        struct drm_mode_create_dumb *b=argument;b->handle=77;b->pitch=b->width*4;b->size=b->pitch*b->height;return 0;
    }
    if(op==DRM_IOCTL_GEM_CLOSE){assert(((struct drm_gem_close*)argument)->handle==90);++gem_closes;return 0;}
    assert(op==DRM_IOCTL_MODE_DESTROY_DUMB);return 0;
}
int drmModeAddFB2(int fd,uint32_t w,uint32_t h,uint32_t format,const uint32_t handles[4],
    const uint32_t pitches[4],const uint32_t offsets[4],uint32_t *fb,uint32_t flags)
{assert(fd==7&&w&&h&&format&&handles[0]==77&&pitches[0]==w*4&&!offsets[0]&&!flags);*fb=5000;return 0;}
int drmModeRmFB(int fd,uint32_t fb){assert(fd==7&&fb==5000);return 0;}
int drmModeObjectSetProperty(int fd,uint32_t plane,uint32_t type,uint32_t prop,uint64_t value)
{assert(fd==7&&plane==2&&type==DRM_MODE_OBJECT_PLANE&&prop==PEN_ZPOS+10&&value<=3);return 0;}
int drmModeSetPlane(int fd,uint32_t plane,uint32_t crtc,uint32_t fb,uint32_t flags,
    int32_t x,int32_t y,uint32_t w,uint32_t h,uint32_t sx,uint32_t sy,uint32_t sw,uint32_t sh)
{assert(fd==7&&plane==2&&!flags&&!sx&&!sy);if(fb)assert(crtc==50&&x==107&&!y&&w==266&&h==960&&sw==(w<<16)&&sh==(h<<16));
 ++legacy_count;occupied_fb=fb;occupied_crtc=crtc;return 0;}
int drmWaitVBlank(int fd,drmVBlankPtr request)
{assert(fd==7&&request->request.sequence==1);if(vblank_failure){errno=ENOTTY;return -1;}event_cookie=request->request.signal;return 0;}
int poll(struct pollfd *fds,nfds_t count,int timeout)
{assert(count==1&&timeout>0);if(poll_timeout)return 0;fds[0].revents=POLLIN;return 1;}
int drmHandleEvent(int fd,drmEventContextPtr events)
{assert(fd==7&&events->vblank_handler&&events->page_flip_handler);
 if(flip_event)events->page_flip_handler(fd,10,0,0,(void*)event_cookie);
 else events->vblank_handler(fd,10,0,0,(void*)event_cookie);
 return 0;}

static void reset(void)
{
    occupied_fb = occupied_crtc = 0;
    commit_failure = test_failure = changed_mode = missing_zpos = missing_property = false;
    occupied_overlay = caps_failure = false; primary_zpos = 1;
    property_read_failure = missing_fb = missing_crtc = duplicate_fb = wide_fb = wide_crtc = excessive_properties = false;
    commit_count = test_count = 0;
    primary_format=DRM_FORMAT_ARGB8888;atomic_caps_failure=query_failure=reject_underlay=reject_atomic=vblank_failure=false;
    probe_test_count=legacy_count=0;event_cookie=0;
    poll_timeout=false;gem_closes=0;
    flip_test=flip_event=missing_out_fence=false;
    inactive_crtc=probe_io_error=host_missing=false;
    window_name=NULL;candidate_primary=false;
}

#include "../platform/pen-kms.c"

int main(void)
{
    const char compatible[]="rockchip,rk3566-cherry\0rockchip,rk3566\0";
    assert(pen_plane_soc("rockchip",compatible,sizeof(compatible)-1)==PEN_PLANE_RK3566);
    assert(pen_plane_soc("rknpu",compatible,sizeof(compatible)-1)==PEN_PLANE_GENERIC);
    assert(pen_plane_soc("rockchip","rockchip,rk3566-cherry",22)==PEN_PLANE_GENERIC);
    assert(!pen_plane_linear(PEN_PLANE_RK3566,"Smart1-win0"));
    assert(!pen_plane_linear(PEN_PLANE_RK3566,"Esmart1-win0"));
    assert(!pen_plane_linear(PEN_PLANE_RK3566,"Cluster0-win0"));
    assert(pen_plane_linear(PEN_PLANE_RK3568,"Smart1-win0"));
    struct pen_panel_mm mm={0};
    assert(pen_kms_connector_crtc(7,"DSI-1",&mm)==50 && mm.width==50 && mm.height==100);
    drmModeModeInfo native={.hdisplay=480,.vdisplay=960};
    assert(pen_kms_navigation_dpi(&native,mm)==244);
    assert(!pen_kms_navigation_dpi(&native,(struct pen_panel_mm){0,100}));
    assert(!pen_kms_navigation_dpi(&native,(struct pen_panel_mm){50,400}));
    assert(!pen_kms_navigation_dpi(&native,(struct pen_panel_mm){50,76}));
    assert(!pen_kms_navigation_dpi(&native,(struct pen_panel_mm){1,2}));
    assert(pen_kms_connector_crtc(7,"HDMI-A-1",&mm)==51 && !mm.width && !mm.height);
    assert(!pen_kms_connector_crtc(7,"DSI-2",NULL));
    unplugged=true;assert(!pen_kms_connector_crtc(7,"DSI-1",NULL));unplugged=false;
    struct pen_kms kms;
    reset();
    assert(!pen_kms_open(&kms, 7, 0, 266, 960, 107, 0));
    assert(kms.plane == 2 && kms.crtc == 50 && kms.zpos == 0);
    assert(gem_closes==1&&probe_test_count==1);
    const int initial_metadata = metadata_queries, initial_planes = plane_queries;
    assert(!pen_kms_present(&kms, 200, 8));
    assert(metadata_queries == initial_metadata && plane_queries == initial_planes);
    assert(kms.current_fb == 200 && test_count == 1 && commit_count == 1);
    assert(!kms.failure_stage && kms.observed_plane && !kms.observed_fb && !kms.observed_crtc);
    assert(!pen_kms_present(&kms, 201, 8));
    assert(test_count == 1 && kms.current_fb == 201);
    bool *faults[] = {&property_read_failure, &missing_fb, &missing_crtc, &duplicate_fb,
                     &wide_fb, &wide_crtc, &excessive_properties};
    const int errors[] = {EIO, ENOTSUP, ENOTSUP, EPROTO, EBUSY, EBUSY, EPROTO};
    for (size_t i = 0; i < sizeof(faults)/sizeof(faults[0]); ++i) {
        int commits = commit_count;
        *faults[i] = true;
        assert(pen_kms_present(&kms, 202, 8) < 0 && errno == errors[i]);
        const char *stage = i == 0 ? "plane-read" : i == 4 || i == 5 ? "plane-ownership" : "plane-properties";
        assert(!strcmp(kms.failure_stage, stage));
        assert(kms.observed_plane == (i == 4 || i == 5));
        assert(pen_kms_disable(&kms) < 0 && errno == errors[i]);
        assert(!strcmp(kms.failure_stage, stage));
        assert(kms.current_fb == 201 && occupied_fb == 201 && commit_count == commits);
        *faults[i] = false;
    }
    commit_failure = true;
    assert(pen_kms_present(&kms, 202, 8) < 0 && kms.current_fb == 201);
    assert(errno == EBUSY && !strcmp(kms.failure_stage, "atomic-present"));
    assert(kms.observed_plane && kms.observed_fb == 201 && kms.observed_crtc == 50);
    assert(pen_kms_disable(&kms) < 0 && kms.current_fb == 201);
    assert(errno == EBUSY && !strcmp(kms.failure_stage, "atomic-disable"));
    commit_failure = false;
    assert(!pen_kms_disable(&kms) && !kms.current_fb && !occupied_fb);
    assert(metadata_queries == initial_metadata && plane_queries == initial_planes);
    int old_count = commit_count;
    assert(!pen_kms_disable(&kms) && commit_count == old_count);
    occupied_overlay = true;
    assert(pen_kms_present(&kms, 203, 8) < 0 && errno == EBUSY && commit_count == old_count);
    assert(!strcmp(kms.failure_stage, "plane-ownership") && kms.observed_fb == 99 && kms.observed_crtc == 50);
    reset();
    assert(!pen_kms_open(&kms, 7, 0, 266, 960, 107, 0));
    changed_mode = true;
    assert(pen_kms_present(&kms, 200, 8) < 0 && errno == ESTALE && !commit_count);
    assert(!strcmp(kms.failure_stage, "crtc-mode"));
    reset();
    assert(!pen_kms_open(&kms, 7, 0, 266, 960, 107, 0));
    test_failure = true;
    assert(pen_kms_present(&kms, 200, 8) < 0 && !kms.current_fb && !commit_count);
    assert(errno == EBUSY && !strcmp(kms.failure_stage, "atomic-test"));
    reset(); occupied_overlay = true;
    assert(pen_kms_open(&kms, 7, 0, 266, 960, 107, 0) < 0);
    reset(); missing_zpos = true;
    assert(pen_kms_open(&kms, 7, 0, 266, 960, 107, 0) < 0);
    reset(); missing_property = true;
    assert(!pen_kms_open(&kms, 7, 0, 266, 960, 107, 0) && kms.submission==PEN_LEGACY);
    reset(); primary_zpos = 0;
    assert(!pen_kms_open(&kms, 7, 0, 266, 960, 107, 0) && kms.placement==PEN_UPPER_OVERLAY);
    reset(); caps_failure = true;
    assert(pen_kms_open(&kms, 7, 0, 266, 960, 107, 0) < 0);
    reset();
    assert(pen_kms_open(&kms, 7, 0, 960, 266, 0, 0) < 0);
    assert(pen_kms_open(&kms, 7, 0, 266, 960, 215, 0) < 0);
    assert(pen_kms_open(&kms, 7, 0, 266, 960, -1, 0) < 0);
    assert(pen_kms_open(&kms, 7, 99, 266, 960, 107, 0) < 0);
    for(int mode=0;mode<4;++mode){
        reset();
        if(mode==0)primary_format=DRM_FORMAT_XRGB8888;
        if(mode==1)query_failure=true;
        if(mode==2)reject_underlay=true;
        if(mode==3)atomic_caps_failure=true;
        assert(!pen_kms_open(&kms,7,0,266,960,107,0)&&kms.placement==PEN_UPPER_OVERLAY);
        assert(kms.submission==(mode==3?PEN_LEGACY:PEN_ATOMIC));
    }
    reset();reject_atomic=true;
    assert(!pen_kms_open(&kms,7,0,266,960,107,0)&&kms.submission==PEN_LEGACY);
    assert(pen_kms_present(&kms,200,-1)==1&&kms.pending);
    uintptr_t first=event_cookie;
    assert(pen_kms_present(&kms,201,-1)<0&&errno==EBUSY);
    assert(pen_kms_dispatch(&kms)==1&&!kms.pending);
    assert(pen_kms_present(&kms,201,-1)==1);
    uintptr_t second=event_cookie;event_cookie=first;
    assert(!pen_kms_dispatch(&kms)&&kms.pending);
    event_cookie=second;assert(pen_kms_dispatch(&kms)==1);
    assert(!pen_kms_dispatch(&kms));
    assert(!pen_kms_disable(&kms)&&!kms.current_fb&&!kms.pending&&!occupied_fb);
    reset();atomic_caps_failure=vblank_failure=true;
    assert(pen_kms_open(&kms,7,0,266,960,107,0)<0);
    reset();assert(!pen_kms_open_mode(&kms,7,0,266,960,107,0,PEN_DISPLAY_UPPER_ATOMIC));
    assert(kms.placement==PEN_UPPER_OVERLAY&&kms.submission==PEN_ATOMIC);
    assert(!pen_kms_resume(&kms));
    primary_zpos=3;assert(pen_kms_resume(&kms)<0&&errno==ESTALE);
    reset();assert(!pen_kms_open_mode(&kms,7,0,266,960,107,0,PEN_DISPLAY_UPPER_LEGACY));
    assert(kms.submission==PEN_LEGACY);
    reset();atomic_caps_failure=true;
    assert(!pen_kms_open(&kms,7,0,266,960,107,0));
    vblank_failure=true;
    assert(pen_kms_present(&kms,202,-1)<0&&kms.current_fb==202&&kms.completion_failed);
    assert(pen_kms_present(&kms,203,-1)<0&&legacy_count==1);
    vblank_failure=false;assert(!pen_kms_disable(&kms)&&!kms.current_fb);
    reset();atomic_caps_failure=poll_timeout=true;
    assert(pen_kms_open(&kms,7,0,266,960,107,0)<0&&kms.pending);
    reset();atomic_caps_failure=true;
    assert(pen_kms_open_mode(&kms,7,0,266,960,107,0,PEN_DISPLAY_UPPER_ATOMIC)<0);
    reset();inactive_crtc=true;
    assert(pen_kms_open(&kms,7,0,266,960,107,0)<0&&errno==EAGAIN);
    reset();assert(!pen_kms_open_mode(&kms,7,0,266,960,107,0,PEN_DISPLAY_UPPER_ATOMIC));
    assert(!pen_kms_present(&kms,201,-1));
    inactive_crtc=true;
    int asleep_commits=commit_count;
    assert(!pen_kms_display_active(&kms)&&errno==EAGAIN&&!strcmp(kms.failure_stage,"crtc-inactive"));
    assert(pen_kms_present(&kms,202,-1)<0&&errno==EAGAIN&&commit_count==asleep_commits);
    assert(!pen_kms_disable(&kms)&&!kms.current_fb&&!occupied_fb);
    assert(pen_kms_resume(&kms)<0&&errno==EAGAIN);
    inactive_crtc=false;host_missing=true;
    assert(pen_kms_resume(&kms)<0&&errno==EAGAIN&&!strcmp(kms.failure_stage,"resume-host-pending"));
    host_missing=false;assert(!pen_kms_resume(&kms));
    assert(!pen_kms_present(&kms,202,-1));
    inactive_crtc=true;occupied_fb=occupied_crtc=0;asleep_commits=commit_count;
    assert(!pen_kms_disable(&kms)&&!kms.current_fb&&commit_count==asleep_commits);
    inactive_crtc=false;assert(!pen_kms_resume(&kms));
    assert(!pen_kms_present(&kms,203,-1));
    inactive_crtc=true;occupied_overlay=true;asleep_commits=commit_count;
    assert(pen_kms_disable(&kms)<0&&errno==EBUSY&&kms.current_fb==203&&commit_count==asleep_commits);
    occupied_overlay=false;inactive_crtc=false;changed_mode=true;
    assert(pen_kms_display_active(&kms)<0&&errno==ESTALE);
    assert(pen_kms_present(&kms,204,-1)<0&&errno==ESTALE);
    assert(!pen_kms_disable(&kms));
    reset();probe_io_error=true;
    assert(pen_kms_open(&kms,7,0,266,960,107,0)<0&&errno==EIO&&probe_test_count==1&&!legacy_count);
    reset();candidate_primary=true;window_name="Smart0-win0";
    assert(!open_mode_policy(&kms,7,0,266,960,107,0,PEN_DISPLAY_AUTO,PEN_PLANE_RK3566));
    assert(kms.plane==2&&kms.primary==1&&kms.selected_type==DRM_PLANE_TYPE_PRIMARY);
    assert(!pen_kms_present(&kms,201,-1));assert(!pen_kms_disable(&kms));
    reset();candidate_primary=true;window_name="Smart0-win0";
    assert(open_mode_policy(&kms,7,0,266,960,107,0,PEN_DISPLAY_AUTO,PEN_PLANE_GENERIC)<0&&!commit_count);
    reset();candidate_primary=true;window_name="Smart0-win0";occupied_overlay=true;
    assert(open_mode_policy(&kms,7,0,266,960,107,0,PEN_DISPLAY_AUTO,PEN_PLANE_RK3566)<0&&!commit_count);
    const char *bad_windows[]={"Smart1-win0","Esmart1-win0","Cluster0-win0","Cluster1-win0",""};
    for(unsigned i=0;i<sizeof(bad_windows)/sizeof(*bad_windows);++i){
        reset();window_name=bad_windows[i];
        assert(open_mode_policy(&kms,7,0,266,960,107,0,PEN_DISPLAY_AUTO,PEN_PLANE_RK3566)<0&&!commit_count);
    }
    puts("pen-kms: capability selection, inactive-primary ownership, mirror/AFBC rejection, sleep and retirement passed");
    return 0;
}

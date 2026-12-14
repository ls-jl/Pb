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
#define _POSIX_C_SOURCE 200809L
#include "pen-kms.h"
#include "pen-plane-capabilities.h"

#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <poll.h>
#include <time.h>
#include <drm_fourcc.h>
#include <xf86drm.h>
#include <fcntl.h>
#include <unistd.h>

static const char *const property_names[PEN_PROPERTY_COUNT] = {
    "FB_ID", "CRTC_ID", "SRC_X", "SRC_Y", "SRC_W", "SRC_H",
    "CRTC_X", "CRTC_Y", "CRTC_W", "CRTC_H", "zpos", "IN_FENCE_FD"
};

struct plane_info {
    uint32_t id, possible_crtcs, type, fb, crtc;
    uint32_t properties[PEN_PROPERTY_COUNT];
    uint64_t zpos, min_zpos, max_zpos;
    bool has_zpos, mutable_zpos, xrgb, argb;
    char name[DRM_PROP_NAME_LEN];
};

static enum pen_plane_soc plane_soc(int fd)
{
    drmVersionPtr version=drmGetVersion(fd);
    if(!version)return PEN_PLANE_GENERIC;
    enum pen_plane_soc soc=PEN_PLANE_GENERIC;
    if(version->name && version->name_len==8 && !memcmp(version->name,"rockchip",8)) {
        int compatible=open("/sys/firmware/devicetree/base/compatible",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
        if(compatible>=0) {
            char bytes[513];ssize_t count;
            do{count=read(compatible,bytes,sizeof(bytes));}while(count<0 && errno==EINTR);
            if(count>0)soc=pen_plane_soc("rockchip",bytes,(size_t)count);
            close(compatible);
        }
    }
    drmFreeVersion(version);return soc;
}

static drmModeAtomicReq *present_request(struct pen_kms *, uint32_t, int);
static _Thread_local struct pen_kms *dispatching;
static uintptr_t next_cookie;

static void pen_kms_completed(int fd, void *cookie, bool flip)
{
    if (dispatching && dispatching->fd==fd && dispatching->pending &&
        (dispatching->flip_event_property!=0)==flip &&
        dispatching->completion_cookie==(uintptr_t)cookie) dispatching->pending=false;
}

static void vblank_complete(int fd, unsigned sequence, unsigned sec, unsigned usec, void *cookie)
{ (void)sequence;(void)sec;(void)usec;pen_kms_completed(fd,cookie,false); }

static void pen_kms_flip_complete(int fd, unsigned sequence, unsigned sec, unsigned usec, void *cookie)
{ (void)sequence;(void)sec;(void)usec;pen_kms_completed(fd,cookie,true); }

int pen_kms_dispatch(struct pen_kms *kms)
{
    if (dispatching) { errno=EBUSY; return -1; }
    drmEventContext events={0};
    events.version=2;events.vblank_handler=vblank_complete;events.page_flip_handler=pen_kms_flip_complete;
    bool waiting=kms->pending;
    dispatching=kms;
    int result=drmHandleEvent(kms->fd,&events);
    dispatching=NULL;
    return result<0?-1:waiting && !kms->pending;
}

static int queue_completion(struct pen_kms *kms)
{
    if (next_cookie==UINTPTR_MAX) { errno=EOVERFLOW; return -1; }
    drmVBlank request={0};
    request.request.type=(drmVBlankSeqType)(_DRM_VBLANK_RELATIVE|_DRM_VBLANK_EVENT|
        ((kms->pipe<<_DRM_VBLANK_HIGH_CRTC_SHIFT)&_DRM_VBLANK_HIGH_CRTC_MASK));
    request.request.sequence=1;
    request.request.signal=++next_cookie;
    kms->completion_cookie=next_cookie;
    kms->pending=true;
    if (drmWaitVBlank(kms->fd,&request)) { kms->pending=false; return -1; }
    return 0;
}

static uint64_t now_ms(void)
{
    struct timespec now;
    return clock_gettime(CLOCK_MONOTONIC,&now)?0:(uint64_t)now.tv_sec*1000+now.tv_nsec/1000000;
}

/* Used only for initialization and withdrawal, never the normal repaint path. */
static int wait_completion(struct pen_kms *kms)
{
    uint64_t start=now_ms();
    if (!start) { errno=EIO; return -1; }
    while (kms->pending) {
        uint64_t now=now_ms();
        if (!now || now<start || now-start>=100) { errno=ETIMEDOUT; return -1; }
        struct pollfd fd={.fd=kms->fd,.events=POLLIN};
        int result=poll(&fd,1,(int)(100-(now-start)));
        if (result<0 && errno==EINTR) continue;
        if (result<0) return -1;
        if (!result) { errno=ETIMEDOUT; return -1; }
        if (!(fd.revents&POLLIN) || pen_kms_dispatch(kms)<0) { errno=EIO; return -1; }
    }
    return 0;
}

int pen_kms_enable_flip_events(struct pen_kms *kms)
{
    kms->failure_stage="flip-capability";
    if(kms->submission!=PEN_ATOMIC || kms->current_fb || kms->pending) {errno=EBUSY;return -1;}
    drmModeObjectProperties *props=drmModeObjectGetProperties(kms->fd,kms->crtc,DRM_MODE_OBJECT_CRTC);
    if(!props)return -1;
    uint32_t property=0;unsigned found=0;
    for(uint32_t i=0;i<props->count_props;++i) {
        drmModePropertyRes *p=drmModeGetProperty(kms->fd,props->props[i]);
        if(!p){int error=errno;drmModeFreeObjectProperties(props);errno=error;return -1;}
        if(!strcmp(p->name,"OUT_FENCE_PTR")) {property=p->prop_id;++found;}
        drmModeFreeProperty(p);
    }
    drmModeFreeObjectProperties(props);
    if(found!=1){errno=ENOTSUP;return -1;}
    kms->flip_event_property=property;kms->failure_stage=NULL;return 0;
}

static int test_candidate(struct pen_kms *kms)
{
    if (kms->submission==PEN_LEGACY) {
        kms->failure_stage="vblank-proof";
        return queue_completion(kms) || wait_completion(kms) ? -1:0;
    }
    struct drm_mode_create_dumb buffer={.width=(uint32_t)kms->width,.height=(uint32_t)kms->height,.bpp=32};
    kms->failure_stage="probe-allocation";
    if (ioctl(kms->fd,DRM_IOCTL_MODE_CREATE_DUMB,&buffer)) return -1;
    uint32_t fb=0,handles[4]={buffer.handle},pitches[4]={buffer.pitch},offsets[4]={0};
    int result=drmModeAddFB2(kms->fd,kms->width,kms->height,kms->format,handles,pitches,offsets,&fb,0);
    if (!result) {
        drmModeAtomicReq *req=present_request(kms,fb,-1);
        kms->failure_stage="atomic-probe";
        result=req?drmModeAtomicCommit(kms->fd,req,DRM_MODE_ATOMIC_TEST_ONLY,NULL):-1;
        if (req) drmModeAtomicFree(req);
    }
    int error=errno;
    if (fb && drmModeRmFB(kms->fd,fb) && !result) {result=-1;error=errno;}
    struct drm_mode_destroy_dumb destroy={.handle=buffer.handle};
    if (ioctl(kms->fd,DRM_IOCTL_MODE_DESTROY_DUMB,&destroy) && !result) {result=-1;error=errno;}
    errno=error;
    return result;
}

static const char *connector_type_name(uint32_t type)
{
    static const char *const names[] = {
        [DRM_MODE_CONNECTOR_VGA] = "VGA", [DRM_MODE_CONNECTOR_DVII] = "DVI-I",
        [DRM_MODE_CONNECTOR_DVID] = "DVI-D", [DRM_MODE_CONNECTOR_DVIA] = "DVI-A",
        [DRM_MODE_CONNECTOR_Composite] = "Composite", [DRM_MODE_CONNECTOR_SVIDEO] = "SVIDEO",
        [DRM_MODE_CONNECTOR_LVDS] = "LVDS", [DRM_MODE_CONNECTOR_Component] = "Component",
        [DRM_MODE_CONNECTOR_9PinDIN] = "DIN", [DRM_MODE_CONNECTOR_DisplayPort] = "DP",
        [DRM_MODE_CONNECTOR_HDMIA] = "HDMI-A", [DRM_MODE_CONNECTOR_HDMIB] = "HDMI-B",
        [DRM_MODE_CONNECTOR_TV] = "TV", [DRM_MODE_CONNECTOR_eDP] = "eDP",
        [DRM_MODE_CONNECTOR_VIRTUAL] = "Virtual", [DRM_MODE_CONNECTOR_DSI] = "DSI",
        [DRM_MODE_CONNECTOR_DPI] = "DPI", [DRM_MODE_CONNECTOR_WRITEBACK] = "Writeback",
        [DRM_MODE_CONNECTOR_SPI] = "SPI",
#ifdef DRM_MODE_CONNECTOR_USB
        [DRM_MODE_CONNECTOR_USB] = "USB",
#endif
    };
    return type < sizeof(names)/sizeof(*names) ? names[type] : NULL;
}

static int inspect_plane(int fd, uint32_t id, struct plane_info *info)
{
    drmModePlane *plane = drmModeGetPlane(fd, id);
    drmModeObjectProperties *props = drmModeObjectGetProperties(fd, id, DRM_MODE_OBJECT_PLANE);
    if (!plane || !props) {
        drmModeFreePlane(plane);
        drmModeFreeObjectProperties(props);
        return -1;
    }
    memset(info, 0, sizeof(*info));
    info->id = id;
    info->type = UINT32_MAX;
    info->possible_crtcs = plane->possible_crtcs;
    for (uint32_t i = 0; i < plane->count_formats; ++i) {
        info->xrgb |= plane->formats[i] == DRM_FORMAT_XRGB8888;
        info->argb |= plane->formats[i] == DRM_FORMAT_ARGB8888;
    }
    for (uint32_t i = 0; i < props->count_props; ++i) {
        drmModePropertyRes *prop = drmModeGetProperty(fd, props->props[i]);
        if (!prop) goto fail;
        uint64_t value = props->prop_values[i];
        if (!strcmp(prop->name, "type")) info->type = (uint32_t)value;
        if(!strcmp(prop->name,"NAME") && (prop->flags&DRM_MODE_PROP_BITMASK) && prop->count_enums<=64) {
            for(int j=0;j<prop->count_enums;++j)if(prop->enums[j].value<64 &&
                value&(UINT64_C(1)<<prop->enums[j].value)) {
                if(info->name[0]){drmModeFreeProperty(prop);errno=EPROTO;goto fail;}
                snprintf(info->name,sizeof(info->name),"%s",prop->enums[j].name);
            }
        }
        for (int j = 0; j < PEN_PROPERTY_COUNT; ++j) {
            if (strcmp(prop->name, property_names[j])) continue;
            info->properties[j] = prop->prop_id;
            if (j == PEN_FB) info->fb = (uint32_t)value;
            if (j == PEN_CRTC) info->crtc = (uint32_t)value;
            if (j == PEN_ZPOS) {
                info->has_zpos = true;
                info->zpos = info->min_zpos = info->max_zpos = value;
                if (!(prop->flags & DRM_MODE_PROP_IMMUTABLE) &&
                    (prop->flags & DRM_MODE_PROP_RANGE) && prop->count_values == 2) {
                    info->mutable_zpos = true;
                    info->min_zpos = prop->values[0];
                    info->max_zpos = prop->values[1];
                }
            }
        }
        drmModeFreeProperty(prop);
    }
    drmModeFreePlane(plane);
    drmModeFreeObjectProperties(props);
    return 0;
fail:
    drmModeFreePlane(plane);
    drmModeFreeObjectProperties(props);
    return -1;
}

/* Resolve the sysfs connector against the already-open card. Current avoids
 * probing outputs or changing their modes during the MiniApp session. */
uint32_t pen_kms_connector_crtc(int fd, const char *name, struct pen_panel_mm *panel)
{
    if (panel) *panel=(struct pen_panel_mm){0};
    drmModeRes *res=drmModeGetResources(fd);
    if (!res) return 0;
    uint32_t crtc=0;
    for (int i=0;i<res->count_connectors;++i) {
        drmModeConnector *c=drmModeGetConnectorCurrent(fd,res->connectors[i]);
        if (!c) continue;
        const char *type=connector_type_name(c->connector_type);
        char connector[64];
        bool match=type && snprintf(connector,sizeof(connector),"%s-%u",type,c->connector_type_id)>0 &&
            !strcmp(connector,name);
        if (match && c->connection==DRM_MODE_CONNECTED && c->encoder_id) {
            drmModeEncoder *encoder=drmModeGetEncoder(fd,c->encoder_id);
            if (encoder) {
                crtc=encoder->crtc_id;
                if (panel && crtc && (c->connector_type==DRM_MODE_CONNECTOR_DSI ||
                    c->connector_type==DRM_MODE_CONNECTOR_eDP ||
                    c->connector_type==DRM_MODE_CONNECTOR_LVDS ||
                    c->connector_type==DRM_MODE_CONNECTOR_DPI))
                    *panel=(struct pen_panel_mm){c->mmWidth,c->mmHeight};
                drmModeFreeEncoder(encoder);
            }
        }
        drmModeFreeConnector(c);
        if (match) break;
    }
    drmModeFreeResources(res);
    return crtc;
}

unsigned pen_kms_navigation_dpi(const drmModeModeInfo *mode, struct pen_panel_mm panel)
{
    if (!panel.width || !panel.height) return 0;
    double x=25.4*mode->hdisplay/panel.width, y=25.4*mode->vdisplay/panel.height;
    double high=x>y?x:y, low=x>y?y:x;
    if (low<100 || high>650 || high>low*1.15) return 0;
    return (unsigned)((x+y)/2+0.5);
}

int pen_kms_parent_geometry(struct pen_kms *kms,int fd,uint32_t hint,int width,int height,int x,int y)
{
    memset(kms,0,sizeof(*kms));kms->fd=fd;
    if(!hint || width<64 || height<64 || width>2048 || height>2048 || x<0 || y<0){errno=EINVAL;return -1;}
    drmModeCrtc *crtc=drmModeGetCrtc(fd,hint);
    if(!crtc)return -1;
    bool valid=crtc->mode_valid && width<=crtc->mode.hdisplay && height<=crtc->mode.vdisplay &&
        x<=crtc->mode.hdisplay-width && y<=crtc->mode.vdisplay-height;
    if(valid){kms->crtc=hint;kms->mode=crtc->mode;kms->width=width;kms->height=height;
        kms->x=x;kms->y=y;kms->format=DRM_FORMAT_XRGB8888;kms->placement=PEN_UPPER_OVERLAY;}
    drmModeFreeCrtc(crtc);
    if(!valid){errno=EINVAL;return -1;}
    return 0;
}

static int open_mode_policy(struct pen_kms *kms, int fd, uint32_t hint,
                 int width, int height, int x, int y, enum pen_display_preset preset,enum pen_plane_soc soc)
{
    memset(kms, 0, sizeof(*kms));
    kms->fd = fd;
    if (width < 64 || height < 64 || width > 4096 || height > 4096 || x < 0 || y < 0) {
        errno = EINVAL;
        return -1;
    }
    kms->failure_stage="universal-planes";
    if (drmSetClientCap(fd, DRM_CLIENT_CAP_UNIVERSAL_PLANES, 1)) return -1;
    errno=0;
    bool atomic=drmSetClientCap(fd, DRM_CLIENT_CAP_ATOMIC, 1)==0;
    if(!atomic){kms->first_failure_stage="atomic-client";kms->first_error=errno;}
    if (preset>PEN_DISPLAY_UPPER_LEGACY) {errno=EINVAL;return -1;}
    kms->failure_stage="crtc-query";
    drmModeRes *res = drmModeGetResources(fd);
    if (!res) return -1;
    int pipe = -1, active_count = 0;
    for (int i = 0; i < res->count_crtcs; ++i) {
        drmModeCrtc *crtc = drmModeGetCrtc(fd, res->crtcs[i]);
        if (!crtc) goto fail_res;
        if (crtc->mode_valid && (!hint || crtc->crtc_id == hint)) {
            ++active_count;
            pipe = i;
            kms->crtc = crtc->crtc_id;
            kms->mode = crtc->mode;
        }
        drmModeFreeCrtc(crtc);
    }
    if(!active_count){errno=EAGAIN;goto fail_res;}
    if (active_count != 1 || pipe < 0 || pipe >= 32 ||
        width > kms->mode.hdisplay || height > kms->mode.vdisplay ||
        x > kms->mode.hdisplay - width || y > kms->mode.vdisplay - height) {
        errno = EINVAL;
        goto fail_res;
    }
    drmModePlaneRes *planes = drmModeGetPlaneResources(fd);
    if (!planes) goto fail_res;
    /* A bounded snapshot, rather than assuming primary zpos is always 1. */
    if (!planes->count_planes || planes->count_planes > 128) {
        errno = EOVERFLOW;
        goto fail_planes;
    }
    struct plane_info entries[128];
    int primary=-1;
    uint64_t min_occupied_z = UINT64_MAX;
    bool occupied = false;
    for (uint32_t i = 0; i < planes->count_planes; ++i) {
        if (inspect_plane(fd, planes->planes[i], &entries[i])) goto fail_planes;
        struct plane_info *entry = &entries[i];
        if (entry->crtc != kms->crtc || !entry->fb) continue;
        /* Missing zpos cannot prove that we are below MiniApp. */
        if (!entry->has_zpos) { errno = ENOTSUP; goto fail_planes; }
        occupied = true;
        if (entry->type==DRM_PLANE_TYPE_PRIMARY) {
            if (primary>=0) {errno=EPROTO;goto fail_planes;}
            primary=(int)i;
        }
        if (entry->zpos < min_occupied_z) min_occupied_z = entry->zpos;
    }
    if (!occupied || primary<0) { errno = EAGAIN; goto fail_planes; }
    kms->primary=entries[primary].id;kms->pipe=(uint32_t)pipe;
    struct drm_mode_fb_cmd2 host={.fb_id=entries[primary].fb};
    kms->failure_stage="primary-query";
    errno=0;
    bool alpha=ioctl(fd,DRM_IOCTL_MODE_GETFB2,&host)==0;
    if(!alpha && !kms->first_failure_stage){kms->first_failure_stage="primary-query";kms->first_error=errno;}
    if (alpha) {
        kms->primary_format=host.pixel_format;
        for (unsigned i=0;i<4;++i) if (host.handles[i]) {
            bool seen=false;for(unsigned j=0;j<i;++j)seen|=host.handles[j]==host.handles[i];
            if (!seen) {struct drm_gem_close release={.handle=host.handles[i]};ioctl(fd,DRM_IOCTL_GEM_CLOSE,&release);}
        }
        alpha=host.pixel_format==DRM_FORMAT_ARGB8888;
        if(!alpha && !kms->first_failure_stage){kms->first_failure_stage="primary-format";kms->first_error=ENOTSUP;}
    }
    errno=0;
    drmModePlane *check=drmModeGetPlane(fd,kms->primary);
    if(!check)goto fail_planes;
    bool consistent=check && check->fb_id==host.fb_id && check->crtc_id==kms->crtc;
    drmModeFreePlane(check);
    if (!consistent) {errno=EAGAIN;goto fail_planes;}
    const bool host_order=entries[primary].has_zpos;
    uint64_t host_z=entries[primary].zpos;
    kms->failure_stage="plane-order";
    for (int path=0;path<3;++path) {
      bool upper=path!=0,legacy=path==2;
      if ((!upper&&!alpha) || (!legacy&&!atomic) || !host_order ||
          (preset==PEN_DISPLAY_UPPER_ATOMIC && path!=1) ||
          (preset==PEN_DISPLAY_UPPER_LEGACY && path!=2))continue;
      for(int kind=0;kind<2;++kind) {
      for (uint32_t i = 0; i < planes->count_planes; ++i) {
        struct plane_info *entry = &entries[i];
        bool candidate=kind==0?entry->type==DRM_PLANE_TYPE_OVERLAY:
            entry->type==DRM_PLANE_TYPE_PRIMARY && pen_plane_unused_primary(soc,entry->name);
        if (!candidate || !pen_plane_linear(soc,entry->name) || entry->crtc || entry->fb ||
            !(entry->possible_crtcs & (1u << pipe)) || !entry->has_zpos ||
            (!entry->xrgb && !entry->argb)) continue;
        uint64_t z=entry->min_zpos;
        if (upper) {
            if(host_z==UINT64_MAX || entry->max_zpos<=host_z)continue;
            if(z<=host_z)z=host_z+1;
        } else if(z>=min_occupied_z)continue;
        bool complete = true;
        for (int j = PEN_FB; j <= (legacy?PEN_CRTC:PEN_DST_H); ++j) complete &= entry->properties[j] != 0;
        if (!complete) continue;
        kms->plane = entry->id;
        kms->selected_type=entry->type;
        kms->format = entry->xrgb ? DRM_FORMAT_XRGB8888 : DRM_FORMAT_ARGB8888;
        kms->mutable_zpos = entry->mutable_zpos;
        kms->zpos = z;kms->original_zpos=entry->zpos;
        kms->placement=upper?PEN_UPPER_OVERLAY:PEN_UNDERLAY;
        kms->submission=legacy?PEN_LEGACY:PEN_ATOMIC;
        memcpy(kms->properties, entry->properties, sizeof(kms->properties));
        kms->width = width; kms->height = height; kms->x = x; kms->y = y;
        if (test_candidate(kms)) {
            if(!kms->first_failure_stage){kms->first_failure_stage=kms->failure_stage;kms->first_error=errno;}
            if (kms->pending || (errno!=EINVAL && errno!=ENOSYS && errno!=ENOTSUP &&
                errno!=EOPNOTSUPP && errno!=ENOTTY)) goto fail_planes;
            continue;
        }
        kms->failure_stage=NULL;
        drmModeFreePlaneResources(planes);
        drmModeFreeResources(res);
        return 0;
      }
      }
    }
    errno = ENOSPC;
fail_planes:
    drmModeFreePlaneResources(planes);
fail_res:
    drmModeFreeResources(res);
    return -1;
}

int pen_kms_open_mode(struct pen_kms *kms,int fd,uint32_t hint,int width,int height,int x,int y,
    enum pen_display_preset preset)
{ return open_mode_policy(kms,fd,hint,width,height,x,y,preset,plane_soc(fd)); }

int pen_kms_open(struct pen_kms *kms,int fd,uint32_t hint,int width,int height,int x,int y)
{ return pen_kms_open_mode(kms,fd,hint,width,height,x,y,PEN_DISPLAY_AUTO); }

int pen_kms_display_active(struct pen_kms *kms)
{
    kms->failure_stage="crtc-read";
    drmModeCrtc *crtc=drmModeGetCrtc(kms->fd,kms->crtc);
    if(!crtc)return -1;
    bool active=crtc->mode_valid;
    bool unchanged=active && !memcmp(&crtc->mode,&kms->mode,sizeof(kms->mode));
    drmModeFreeCrtc(crtc);
    if(!active){kms->failure_stage="crtc-inactive";errno=EAGAIN;return 0;}
    if(!unchanged){kms->failure_stage="crtc-mode";errno=ESTALE;return -1;}
    kms->failure_stage=NULL;return 1;
}

static int still_owned(struct pen_kms *kms,bool require_active)
{
    /* Property IDs are immutable for this open DRM object. Read fresh values,
     * not their names/format metadata, on every present and disable. */
    kms->failure_stage = "plane-read";
    drmModeObjectProperties *props = drmModeObjectGetProperties(kms->fd, kms->plane, DRM_MODE_OBJECT_PLANE);
    if (!props) return -1;
    kms->failure_stage = "plane-properties";
    uint64_t fb = 0, owner = 0;
    bool found_fb = false, found_owner = false;
    if (!kms->properties[PEN_FB] || !kms->properties[PEN_CRTC] ||
        kms->properties[PEN_FB] == kms->properties[PEN_CRTC] || props->count_props > 128) {
        errno = EPROTO;
        goto invalid;
    }
    for (uint32_t i = 0; i < props->count_props; ++i) {
        if (props->props[i] == kms->properties[PEN_FB]) {
            if (found_fb) { errno = EPROTO; goto invalid; }
            fb = props->prop_values[i];found_fb = true;
        } else if (props->props[i] == kms->properties[PEN_CRTC]) {
            if (found_owner) { errno = EPROTO; goto invalid; }
            owner = props->prop_values[i];found_owner = true;
        }
    }
    if (!found_fb || !found_owner) { errno = ENOTSUP; goto invalid; }
    drmModeFreeObjectProperties(props);
    kms->observed_fb = fb; kms->observed_crtc = owner; kms->observed_plane = true;
    kms->failure_stage = "plane-ownership";
    if (fb != kms->current_fb || owner != (kms->current_fb ? kms->crtc : 0)) {
        errno = EBUSY;
        return -1;
    }
    if(require_active && pen_kms_display_active(kms)!=1)return -1;
    return 0;
invalid:
    drmModeFreeObjectProperties(props);
    return -1;
}

static int add(drmModeAtomicReq *req, struct pen_kms *kms, int property, uint64_t value)
{
    if (!kms->properties[property]) { errno = ENOTSUP; return -1; }
    return drmModeAtomicAddProperty(req, kms->plane, kms->properties[property], value) < 0 ? -1 : 0;
}

int pen_kms_resume(struct pen_kms *kms)
{
    if(still_owned(kms,true))return -1;
    kms->failure_stage="resume-order";
    struct plane_info host,own;
    if(inspect_plane(kms->fd,kms->primary,&host) || inspect_plane(kms->fd,kms->plane,&own))return -1;
    if(!host.fb && !host.crtc){kms->failure_stage="resume-host-pending";errno=EAGAIN;return -1;}
    if(!host.has_zpos || !own.has_zpos || host.crtc!=kms->crtc || !host.fb || own.fb || own.crtc ||
        (own.zpos!=kms->original_zpos && own.zpos!=kms->zpos) ||
        (kms->placement==PEN_UPPER_OVERLAY?kms->zpos<=host.zpos:kms->zpos>=host.zpos)) {
        errno=ESTALE;return -1;
    }
    kms->failure_stage=NULL;return 0;
}

static drmModeAtomicReq *present_request(struct pen_kms *kms, uint32_t fb, int fence)
{
    if (!fb) { kms->failure_stage = "framebuffer"; errno = EINVAL; return NULL; }
    if (still_owned(kms,true)) return NULL;
    kms->failure_stage = "request-allocate";
    drmModeAtomicReq *req = drmModeAtomicAlloc();
    if (!req) return NULL;
    kms->failure_stage = "request-properties";
    int ret = add(req, kms, PEN_FB, fb) | add(req, kms, PEN_CRTC, kms->crtc);
    const uint64_t values[] = {0, 0, (uint64_t)kms->width << 16,
        (uint64_t)kms->height << 16, (uint64_t)kms->x, (uint64_t)kms->y,
        (uint64_t)kms->width, (uint64_t)kms->height};
    for (int i = PEN_SRC_X; i <= PEN_DST_H; ++i) ret |= add(req, kms, i, values[i - PEN_SRC_X]);
    if (kms->mutable_zpos) ret |= add(req, kms, PEN_ZPOS, kms->zpos);
    if (fence >= 0) ret |= add(req, kms, PEN_FENCE, (uint64_t)(int64_t)fence);
    /* Include CRTC state for PAGE_FLIP_EVENT without requesting an output
     * fence or altering ACTIVE, mode, primary or cursor state. */
    if (kms->flip_event_property &&
        drmModeAtomicAddProperty(req,kms->crtc,kms->flip_event_property,0)<0) ret=-1;
    if (ret) { int error = errno; drmModeAtomicFree(req); errno = error; return NULL; }
    return req;
}

int pen_kms_present(struct pen_kms *kms, uint32_t fb, int fence)
{
    kms->failure_stage = NULL; kms->observed_plane = false;
    if(kms->pending || kms->completion_failed){errno=EBUSY;return -1;}
    if(kms->submission==PEN_LEGACY) {
        if(!fb || fence>=0){errno=EINVAL;return -1;}
        if(still_owned(kms,true))return -1;
        kms->failure_stage="legacy-order";
        if(kms->mutable_zpos && drmModeObjectSetProperty(kms->fd,kms->plane,DRM_MODE_OBJECT_PLANE,
            kms->properties[PEN_ZPOS],kms->zpos))return -1;
        kms->failure_stage="legacy-present";
        if(drmModeSetPlane(kms->fd,kms->plane,kms->crtc,fb,0,kms->x,kms->y,kms->width,kms->height,
            0,0,(uint32_t)kms->width<<16,(uint32_t)kms->height<<16))return -1;
        kms->current_fb=fb;
        kms->failure_stage="legacy-completion";
        if(queue_completion(kms)){kms->completion_failed=true;return -1;}
        return 1;
    }
    drmModeAtomicReq *req = present_request(kms, fb, fence);
    if (!req) return -1;
    int ret = 0;
    if (!kms->tested) {
        kms->failure_stage = "atomic-test";
        ret = drmModeAtomicCommit(kms->fd, req, DRM_MODE_ATOMIC_TEST_ONLY, NULL);
    }
    const bool flip=kms->flip_event_property!=0;
    if(!ret && flip) {
        if(next_cookie==UINTPTR_MAX){errno=EOVERFLOW;ret=-1;}
        else {kms->completion_cookie=++next_cookie;kms->pending=true;}
    }
    if (!ret) {
        kms->failure_stage = "atomic-present";
        ret = drmModeAtomicCommit(kms->fd, req,
            flip?DRM_MODE_ATOMIC_NONBLOCK|DRM_MODE_PAGE_FLIP_EVENT:0,
            flip?(void*)kms->completion_cookie:NULL);
    }
    if(ret && flip){kms->pending=false;kms->completion_cookie=0;}
    if (!ret) { kms->tested = true; kms->current_fb = fb; kms->failure_stage = NULL; }
    int error = errno;
    drmModeAtomicFree(req);
    errno = error;
    return ret ? ret : flip ? 1 : 0;
}

int pen_kms_disable(struct pen_kms *kms)
{
    kms->failure_stage = NULL; kms->observed_plane = false;
    if (!kms->current_fb) return 0;
    if(kms->flip_event_property && kms->pending) {
        kms->failure_stage="flip-retirement";
        if(wait_completion(kms)){kms->completion_failed=true;return -1;}
    }
    /* Withdrawal changes only our plane, even if the host powered its CRTC
     * off first. A fresh zero/zero read also proves that the host retired it. */
    if (still_owned(kms,false)) {
        if(!kms->observed_plane || strcmp(kms->failure_stage,"plane-ownership") ||
            kms->observed_fb || kms->observed_crtc)return -1;
        kms->current_fb=0;kms->pending=false;kms->completion_failed=false;
        kms->completion_cookie=0;kms->tested=false;kms->failure_stage=NULL;return 0;
    }
    if(kms->submission==PEN_LEGACY) {
        kms->failure_stage="legacy-disable";
        if(drmModeSetPlane(kms->fd,kms->plane,0,0,0,0,0,0,0,0,0,0,0))return -1;
        /* Supersede the old event, but retain current_fb until off is proven. */
        if(queue_completion(kms) || wait_completion(kms)){kms->completion_failed=true;return -1;}
        kms->current_fb=0;kms->completion_failed=false;
        if(kms->mutable_zpos && drmModeObjectSetProperty(kms->fd,kms->plane,DRM_MODE_OBJECT_PLANE,
            kms->properties[PEN_ZPOS],kms->original_zpos))return -1;
        kms->failure_stage=NULL;return 0;
    }
    kms->failure_stage = "request-allocate";
    drmModeAtomicReq *req = drmModeAtomicAlloc();
    if (!req) return -1;
    kms->failure_stage = "request-properties";
    int ret = add(req, kms, PEN_FB, 0) | add(req, kms, PEN_CRTC, 0);
    if(kms->mutable_zpos)ret|=add(req,kms,PEN_ZPOS,kms->original_zpos);
    if (!ret) {
        kms->failure_stage = "atomic-disable";
        ret = drmModeAtomicCommit(kms->fd, req, 0, NULL);
    }
    if (!ret) { kms->current_fb = 0; kms->failure_stage = NULL; }
    int error = errno;
    drmModeAtomicFree(req);
    errno = error;
    return ret;
}

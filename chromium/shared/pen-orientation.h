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
 * Platform orientation policy. Gravity thresholds follow Camera's
 * src/services/auto-orientation.js; no Camera runtime is required.
 */
#ifndef PEN_ORIENTATION_H
#define PEN_ORIENTATION_H
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#if defined(__cplusplus) && __cplusplus >= 202002L
#include <algorithm>
#include <span>
#include <string_view>
#define PEN_ORIENT_ARRAY(a) std::span(a)
#define PEN_ORIENT_CLEAR(p) (*(p)={})
#define PEN_ORIENT_SESSION(a,b) std::ranges::equal(std::span(a),std::string_view(b))
#define PEN_ORIENT_EQUAL(a,b) std::ranges::equal(std::span(a),std::span(b))
#else
#define PEN_ORIENT_ARRAY(a) (a)
#define PEN_ORIENT_CLEAR(p) memset((p),0,sizeof(*(p)))
#define PEN_ORIENT_SESSION(a,b) (!memcmp((a),(b),32))
#define PEN_ORIENT_EQUAL(a,b) (!memcmp((a),(b),32))
#endif

#define PEN_ORIENTATION_MAGIC 0x504f5231u
#define PEN_ORIENTATION_VERSION 1u
#define PEN_ORIENTATION_DEADLINE_NS UINT64_C(2000000000)
#define PEN_ORIENTATION_ACK_VERSION 2u
#define PEN_ORIENTATION_ANIMATION_MS 240u
#define PEN_ORIENTATION_KEYBOARD_FILE "orientation-keyboard.v1"
#define PEN_ORIENTATION_KEYBOARD_LEASE_NS UINT64_C(400000000)
struct pen_orientation_keyboard {
    uint32_t magic,version,generation,open;
    uint64_t observed_ns;
    char session[32];
};
#if defined(__cplusplus) && __cplusplus >= 202002L
using pen_orientation_session = std::span<const char,32>;
#else
typedef const char *pen_orientation_session;
#endif
static inline bool pen_orientation_keyboard_valid(const struct pen_orientation_keyboard *k,
    pen_orientation_session session,uint32_t generation,uint64_t now)
{
#if !defined(__cplusplus) || __cplusplus < 202002L
    if(!session)return false;
#endif
    return k && generation && now &&
        k->magic==PEN_ORIENTATION_MAGIC && k->version==1 && k->generation==generation &&
        k->open<=1 && k->observed_ns && now>=k->observed_ns &&
        now-k->observed_ns<PEN_ORIENTATION_KEYBOARD_LEASE_NS &&
        PEN_ORIENT_EQUAL(k->session,session);
}
enum pen_orientation_action { PEN_ORIENT_MANUAL=1, PEN_ORIENT_AUTO, PEN_ORIENT_LOCK,
    PEN_ORIENT_CALIBRATE, PEN_ORIENT_CALIBRATE_NEXT, PEN_ORIENT_CALIBRATE_CANCEL };
enum pen_orientation_phase { PEN_ORIENT_IDLE, PEN_ORIENT_PREPARING, PEN_ORIENT_ROLLBACK };
enum pen_orientation_reason { PEN_ORIENT_OK, PEN_ORIENT_UNAVAILABLE, PEN_ORIENT_BUSY,
    PEN_ORIENT_CALIBRATION_REQUIRED, PEN_ORIENT_INVALID_SAMPLE, PEN_ORIENT_TIMEOUT,
    PEN_ORIENT_INVALID_GEOMETRY, PEN_ORIENT_STORAGE, PEN_ORIENT_INTERRUPTED };
enum pen_orientation_sensor { PEN_SENSOR_OK, PEN_SENSOR_UNAVAILABLE, PEN_SENSOR_BUSY,
    PEN_SENSOR_CONTROL_FAILED, PEN_SENSOR_READ_FAILED, PEN_SENSOR_RESTORE_FAILED, PEN_SENSOR_HELPER_FAILED,
    PEN_SENSOR_CHECKING };
enum pen_orientation_calibration { PEN_CALIBRATION_NONE, PEN_CALIBRATION_UPRIGHT,
    PEN_CALIBRATION_TURN, PEN_CALIBRATION_DONE, PEN_CALIBRATION_CAPTURE_FIRST, PEN_CALIBRATION_CAPTURE_SECOND };
static inline bool pen_orientation_calibrating(unsigned step)
{ return step==PEN_CALIBRATION_UPRIGHT || step==PEN_CALIBRATION_TURN ||
         step==PEN_CALIBRATION_CAPTURE_FIRST || step==PEN_CALIBRATION_CAPTURE_SECOND; }
struct pen_orientation_geometry {
    int32_t width,height,rotation,touch_rotation,right_inset;
#if defined(__cplusplus) && __cplusplus >= 202002L
    bool operator==(const pen_orientation_geometry&) const = default;
#endif
};
struct pen_orientation_table {
    uint32_t magic,version,initial,reserved;
    char session[32];
    struct pen_orientation_geometry modes[4];
};
struct pen_orientation_request {
    uint32_t magic,version,generation,sequence,action,mode;
    char session[32];
};
struct pen_orientation_ack {
    uint32_t magic,version,generation,epoch;
    char session[32];
    uint32_t animation_ms;
};
struct pen_orientation_preferences {
    uint32_t magic,version,automatic,locked_mode,calibrated;
    int32_t mapping[4];
};
struct pen_orientation_state {
    uint32_t magic,version,generation,epoch,sequence,phase,mode,target,automatic,reason;
    uint32_t sensor,calibration_step;
    char session[32];
    struct pen_orientation_geometry geometry;
#if defined(__cplusplus) && __cplusplus >= 202002L
    bool operator==(const pen_orientation_state& other) const {
        return magic==other.magic && version==other.version && generation==other.generation &&
            epoch==other.epoch && sequence==other.sequence && phase==other.phase && mode==other.mode &&
            target==other.target && automatic==other.automatic && reason==other.reason &&
            sensor==other.sensor && calibration_step==other.calibration_step && geometry==other.geometry &&
            std::ranges::equal(std::span(session),std::span(other.session));
    }
#endif
};
struct pen_orientation_sample { int32_t x,y,z; uint32_t valid; uint64_t observed_ns; };
static inline bool pen_orientation_sensor_available(const struct pen_orientation_state *s)
{ return s && s->sensor==PEN_SENSOR_OK; }
struct pen_orientation_filter {
    double x,y,z;
    uint64_t last_ns,since_ns;
    int candidate;
    bool initialized;
};
static inline bool pen_orientation_angle(int angle)
{ return angle>=0 && angle<=270 && angle%90==0; }
static inline bool pen_orientation_geometry_valid(const struct pen_orientation_geometry *g)
{
    return g && g->width>=64 && g->height>=64 && g->width<=4096 && g->height<=4096 &&
        pen_orientation_angle(g->rotation) && pen_orientation_angle(g->touch_rotation) &&
        g->right_inset>=0 && g->right_inset<=65;
}
static inline bool pen_orientation_native_landscape(const struct pen_orientation_state *s)
{
    if(!s || s->mode>3 || !pen_orientation_geometry_valid(&s->geometry))return false;
    return s->mode%2?s->geometry.height>s->geometry.width:s->geometry.width>s->geometry.height;
}
static inline bool pen_orientation_table_valid(const struct pen_orientation_table *t,const char *session)
{
    if(!t || !session || strlen(session)!=32 || t->magic!=PEN_ORIENTATION_MAGIC ||
       t->version!=1 || t->reserved || t->initial>3 || !PEN_ORIENT_SESSION(t->session,session))return false;
    int width=0,height=0;
    for(unsigned i=0;i<4;++i) {
        const struct pen_orientation_geometry *g=&PEN_ORIENT_ARRAY(t->modes)[i];
        if(!pen_orientation_geometry_valid(g))return false;
        int w=g->rotation%180?g->height:g->width;
        int h=g->rotation%180?g->width:g->height;
        if(i && (w!=width || h!=height))return false;
        width=w;height=h;
    }
    return true;
}
static inline bool pen_orientation_preferences_valid(const struct pen_orientation_preferences *p)
{
    if(!p || p->magic!=PEN_ORIENTATION_MAGIC || p->version!=1 || p->automatic>1 ||
       p->locked_mode>3 || p->calibrated>1)return false;
    unsigned used=0;
    for(unsigned i=0;i<4;++i) {
        if(PEN_ORIENT_ARRAY(p->mapping)[i]<0 || PEN_ORIENT_ARRAY(p->mapping)[i]>3)return false;
        used|=1u<<PEN_ORIENT_ARRAY(p->mapping)[i];
    }
    return used==15;
}
static inline void pen_orientation_preferences_init(struct pen_orientation_preferences *p,unsigned mode)
{
    PEN_ORIENT_CLEAR(p);p->magic=PEN_ORIENTATION_MAGIC;p->version=1;
    p->automatic=1;p->locked_mode=mode;
    for(unsigned i=0;i<4;++i)PEN_ORIENT_ARRAY(p->mapping)[i]=(int)i;
}
static inline int pen_orientation_quadrant(double x,double y,double z)
{
    x/=1024.;y/=1024.;z/=1024.;
    if(!isfinite(x) || !isfinite(y) || !isfinite(z) || fabs(z)>4)return -1;
    double ax=fabs(x),ay=fabs(y),projection=hypot(x,y);
    if(projection<.45 || projection>1.4)return -1;
    if(ax>ay*1.5 && ax-ay>.2)return x>0?1:3;
    if(ay>ax*1.5 && ay-ax>.2)return y>0?0:2;
    return -1;
}
static inline void pen_orientation_filter_reset(struct pen_orientation_filter *f)
{ PEN_ORIENT_CLEAR(f);f->candidate=-1; }
static inline int pen_orientation_filter_stable(const struct pen_orientation_filter *f,
    const struct pen_orientation_sample *s,uint64_t now)
{
    if(!f || !s || !s->valid || !f->initialized || f->candidate<0 || f->candidate>3 ||
       !now || s->observed_ns>now || now-s->observed_ns>UINT64_C(400000000) ||
       f->last_ns!=s->observed_ns || f->since_ns>f->last_ns ||
       f->last_ns-f->since_ns<UINT64_C(600000000) ||
       pen_orientation_quadrant(s->x,s->y,s->z)!=f->candidate)return -1;
    return f->candidate;
}
static inline int pen_orientation_filter_update(struct pen_orientation_filter *f,
    const struct pen_orientation_sample *s,uint64_t now)
{
    if(!s || !s->valid || !now || s->observed_ns>now || now-s->observed_ns>UINT64_C(1000000000) ||
       (f->last_ns && (s->observed_ns<=f->last_ns || s->observed_ns-f->last_ns>UINT64_C(1000000000)))) {
        pen_orientation_filter_reset(f);return -1;
    }
    f->last_ns=s->observed_ns;
    if(pen_orientation_quadrant(s->x,s->y,s->z)<0) {
        f->candidate=-1;f->initialized=false;return -1;
    }
    if(!f->initialized) {f->x=s->x;f->y=s->y;f->z=s->z;f->initialized=true;}
    else {f->x+=(s->x-f->x)*.45;f->y+=(s->y-f->y)*.45;f->z+=(s->z-f->z)*.45;}
    int q=pen_orientation_quadrant(f->x,f->y,f->z);
    if(q<0){f->candidate=-1;return -1;}
    if(q!=f->candidate){f->candidate=q;f->since_ns=s->observed_ns;return -1;}
    return s->observed_ns-f->since_ns>=UINT64_C(600000000)?q:-1;
}
static inline bool pen_orientation_calibrate(struct pen_orientation_preferences *p,
    int first,int clockwise,unsigned mode)
{
    if(first<0 || first>3 || clockwise<0 || clockwise>3 || mode>3)return false;
    int step=(clockwise-first+4)%4;
    if(step!=1 && step!=3)return false;
    for(unsigned i=0;i<4;++i)PEN_ORIENT_ARRAY(p->mapping)[(first+(int)i*step)%4]=(int)((mode+i)%4);
    p->calibrated=1;return true;
}
static inline bool pen_orientation_request_valid(const struct pen_orientation_request *r,
    const struct pen_orientation_state *s)
{
    return r && r->magic==PEN_ORIENTATION_MAGIC && r->version==1 &&
        r->generation==s->generation && r->sequence>s->sequence && r->mode<=3 &&
        r->action>=PEN_ORIENT_MANUAL && r->action<=PEN_ORIENT_CALIBRATE_CANCEL &&
        PEN_ORIENT_EQUAL(r->session,s->session);
}
static inline bool pen_orientation_begin(struct pen_orientation_state *s,unsigned target,uint64_t now)
{
    if(target>3 || !now || s->phase!=PEN_ORIENT_IDLE || s->epoch==UINT32_MAX)return false;
    s->target=target;s->phase=PEN_ORIENT_PREPARING;++s->epoch;s->reason=PEN_ORIENT_OK;return true;
}
#undef PEN_ORIENT_ARRAY
#undef PEN_ORIENT_CLEAR
#undef PEN_ORIENT_SESSION
#undef PEN_ORIENT_EQUAL
#endif

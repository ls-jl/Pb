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
 * One platform sampler serves rotation and Chromium's native SensorProvider.
 */
#ifndef PEN_WEB_SENSOR_H
#define PEN_WEB_SENSOR_H
#include "pen-orientation.h"
#define PEN_WEB_SENSOR_MAGIC UINT32_C(0x50575331)
#define PEN_WEB_SENSOR_LEASE_NS UINT64_C(750000000)
enum pen_web_sensor_status { PEN_WEB_SENSOR_OK, PEN_WEB_SENSOR_WAITING,
    PEN_WEB_SENSOR_UNAVAILABLE, PEN_WEB_SENSOR_BLOCKED, PEN_WEB_SENSOR_UNCALIBRATED };
struct pen_web_sensor_request {
    uint32_t magic,version,generation,reserved;
    char session[32];
    uint64_t observed_ns;
};
struct pen_web_sensor_snapshot {
    uint32_t magic,version,generation,status;
    char session[32];
    struct pen_orientation_sample sample;
    int32_t mapping[4]; /* Raw quadrant -> ScreenOrientation angle / 90. */
};
#if defined(__cplusplus) && __cplusplus >= 202002L
#define PEN_WEB_VIEW(a) std::span(a)
#define PEN_WEB_VALUES std::span<double,3> values
#define PEN_WEB_MAPPING std::span<int32_t,4> mapping
#define PEN_WEB_EQUAL(a,b) std::ranges::equal(std::span(a),std::span(b))
#define PEN_WEB_SESSION(a,b) std::ranges::equal(std::span(a),std::string_view(b))
#else
#define PEN_WEB_VIEW(a) (a)
#define PEN_WEB_VALUES double values[3]
#define PEN_WEB_MAPPING int32_t mapping[4]
#define PEN_WEB_EQUAL(a,b) (!memcmp((a),(b),32))
#define PEN_WEB_SESSION(a,b) (!memcmp((a),(b),32))
#endif
static inline bool pen_web_sensor_screen_mapping(const struct pen_orientation_preferences *prefs,
    const struct pen_orientation_table *table,PEN_WEB_MAPPING)
{
    if(!prefs || !table || !prefs->calibrated || !pen_orientation_preferences_valid(prefs))return false;
    unsigned used=0;
    for(unsigned i=0;i<4;++i) {
        int mode=PEN_WEB_VIEW(prefs->mapping)[i];
        int angle=PEN_WEB_VIEW(table->modes)[mode].rotation;
        if(!pen_orientation_angle(angle))return false;
        /* Weston publishes the inverse output transform. WaylandScreen's
         * angle is (360 - panel rotation) % 360, not browser-mode * 90. */
        mapping[i]=(360-angle)%360/90;used|=1u<<mapping[i];
    }
    return used==15;
}
static inline bool pen_web_sensor_request_valid(const struct pen_web_sensor_request *r,
    const struct pen_orientation_state *state,uint64_t now)
{
    return r && state && state->generation && r->magic==PEN_WEB_SENSOR_MAGIC && r->version==1 && !r->reserved &&
        r->generation==state->generation && PEN_WEB_EQUAL(r->session,state->session) && r->observed_ns &&
        r->observed_ns<=now && now-r->observed_ns<=PEN_WEB_SENSOR_LEASE_NS;
}
static inline bool pen_web_sensor_acceleration(const struct pen_web_sensor_snapshot *s,
    const char *session,uint32_t generation,uint64_t now,PEN_WEB_VALUES)
{
    if(!s || !session || !generation || strlen(session)!=32 || s->magic!=PEN_WEB_SENSOR_MAGIC || s->version!=1 ||
       s->generation!=generation || !PEN_WEB_SESSION(s->session,session) || s->status!=PEN_WEB_SENSOR_OK ||
       s->sample.valid!=1 || !s->sample.observed_ns || s->sample.observed_ns>now ||
       now-s->sample.observed_ns>UINT64_C(1000000000))return false;
    unsigned used=0;
    for(unsigned i=0;i<4;++i) {
        int mode=PEN_WEB_VIEW(s->mapping)[i];if(mode<0 || mode>3)return false;used|=1u<<mode;
    }
    if(used!=15 || (PEN_WEB_VIEW(s->mapping)[0]+2)%4!=PEN_WEB_VIEW(s->mapping)[2] ||
       (PEN_WEB_VIEW(s->mapping)[1]+2)%4!=PEN_WEB_VIEW(s->mapping)[3])return false;
    /* Fixed natural-display axes; Blink handles screen-frame remapping. The
     * two measured poses determine the in-plane basis and its handedness. */
    static const int x[]={0,-1,0,1},y[]={1,0,-1,0};
    int a=PEN_WEB_VIEW(x)[PEN_WEB_VIEW(s->mapping)[1]],b=PEN_WEB_VIEW(x)[PEN_WEB_VIEW(s->mapping)[0]];
    int c=PEN_WEB_VIEW(y)[PEN_WEB_VIEW(s->mapping)[1]],d=PEN_WEB_VIEW(y)[PEN_WEB_VIEW(s->mapping)[0]];
    int determinant=a*d-b*c;if(determinant!=1 && determinant!=-1)return false;
    const double scale=9.80665/1024.;
    values[0]=(a*(double)s->sample.x+b*(double)s->sample.y)*scale;
    values[1]=(c*(double)s->sample.x+d*(double)s->sample.y)*scale;
    values[2]=determinant*(double)s->sample.z*scale;
    return true;
}
#undef PEN_WEB_VIEW
#undef PEN_WEB_VALUES
#undef PEN_WEB_MAPPING
#undef PEN_WEB_EQUAL
#undef PEN_WEB_SESSION
#endif

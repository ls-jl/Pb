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
#include "../shared/pen-web-sensor.h"
#include <assert.h>
#include <stdio.h>
int main(void)
{
    const char *session="0123456789abcdef0123456789abcdef";
    struct pen_orientation_state state={0};state.generation=7;memcpy(state.session,session,32);
    struct pen_web_sensor_request request={0};request.magic=PEN_WEB_SENSOR_MAGIC;request.version=1;
    request.generation=7;request.observed_ns=1000000000;memcpy(request.session,session,32);
    assert(pen_web_sensor_request_valid(&request,&state,1000000000));
    assert(!pen_web_sensor_request_valid(&request,&state,1000000000+PEN_WEB_SENSOR_LEASE_NS+1));
    assert(!pen_web_sensor_request_valid(&request,&state,999999999));
    request.generation=6;assert(!pen_web_sensor_request_valid(&request,&state,1000000000));
    request.generation=7;request.session[0]='x';assert(!pen_web_sensor_request_valid(&request,&state,1000000000));
    struct pen_web_sensor_snapshot value={0};value.magic=PEN_WEB_SENSOR_MAGIC;value.version=1;value.generation=7;
    memcpy(value.session,session,32);value.sample=(struct pen_orientation_sample){0,1024,0,1,1000000000};
    double xyz[3];unsigned cases=0;
    for(int first=0;first<4;++first)for(int step=1;step<=3;step+=2)for(unsigned mode=0;mode<4;++mode) {
        struct pen_orientation_preferences prefs;pen_orientation_preferences_init(&prefs,mode);
        assert(pen_orientation_calibrate(&prefs,first,(first+step)%4,mode));
        memcpy(value.mapping,prefs.mapping,sizeof(value.mapping));
        const int raw_x[]={0,1024,0,-1024},raw_y[]={1024,0,-1024,0};
        const double expected_x[]={0,-9.80665,0,9.80665},expected_y[]={9.80665,0,-9.80665,0};
        value.sample.x=raw_x[first];value.sample.y=raw_y[first];
        assert(pen_web_sensor_acceleration(&value,session,7,1000000000,xyz));
        assert(fabs(xyz[0]-expected_x[mode])<.000001 && fabs(xyz[1]-expected_y[mode])<.000001);
        assert(fabs(hypot(xyz[0],xyz[1])-9.80665)<.000001 && xyz[2]==0);
        value.status=PEN_WEB_SENSOR_BLOCKED;assert(!pen_web_sensor_acceleration(&value,session,7,1000000000,xyz));
        value.status=PEN_WEB_SENSOR_OK;
        assert(!pen_web_sensor_acceleration(&value,session,7,2000000001,xyz));
        assert(!pen_web_sensor_acceleration(&value,session,8,1000000000,xyz));
        ++cases;
    }
    value.sample.x=0;value.sample.y=1024;
    int mapping[]={0,3,2,1};memcpy(value.mapping,mapping,sizeof(mapping));
    assert(pen_web_sensor_acceleration(&value,session,7,1000000000,xyz));
    assert(xyz[0]==0 && xyz[1]==9.80665);
    value.sample.x=1024;value.sample.y=0;value.sample.z=1024;
    assert(pen_web_sensor_acceleration(&value,session,7,1000000000,xyz));
    assert(xyz[0]==9.80665 && xyz[1]==0 && xyz[2]==9.80665);
    value.mapping[3]=0;assert(!pen_web_sensor_acceleration(&value,session,7,1000000000,xyz));
    /* Browser "native" need not be the physical natural-display frame.
     * Match Blink's actual screen remapper for all four native rotations. */
    for(unsigned native=0;native<4;++native)for(unsigned mode=0;mode<4;++mode) {
        struct pen_orientation_table table={0};
        for(unsigned i=0;i<4;++i)table.modes[i].rotation=(int)((native+i)%4)*90;
        struct pen_orientation_preferences prefs;pen_orientation_preferences_init(&prefs,mode);
        assert(pen_orientation_calibrate(&prefs,0,3,mode));
        assert(pen_web_sensor_screen_mapping(&prefs,&table,value.mapping));
        value.sample.x=0;value.sample.y=1024;value.sample.z=0;
        assert(pen_web_sensor_acceleration(&value,session,7,1000000000,xyz));
        const double cosine[]={1,0,-1,0},sine[]={0,1,0,-1};
        unsigned angle=(360-table.modes[mode].rotation)%360/90;
        double screen_x=xyz[0]*cosine[angle]+xyz[1]*sine[angle];
        double screen_y=xyz[1]*cosine[angle]-xyz[0]*sine[angle];
        assert(fabs(screen_x)<.000001 && fabs(screen_y-9.80665)<.000001);
    }
    printf("Web sensor: %u calibrated bases, SI units, expiry, generations and blocked state passed\n",cases);
    return 0;
}

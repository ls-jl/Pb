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
#include "../shared/pen-orientation.h"
#include "../shared/pen-orientation-io.h"
#include <assert.h>
#include <stdlib.h>

int main(void)
{
    struct pen_orientation_preferences prefs;
    pen_orientation_preferences_init(&prefs,0);
    assert(prefs.automatic && !prefs.calibrated && pen_orientation_preferences_valid(&prefs));
    assert(!pen_orientation_calibrate(&prefs,0,2,0));
    assert(pen_orientation_calibrate(&prefs,2,1,0));
    assert(prefs.mapping[2]==0 && prefs.mapping[1]==1 && prefs.mapping[0]==2 && prefs.mapping[3]==3);
    assert(pen_orientation_calibrate(&prefs,0,1,3) && prefs.mapping[1]==0);
    assert(pen_orientation_quadrant(0,0,1024)==-1);
    assert(pen_orientation_quadrant(950,950,0)==-1);
    assert(pen_orientation_quadrant(3000,0,0)==-1);
    struct pen_orientation_filter filter;
    pen_orientation_filter_reset(&filter);
    struct pen_orientation_sample sample={0,-1024,0,1,1000000000};
    for(unsigned i=0;i<4;++i) {
        int q=pen_orientation_filter_update(&filter,&sample,sample.observed_ns);
        assert(q==(i==3?2:-1));sample.observed_ns+=200000000;
    }
    sample.observed_ns-=200000000;
    assert(pen_orientation_filter_stable(&filter,&sample,sample.observed_ns+400000000)==2);
    assert(pen_orientation_filter_stable(&filter,&sample,sample.observed_ns+400000001)==-1);
    sample.y=1024;assert(pen_orientation_filter_stable(&filter,&sample,sample.observed_ns)==-1);
    sample.y=-1024;sample.observed_ns+=200000000;
    sample.observed_ns-=200000000;
    assert(pen_orientation_filter_update(&filter,&sample,sample.observed_ns)==-1);
    assert(!filter.initialized);
    sample.x=0;sample.y=0;sample.z=1024;sample.observed_ns+=200000000;
    assert(pen_orientation_filter_update(&filter,&sample,sample.observed_ns)==-1);
    struct pen_orientation_table table={0};
    const char *session="0123456789abcdef0123456789abcdef";
    table.magic=PEN_ORIENTATION_MAGIC;table.version=1;memcpy(table.session,session,32);
    for(unsigned i=0;i<4;++i) {
        table.modes[i]=(struct pen_orientation_geometry){i%2?280:936,i%2?936:280,
            (270+(int)i*90)%360,(270+(int)i*90)%360,0};
    }
    assert(pen_orientation_table_valid(&table,session));
    ++table.modes[2].width;assert(!pen_orientation_table_valid(&table,session));
    --table.modes[2].width;table.reserved=1;assert(!pen_orientation_table_valid(&table,session));
    struct pen_orientation_state state={0};state.generation=3;memcpy(state.session,session,32);
    assert(!pen_orientation_sensor_available(NULL));
    for(unsigned sensor=PEN_SENSOR_OK;sensor<=PEN_SENSOR_CHECKING;++sensor) {
        state.sensor=sensor;
        assert(pen_orientation_sensor_available(&state)==(sensor==PEN_SENSOR_OK));
    }
    for(unsigned i=0;i<4;++i) {
        state.mode=i;state.geometry=table.modes[i];
        assert(pen_orientation_native_landscape(&state));
        int width=state.geometry.width;state.geometry.width=state.geometry.height;state.geometry.height=width;
        assert(!pen_orientation_native_landscape(&state));
    }
    state.mode=4;assert(!pen_orientation_native_landscape(&state));state.mode=0;
    struct pen_orientation_request request={PEN_ORIENTATION_MAGIC,1,3,1,PEN_ORIENT_MANUAL,2,{0}};
    memcpy(request.session,session,32);
    assert(pen_orientation_request_valid(&request,&state));
    state.sequence=1;assert(!pen_orientation_request_valid(&request,&state));
    request.sequence=2;request.generation=2;assert(!pen_orientation_request_valid(&request,&state));
    assert(pen_orientation_begin(&state,2,1) && state.epoch==1);
    assert(!pen_orientation_begin(&state,3,2));
    char path[]="/tmp/pen-orientation-test-XXXXXX";
    assert(mkdtemp(path));int directory=pen_orientation_directory(path);assert(directory>=0);
    assert(pen_orientation_write(directory,"preferences",&prefs,sizeof(prefs),true));
    struct pen_orientation_preferences loaded;
    assert(pen_orientation_read(directory,"preferences",&loaded,sizeof(loaded)));
    assert(!memcmp(&prefs,&loaded,sizeof(prefs)));
    assert(!symlinkat("/etc/passwd",directory,"link"));
    assert(!pen_orientation_read(directory,"link",&loaded,sizeof(loaded)));
    assert(!unlinkat(directory,"preferences",0) && !unlinkat(directory,"link",0));close(directory);assert(!rmdir(path));
    return 0;
}

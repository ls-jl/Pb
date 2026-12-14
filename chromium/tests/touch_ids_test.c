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
#include "../platform/pen-touch-ids.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>
int main(void) {
    struct pen_touch_ids ids={0};
    for(int generation=1;generation<=100000;++generation) {
        const int wire=pen_touch_ids_down(&ids,generation);
        assert(wire>0 && wire<=31);
        assert(pen_touch_ids_point(&ids,generation,false)==wire);
        assert(pen_touch_ids_point(&ids,generation,true)==wire);
        assert(ids.retired);pen_touch_ids_frame(&ids);
    }
    int first[10],second[10];
    for(int i=0;i<10;++i)first[i]=pen_touch_ids_down(&ids,INT_MAX-i);
    for(int i=0;i<10;++i) {
        assert(first[i]>0 && pen_touch_ids_point(&ids,INT_MAX-i,true)==first[i]);
        second[i]=pen_touch_ids_down(&ids,200+i);
        for(int j=0;j<=i;++j)assert(first[j]!=second[i]);
    }
    pen_touch_ids_frame(&ids);
    for(int i=9;i>=0;--i) {
        assert(pen_touch_ids_point(&ids,200+i,false)==second[i]);
        assert(pen_touch_ids_point(&ids,200+i,true)==second[i]);
    }
    pen_touch_ids_cancel(&ids);
    for(int i=1;i<=31;++i)assert(pen_touch_ids_down(&ids,i)==i);
    assert(pen_touch_ids_down(&ids,32)==-1 && ids.failed);
    assert(pen_touch_ids_point(&ids,1,true)==0);
    pen_touch_ids_frame(&ids);assert(pen_touch_ids_down(&ids,100)==0);
    pen_touch_ids_cancel(&ids);
    assert(pen_touch_ids_down(&ids,42)==1);
    assert(pen_touch_ids_down(&ids,42)==-1); // Duplicate cannot overwrite an active owner.
    pen_touch_ids_cancel(&ids);assert(pen_touch_ids_point(&ids,42,true)==-1);
    pen_touch_ids_cancel(&ids);assert(pen_touch_ids_down(&ids,0)==-1);
    puts("Actual wire IDs: 100000 contacts, 10-point turnover, frame quarantine, cancellation and fail-closed exhaustion passed");
}

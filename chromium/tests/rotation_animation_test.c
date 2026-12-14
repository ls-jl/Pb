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
#include "../platform/pen-rotation-animation.h"
#include <assert.h>
#include <stdio.h>
int main(void)
{
    const int sizes[][2]={{936,280},{280,936},{960,266},{266,960},{568,1210},{1210,568},{640,640},{64,4096},{4096,64}};
    assert(pen_rotation_delta(270,0)==-90 && pen_rotation_delta(0,270)==90);
    assert(pen_rotation_delta(0,180)==-180 && pen_rotation_delta(180,0)==-180);
    unsigned poses=0;
    for(unsigned k=0;k<sizeof(sizes)/sizeof(sizes[0]);++k)
        for(int delta=-180;delta<=90;delta+=90)
            for(unsigned frame=0;frame<=120;++frame){
                int w=sizes[k][0],h=sizes[k][1];struct pen_rotation_pose pose;
                assert(pen_rotation_pose(w,h,delta,frame/120.,&pose));
                assert(isfinite(pose.scale) && pose.scale>=1-1e-12);
                double c=cos(pose.radians),s=sin(pose.radians);
                for(int x=-1;x<=1;x+=2)for(int y=-1;y<=1;y+=2){
                    double sx=(c*x*w/2.+s*y*h/2.)/pose.scale;
                    double sy=(-s*x*w/2.+c*y*h/2.)/pose.scale;
                    assert(fabs(sx)<=w/2.+1e-8 && fabs(sy)<=h/2.+1e-8);
                }
                if(frame==120)assert(pose.scale==1 && pose.radians==0);
                ++poses;
            }
    struct pen_rotation_pose pose;
    assert(!pen_rotation_pose(0,936,90,0,&pose));
    assert(!pen_rotation_pose(280,936,45,0,&pose));
    assert(!pen_rotation_pose(280,936,90,NAN,&pose));
    assert(!pen_rotation_pose(280,936,90,-.1,&pose));
    assert(!pen_rotation_pose(280,936,90,1.1,&pose));
    printf("Rotation animation: %u covered poses, final identity and invalid inputs passed\n",poses);
}

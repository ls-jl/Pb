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
#ifndef PEN_ROTATION_ANIMATION_H
#define PEN_ROTATION_ANIMATION_H
#include <math.h>
#include <stdbool.h>
struct pen_rotation_pose { double radians,scale; };
static inline int pen_rotation_delta(int from,int to)
{ return (from-to+540)%360-180; }
static inline bool pen_rotation_pose(int width,int height,int degrees,double progress,
    struct pen_rotation_pose *pose)
{
    if(!pose || width<64 || height<64 || width>4096 || height>4096 ||
       !isfinite(progress) || progress<0 || progress>1 || degrees < -180 || degrees>180 || degrees%90)
        return false;
    double eased=progress*progress*(3-2*progress);
    double angle=degrees*(1-eased)*(3.14159265358979323846/180.0);
    double c=fabs(cos(angle)),s=fabs(sin(angle));
    /* Uniform cover, not viewport stretching: avoid exposed corners while
     * rotating. A subpixel guard prevents filtered seams at intermediate poses. */
    double scale=fmax(c+s*(double)height/width,c+s*(double)width/height);
    if(degrees && progress<1)scale*=1+2.0/fmin(width,height);
    *pose=(struct pen_rotation_pose){angle,progress==1?1:scale};return true;
}
#endif

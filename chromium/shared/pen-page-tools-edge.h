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
#ifndef PEN_PAGE_TOOLS_EDGE_H
#define PEN_PAGE_TOOLS_EDGE_H
#include <stdlib.h>
#define PEN_TOOLS_RIGHT_INSET_ENV "CHROMIUM_TOOLS_RIGHT_INSET"
#define PEN_TOOLS_MAX_RIGHT_INSET 65

static inline int pen_tools_host_right_inset(int native_rotation,int touch_rotation,
                                             int native_height,int bottom_threshold)
{
    if(native_rotation<0 || native_rotation>270 || native_rotation%90 ||
       touch_rotation<0 || touch_rotation>270 || touch_rotation%90 ||
       native_height<64 || native_height>4096)return -1;
    const int delta=(touch_rotation-native_rotation+360)%360;
    // Falcon's native top and bottom swipe bands, including the inclusive
    // coordinate boundary. Quarter turns put one of them on our right edge.
    int band=(native_height+99)/100;
    if(band<20)band=20;
    if(delta==270)return band+1;
    if(delta==90){
        if(bottom_threshold<1 || bottom_threshold>64)return PEN_TOOLS_MAX_RIGHT_INSET;
        if(band<bottom_threshold)band=bottom_threshold;
        return band+1;
    }
    return 0;
}
#ifndef __cplusplus
static inline int pen_tools_parse_right_inset(const char *s)
{
    if(!s || *s<'0' || *s>'9')return -1;
    char *end;
    const long n=strtol(s,&end,10);
    return *end || n>PEN_TOOLS_MAX_RIGHT_INSET ? -1 : (int)n;
}
#endif
static inline int pen_tools_edge_strip(int short_side)
{
    const int size=short_side/18;
    return size<12?12:size>24?24:size;
}
static inline int pen_tools_edge_width(int width,int height,int right_inset)
{
    return right_inset>0?32:pen_tools_edge_strip(width<height?width:height);
}
static inline int pen_tools_edge_lane(int width,int height,int right_inset)
{
    return (right_inset>0?right_inset:0)+pen_tools_edge_width(width,height,right_inset);
}
static inline int pen_tools_edge_marker(int width,int height,int right_inset)
{
    if(right_inset<0)return -1;
    if (height>width) return width-right_inset-5;
    return right_inset?width-right_inset-pen_tools_edge_width(width,height,right_inset)/2-1:width-5;
}
static inline int pen_tools_system_owns_right(int width,int right_inset,double x)
{
    return right_inset>0 && x>=width-right_inset;
}
static inline int pen_tools_edge_height(int width,int height)
{
    int size=(width<height?width:height)/4;
    return size<44?44:size>88?88:size;
}
static inline int pen_tools_edge_top(int width,int height)
{
    int y=height*3/10-pen_tools_edge_height(width,height)/2;
    return y<0?0:y;
}
static inline int pen_tools_edge_contains(int width,int height,int right_inset,double x,double y)
{
    if(right_inset<0 || pen_tools_edge_lane(width,height,right_inset)>=width)return 0;
    const int top=pen_tools_edge_top(width,height);
    return x>=width-pen_tools_edge_lane(width,height,right_inset) && x<width-right_inset &&
        y>=top && y<top+pen_tools_edge_height(width,height);
}
#endif

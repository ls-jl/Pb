/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_PAGE_TOOLS_EDGE_H
#define PEN_PAGE_TOOLS_EDGE_H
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
#endif

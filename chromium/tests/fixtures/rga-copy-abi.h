/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
 * Opaque host-test boundary only; NOT a vendor ABI definition or device SDK.
 * Pixel/sync tests never call RGA. The ARM64 probe requires pinned official
 * headers and validates real copied pixels on hardware separately.
 */
#ifndef PEN_TEST_RGA_ABI_H
#define PEN_TEST_RGA_ABI_H
#include <stdint.h>
typedef uint32_t rga_buffer_handle_t;
typedef struct {uint64_t opaque[12];} rga_buffer_t;
typedef struct {uint32_t width,height,format;} im_handle_param_t;
typedef int IM_STATUS;
#define RK_FORMAT_BGRA_8888 0x300
#define IM_STATUS_SUCCESS 1
rga_buffer_handle_t importbuffer_fd(int,im_handle_param_t *);
rga_buffer_t wrapbuffer_handle_t(rga_buffer_handle_t,int,int,int,int,int);
int releasebuffer_handle(rga_buffer_handle_t);
IM_STATUS imcopy_t(rga_buffer_t,rga_buffer_t,int);
#endif

/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include "../platform/pen-gpu-reader.h"
#include <stdlib.h>
#ifndef PEN_GPU_FIXTURE_ABI
#define PEN_GPU_FIXTURE_ABI PEN_GPU_READER_ABI
#endif
static void *create(void){return malloc(1);}
static bool prepare(void *p){return p!=NULL;}
static int begin(void *p,int fd,const struct pen_alpha_request *r){(void)p;(void)fd;(void)r;return PEN_GPU_READ_ERROR;}
static int complete(void *p,uint64_t seq,bool *covered){(void)p;(void)seq;*covered=false;return PEN_GPU_READ_ERROR;}
static int fd(const void *p){(void)p;return -1;}
static bool destroy(void *p){free(p);return true;}
const struct pen_gpu_reader_api pen_gpu_reader_v1={PEN_GPU_FIXTURE_ABI,sizeof(struct pen_gpu_reader_api),create,prepare,begin,complete,fd,destroy};

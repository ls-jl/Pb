/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#define _GNU_SOURCE
#include "../platform/pen-gpu-loader.h"
#include <assert.h>
#include <stdlib.h>
int main(int argc,char **argv)
{
    assert(argc==3);
    struct pen_gpu_module module={0};
    bool loaded=pen_gpu_module_open(&module,argv[1]);
    assert(loaded==(atoi(argv[2])!=0));
    if(loaded)assert(module.api && module.owner && module.library);
    else assert(!module.api && !module.owner && !module.library);
    assert(pen_gpu_module_close(&module));
    return 0;
}

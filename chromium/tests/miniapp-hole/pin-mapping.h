// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#pragma once
#include <dlfcn.h>

// Promote this mapping to NODELETE, then give the loader its reference back.
// The SDK can close its own handle without leaving a callback pointing at
// unmapped code, and need not run an endless check-unload polling loop.
static inline bool pin_mapping(void* symbol)
{
    Dl_info info = {};
    if (!symbol || !dladdr(symbol, &info) || !info.dli_fname) return false;
    void* handle = dlopen(info.dli_fname, RTLD_NOW | RTLD_NOLOAD | RTLD_NODELETE);
    if (!handle) return false;
    return dlclose(handle) == 0;
}

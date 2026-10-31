/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_VISIBILITY_SCAN_H
#define PEN_VISIBILITY_SCAN_H
#include <stdint.h>
/* Keep the diagnostic and production full-coverage row reduction identical. */
static inline uint32_t row_pixels(const uint32_t *row,int first,int end)
{
    uint32_t combined=0;
    for(int x=first;x<end;++x)combined|=row[x];
    return combined;
}
#endif

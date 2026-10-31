/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include "../platform/pen-frame-metrics.h"
#include <assert.h>
int main(void)
{
    struct pen_frame_metrics metrics = { 0 };
    for (uint64_t i=0;i<200;++i) pen_frame_record(&metrics,1000000000+i*30000000,1000001000+i*30000000);
    struct pen_frame_stats stats=pen_frame_snapshot(&metrics,8000000000);
    assert(stats.commits==200 && stats.interval_count==128 && stats.commit_total_ns==200000);
    assert(stats.commit_max_ns==1000 && !stats.clock_errors);
    for (unsigned i=0;i<stats.interval_count;++i) assert(stats.intervals_ns[i]==30000000);
    pen_frame_record(&metrics,0,0);
    stats=pen_frame_snapshot(&metrics,9000000000);
    assert(stats.commits==201 && stats.clock_errors==1 && stats.intervals_ns[127]==0);
    assert(stats.commit_total_ns==200000);
    return 0;
}

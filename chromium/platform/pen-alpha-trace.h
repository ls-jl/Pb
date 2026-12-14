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
/*
 * Bounded numeric diagnostics; never an input-authority cache.
 */
#ifndef PEN_ALPHA_TRACE_H
#define PEN_ALPHA_TRACE_H
#include "pen-alpha-wire.h"
#include <stdio.h>
#define PEN_ALPHA_TRACE_CAPACITY 512u
struct pen_alpha_trace {
    uint64_t started_ns,stopped_ns;
    unsigned count,dropped,invalid;
    struct pen_alpha_observation rows[PEN_ALPHA_TRACE_CAPACITY];
};
static inline void pen_alpha_trace_record(struct pen_alpha_trace *trace,const struct pen_alpha_observation *row)
{
    if(!trace || !trace->started_ns || trace->stopped_ns)return;
    uint64_t budget=row->sequence==1?200000000u:30000000u;
    const struct pen_alpha_observation *previous=trace->count?&trace->rows[trace->count-1]:NULL;
    if(!row->sequence || row->sent_ns>UINT64_MAX-budget || row->observed_ns<trace->started_ns ||
        !pen_alpha_timing_valid(&row->worker,row->worker.scanned_ns-row->worker.synced_ns,row->sent_ns,row->observed_ns) ||
        row->expired!=(row->observed_ns>=row->sent_ns+budget) ||
        (previous && (row->sequence<=previous->sequence || row->observed_ns<previous->observed_ns))){
        ++trace->invalid;return;
    }
    if(trace->count==PEN_ALPHA_TRACE_CAPACITY){++trace->dropped;return;}
    trace->rows[trace->count++]=*row;
}
static inline void pen_alpha_trace_dump(const struct pen_alpha_trace *trace,int (*output)(const char *,...))
{
    output("Pen alpha timing meta: {\"version\":2,\"trace_ns\":%llu,\"stopped_ns\":%llu,\"count\":%u,\"dropped\":%u,\"invalid\":%u}\n",
        (unsigned long long)trace->started_ns,(unsigned long long)trace->stopped_ns,trace->count,trace->dropped,trace->invalid);
    for(unsigned i=0;i<trace->count;++i){
        const struct pen_alpha_observation *r=&trace->rows[i];const struct pen_alpha_timing *w=&r->worker;
        char cpu[32]="null";
        if(w->cpu_ns!=PEN_ALPHA_CPU_UNKNOWN)snprintf(cpu,sizeof(cpu),"%llu",(unsigned long long)w->cpu_ns);
        output("Pen alpha timing row: {\"trace_ns\":%llu,\"index\":%u,\"sequence\":%llu,\"sent_ns\":%llu,\"observed_ns\":%llu,\"expired\":%u,\"received_ns\":%llu,\"mapped_ns\":%llu,\"synced_ns\":%llu,\"scanned_ns\":%llu,\"ended_ns\":%llu,\"completed_ns\":%llu,\"cpu_ns\":%s}\n",
            (unsigned long long)trace->started_ns,i,(unsigned long long)r->sequence,(unsigned long long)r->sent_ns,
            (unsigned long long)r->observed_ns,(unsigned)r->expired,(unsigned long long)w->received_ns,(unsigned long long)w->mapped_ns,
            (unsigned long long)w->synced_ns,(unsigned long long)w->scanned_ns,(unsigned long long)w->ended_ns,
            (unsigned long long)w->completed_ns,cpu);
    }
}
#endif

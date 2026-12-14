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
 * Read active-CRTC vblank timestamps. No master, plane or modeset operations.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>

static uint64_t now_ns(void)
{
    struct timespec value;
    if (clock_gettime(CLOCK_MONOTONIC,&value)) return 0;
    return (uint64_t)value.tv_sec*1000000000u+value.tv_nsec;
}
static int compare(const void *a,const void *b)
{
    const double left=*(const double *)a,right=*(const double *)b;
    return (left>right)-(left<right);
}
int main(int argc,char **argv)
{
    char *end=NULL;
    if (argc!=3 || strncmp(argv[1],"/dev/dri/card",13)) return 2;
    if(!argv[1][13] || strspn(argv[1]+13,"0123456789")!=strlen(argv[1]+13)) return 2;
    errno=0;
    long samples=strtol(argv[2],&end,10);
    if (errno || !*argv[2] || *end || samples<3 || samples>240) return 2;
    int fd=open(argv[1],O_RDWR|O_CLOEXEC|O_NOFOLLOW),result=1,active=0,pipe=-1;
    if(fd<0) return 1;
    drmModeRes *resources=drmModeGetResources(fd);
    uint32_t crtc_id=0;
    double nominal_hz=0;
    if (!resources || resources->count_crtcs>32) goto done;
    for (int i=0;i<resources->count_crtcs;++i) {
        drmModeCrtc *crtc=drmModeGetCrtc(fd,resources->crtcs[i]);
        if(!crtc) goto done;
        if(crtc->mode_valid) {
            ++active;pipe=i;crtc_id=crtc->crtc_id;
            if(crtc->mode.htotal && crtc->mode.vtotal)
                nominal_hz=(double)crtc->mode.clock*1000/crtc->mode.htotal/crtc->mode.vtotal;
        }
        drmModeFreeCrtc(crtc);
    }
    if(active!=1 || pipe<0) {errno=ENOTSUP;goto done;}
    uint64_t monotonic=0;
    if(drmGetCap(fd,DRM_CAP_TIMESTAMP_MONOTONIC,&monotonic)) goto done;
    uint64_t first=0,last=0,total_sequence=0,wait_total=0,previous_time=0;
    uint32_t previous_sequence=0;
    uint64_t query_total=0,query_max=0,query_age_max=0,query_previous=0,query_stamp=0;
    unsigned query_samples=0;
    int query_error=0;
    double intervals[239];unsigned intervals_count=0;
    alarm(10);
    for(long i=0;i<samples;++i) {
        drmVBlank event={0};
        event.request.type=DRM_VBLANK_RELATIVE|((pipe<<DRM_VBLANK_HIGH_CRTC_SHIFT)&DRM_VBLANK_HIGH_CRTC_MASK);
        event.request.sequence=1;
        uint64_t began=now_ns();
        if(!began || drmWaitVBlank(fd,&event)) goto done;
        uint64_t completed=now_ns();
        if(completed<began) {errno=EIO;goto done;}
        wait_total+=completed-began;
        uint64_t timestamp=(uint64_t)event.reply.tval_sec*1000000u+event.reply.tval_usec;
        if(!timestamp) {errno=EPROTO;goto done;}
        if(!query_error) {
            uint64_t sequence=0,stamp=0;
            uint64_t query_began=now_ns();
            int queried=drmCrtcGetSequence(fd,crtc_id,&sequence,&stamp);
            int saved_errno=errno;
            uint64_t query_completed=now_ns();
            if(!query_began || query_completed<query_began) {errno=EIO;goto done;}
            if(queried) {
                /* Unsupported is evidence, not permission to invent a timebase.
                 * A disappearing previously usable API invalidates this run. */
                if(query_samples || (saved_errno!=EOPNOTSUPP && saved_errno!=ENOTTY && saved_errno!=ENOSYS)) {
                    errno=saved_errno?saved_errno:EIO;goto done;
                }
                query_error=saved_errno?saved_errno:EIO;
            } else {
                uint32_t delta=(uint32_t)sequence-event.reply.sequence;
                if(!monotonic || !stamp || stamp>query_completed ||
                    query_completed-stamp>1000000000u || delta>1000 ||
                    (!delta && (stamp<timestamp*1000u || stamp-timestamp*1000u>=1000u)) ||
                    (delta && stamp<=timestamp*1000u) ||
                    (query_samples && (sequence<query_previous || stamp<query_stamp ||
                        (sequence==query_previous)!=(stamp==query_stamp)))) {
                    errno=EPROTO;goto done;
                }
                uint64_t elapsed=query_completed-query_began;
                query_total+=elapsed;
                if(elapsed>query_max) query_max=elapsed;
                if(query_completed-stamp>query_age_max) query_age_max=query_completed-stamp;
                query_previous=sequence;query_stamp=stamp;++query_samples;
            }
        }
        if(i) {
            uint32_t delta=event.reply.sequence-previous_sequence;
            if(!delta || delta>1000 || timestamp<=previous_time) {errno=EPROTO;goto done;}
            total_sequence+=delta;
            intervals[intervals_count++]=(double)(timestamp-previous_time)/delta/1000;
        } else first=timestamp;
        last=previous_time=timestamp;previous_sequence=event.reply.sequence;
    }
    alarm(0);
    qsort(intervals,intervals_count,sizeof(intervals[0]),compare);
    printf("{\"crtc\":%u,\"samples\":%ld,\"nominal_hz\":%.6f,\"driver_hz\":%.6f,"
        "\"interval_p50_ms\":%.6f,\"interval_p95_ms\":%.6f,\"wait_mean_ms\":%.6f,\"monotonic_timestamps\":%s,"
        "\"sequence_query\":{\"supported\":%s,\"errno\":%d,\"samples\":%u,"
        "\"mean_ms\":%.6f,\"max_ms\":%.6f,\"max_age_ms\":%.6f}}\n",
        crtc_id,samples,nominal_hz,(double)total_sequence*1000000/(last-first),
        intervals[intervals_count/2],intervals[(intervals_count*95)/100],
        (double)wait_total/samples/1000000,monotonic?"true":"false",
        query_samples?"true":"false",query_error,query_samples,
        query_samples?(double)query_total/query_samples/1000000:0,
        (double)query_max/1000000,(double)query_age_max/1000000);
    result=0;
done:
    if(resources) drmModeFreeResources(resources);
    close(fd);
    if(result) {if(!errno) errno=EPROTO;perror("Vblank observation failed");}
    return result;
}

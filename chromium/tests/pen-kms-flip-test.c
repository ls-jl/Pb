/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
 * Execute production KMS against the shared transport plus flip-event checks.
 */
#define main ordinary_kms_regressions
#include "pen-kms-test.c"
#undef main

int main(void)
{
    ordinary_kms_regressions();
    reset();flip_test=true;
    struct pen_kms kms;
    assert(!pen_kms_open(&kms,7,0,266,960,107,0));
    missing_out_fence=true;
    assert(pen_kms_enable_flip_events(&kms)<0&&errno==ENOTSUP&&!kms.flip_event_property);
    missing_out_fence=false;
    assert(!pen_kms_enable_flip_events(&kms)&&kms.flip_event_property==40);
    assert(pen_kms_present(&kms,200,8)==1&&kms.pending&&kms.current_fb==200);
    uintptr_t first=event_cookie;
    assert(pen_kms_present(&kms,201,8)<0&&errno==EBUSY&&kms.current_fb==200);
    flip_event=false;assert(!pen_kms_dispatch(&kms)&&kms.pending);
    flip_event=true;assert(pen_kms_dispatch(&kms)==1&&!kms.pending);
    assert(pen_kms_present(&kms,201,8)==1&&kms.pending&&kms.current_fb==201);
    uintptr_t second=event_cookie;assert(first!=second);
    event_cookie=first;assert(!pen_kms_dispatch(&kms)&&kms.pending);
    event_cookie=second;assert(pen_kms_dispatch(&kms)==1&&!kms.pending);
    commit_failure=true;
    assert(pen_kms_present(&kms,202,8)<0&&!kms.pending&&kms.current_fb==201);
    commit_failure=false;
    assert(pen_kms_present(&kms,202,8)==1&&kms.pending);
    poll_timeout=true;
    assert(pen_kms_disable(&kms)<0&&kms.pending&&kms.current_fb==202&&occupied_fb==202);
    poll_timeout=false;
    assert(!pen_kms_disable(&kms)&&!kms.pending&&!kms.current_fb&&!occupied_fb);
    puts("KMS flip events: no early replacement, wrong/stale event rejection, failed commit and bounded retirement passed");
}

/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include "pen-renderer-state.h"
#include <assert.h>
int main(void)
{
    struct pen_renderer_state state = {0}, decoded = {0};
    state.flags = PEN_RENDERER_DISABLED | PEN_RENDERER_REASON_UNAVAILABLE | PEN_RENDERER_PRESENTED;
    state.kind = PEN_RENDERER_CPU_UNAVAILABLE; state.generation = 1;
    state.browser_pid = 42; state.browser_birth = 123; state.supervisor_pid = 43;
    state.supervisor_birth = 120; state.presentation_epoch = 1; state.sequence = 1; state.observed_us = 1;
    memset(state.session, 'a', sizeof(state.session));
    unsigned char wire[PEN_RENDERER_WIRE_SIZE];
    assert(pen_renderer_encode(&state, wire, sizeof(wire)));
    assert(pen_renderer_decode(wire, sizeof(wire), &decoded));
    assert(decoded.kind == PEN_RENDERER_CPU_UNAVAILABLE && decoded.browser_birth == 123);
    assert(!pen_renderer_decode(wire, sizeof(wire) - 1, &decoded));
    return 0;
}

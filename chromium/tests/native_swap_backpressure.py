# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Observe same-Viz swap overlap without inventing frame dependency edges."""
from native_frame_trace import distribution

SEND = 'STEP_SEND_BUFFER_SWAP'
FINISH = 'STEP_FINISH_BUFFER_SWAP'
ACK = 'STEP_SWAP_BUFFERS_ACK'
DRAW = 'STEP_DRAW_AND_SWAP'
RECEIVE = 'STEP_RECEIVE_COMPOSITOR_FRAME'
AGGREGATE = 'STEP_SURFACE_AGGREGATION'


def _integer(value, minimum=1):
    assert type(value) is int and value >= minimum, 'Invalid swap timing or owner'
    return value


def _union(intervals):
    total = 0
    until = 0
    for first, last in sorted(intervals):
        total += max(0, last - max(first, until))
        until = max(until, last)
    return total


def analyze_swap_backpressure(graphics, matches, throttles):
    assert 0 < len(matches) <= 10000 and len(graphics) <= 200000, 'Unbounded swap trace'
    assert len(throttles) <= 100000, 'Unbounded throttle trace'
    displays = {}
    surfaces = {}
    for event in graphics:
        for key, store in (('display', displays), ('surface', surfaces)):
            identity = event.get(key)
            if identity is None:
                continue
            # Nonproducing attempts can reuse a surface ID; they are not stages.
            if event['step'] not in (SEND, FINISH, ACK, DRAW, RECEIVE, AGGREGATE):
                continue
            stages = store.setdefault(str(identity), {})
            assert event['step'] not in stages, 'Repeated swap/receive stage'
            _integer(event['ts'])
            stages[event['step']] = event

    swaps = {}
    partial = []
    for identity, stages in displays.items():
        if not {SEND, FINISH, ACK}.intersection(stages):
            continue
        if not {SEND, FINISH, ACK} <= stages.keys():
            partial.append(identity)
            continue
        send, finish, ack = (stages[key] for key in (SEND, FINISH, ACK))
        assert send['ts'] <= finish['ts'] <= ack['ts'], 'Reversed swap acknowledgement'
        owner = (_integer(send['upid']), _integer(send['utid']))
        assert owner == (ack['upid'], ack['utid']), 'ACK changed Viz owner'
        assert finish['upid'] == owner[0], 'GPU finish changed process'
        swaps[identity] = dict(send=send['ts'], finish=finish['ts'], ack=ack['ts'], owner=owner)

    for event in throttles:
        for key in ('ts', 'upid', 'utid', 'pending', 'cap'):
            _integer(event[key])
        assert event['pending'] >= event['cap'], 'Nonthrottled sample labelled throttled'

    rows = []
    selected = set()
    for match in matches:
        identity = str(match['display'])
        assert identity not in selected and identity in swaps, 'Missing/repeated selected ACK'
        selected.add(identity)
        stages = displays[identity]
        assert {DRAW, AGGREGATE} <= stages.keys(), 'Missing selected drawing stages'
        draw = stages[DRAW]
        source_ids = stages[AGGREGATE]['aggregated']
        sources = [surfaces[str(key)][RECEIVE] for key in source_ids
                   if str(key) in surfaces and RECEIVE in surfaces[str(key)]]
        assert len(sources) == 1, 'Ambiguous renderer surface'
        receive = sources[0]
        swap = swaps[identity]
        owner = swap['owner']
        assert owner == (draw['upid'], draw['utid']) == (receive['upid'], receive['utid']), \
            'Receive/draw changed Viz owner'
        first, last = receive['ts'], draw['ts']
        assert first <= last <= swap['send'] <= match['kms_ns'], 'Reversed selected pipeline'
        _integer(match['kms_ns'])
        prior = {key: value for key, value in swaps.items() if key != identity and
                 value['owner'] == owner and value['send'] < last and value['ack'] > first}
        intervals = [(max(first, value['send']), min(last, value['ack'])) for value in prior.values()]
        overlap = _union(intervals)
        assert 0 <= overlap <= last - first
        checks = [event for event in throttles if (event['upid'], event['utid']) == owner and
                  first <= event['ts'] < last]
        still_pending = sum(value['ack'] > last for value in prior.values())
        final_ack = max((value['ack'] for value in prior.values()), default=None)
        rows.append(dict(display=identity, native_serial=match['native_serial'],
            receive_ns=first, draw_ns=last, send_ns=swap['send'], ack_ns=swap['ack'],
            receive_to_draw_ms=(last - first) / 1e6, prior_swap_overlap_ms=overlap / 1e6,
            outside_observed_swap_ms=(last - first - overlap) / 1e6,
            prior_display_ids=sorted(prior), prior_still_pending_at_draw=still_pending,
            last_prior_ack_to_draw_ms=(last - final_ack) / 1e6 if final_ack is not None and not still_pending else None,
            throttle_checks=len(checks), observed_caps=sorted({event['cap'] for event in checks}),
            send_to_gpu_finish_ms=(swap['finish'] - swap['send']) / 1e6,
            gpu_finish_to_ack_ms=(swap['ack'] - swap['finish']) / 1e6,
            ack_to_kms_signed_ms=(match['kms_ns'] - swap['ack']) / 1e6))

    metrics = ('receive_to_draw_ms', 'prior_swap_overlap_ms', 'outside_observed_swap_ms',
               'last_prior_ack_to_draw_ms', 'send_to_gpu_finish_ms', 'gpu_finish_to_ack_ms',
               'ack_to_kms_signed_ms')
    return dict(frames=len(rows), complete_swaps=len(swaps), partial_display_ids=sorted(partial),
        selected_with_throttle=sum(bool(row['throttle_checks']) for row in rows),
        observed_caps=sorted({event['cap'] for event in throttles}),
        observed_pending=sorted({event['pending'] for event in throttles}),
        stages={key: distribution([row[key] for row in rows if row[key] is not None])
                if any(row[key] is not None for row in rows) else None for key in metrics},
        rows=rows, performance_accepted=False,
        limits=['Send/finish/ACK are joined by display ID and actual Viz owner, not nearest timestamps.',
                'Other same-Viz swaps are temporal overlap, not proven dependencies of this renderer frame.',
                'Time outside observed swaps is not proven idle, CPU time or deadline delay.',
                'Incomplete boundary swaps are listed; they cannot establish absence of backpressure.',
                'ACK and KMS have different boundaries; their signed interval is not clamped.',
                'No buffering, refresh, fence, release or scheduling behavior is modified.'])

# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Direct-child CPU partitions of actual exact-main-frame trace trees."""
from collections import Counter

from analyze_main_frame_trace import MAIN, DRAW, ABORT
from native_frame_trace import distribution
from paint_cpu_budget import _clock, analyze_budget


OWNERS = (MAIN, 'WebFrameWidgetImpl::UpdateLifecycle',
    'WebFrameWidgetImpl::BeginMainFrame', 'LocalFrameView::RunPaintLifecyclePhase', 'PrePaint')


def analyze_main_tasks(rows, matches):
    # Reuse the existing strict frame/thread/ancestry/wall validation, not a
    # second clock repair or nearest-time matcher.
    analyze_budget(rows, matches)
    terminals = {m['main_slice']: m['terminal'] for m in matches}
    trees = {m['main_slice']: {} for m in matches}
    children = {m['main_slice']: {} for m in matches}
    for row in rows:
        tree = trees[row['main_slice']]
        tree[row['slice']] = row
        children[row['main_slice']].setdefault(row['parent_id'], []).append(row)
    partitions = []
    for identity, tree in trees.items():
        for owner in tree.values():
            if owner['kind'] not in OWNERS:
                continue
            parent_status, parent_span = _clock(owner)
            direct = sorted(children[identity].get(owner['slice'], []), key=lambda r: (r['ts'], r['slice']))
            assert all(a['ts'] + a['dur'] <= b['ts'] for a, b in zip(direct, direct[1:])), \
                'Overlapping direct wall children'
            values = []
            spans = []
            for child in direct:
                status, span = _clock(child)
                if status == 'complete' and parent_status != 'complete':
                    status = 'parent-' + parent_status
                if status == 'complete' and not (parent_span[0] <= span[0] <= span[1] <= parent_span[1]):
                    status = 'outside-parent-clock'
                if status == 'complete':
                    spans.append(span)
                values.append(dict(slice=child['slice'], kind=child['kind'], category=child['category'],
                    wall_ms=child['dur']/1e6, cpu_status=status,
                    cpu_ms=child['thread_cpu']/1e6 if status == 'complete' else None))
            spans.sort()
            overlap = any(a[1] > b[0] for a, b in zip(spans, spans[1:]))
            complete = parent_status == 'complete' and all(v['cpu_status'] == 'complete' for v in values) and not overlap
            cpu = None if parent_status != 'complete' else owner['thread_cpu']/1e6
            child_ns = sum(v['thread_cpu'] for v in direct) if complete else None
            residual_ns = owner['thread_cpu']-child_ns if complete else None
            assert residual_ns is None or residual_ns >= 0, 'Child CPU exceeds its owner'
            partitions.append(dict(main_slice=identity, main_id=tree[identity]['main_id'], upid=owner['upid'],
                owner_slice=owner['slice'], owner=owner['kind'],
                cohort='drawn' if terminals[identity] == DRAW else 'aborted' if terminals[identity] == ABORT else 'no-terminal',
                wall_ms=owner['dur']/1e6, cpu_status=parent_status, cpu_ms=cpu, children=values,
                overlapping_child_cpu=overlap, partition_complete=complete,
                observed_child_cpu_ms=None if child_ns is None else child_ns/1e6,
                unreported_cpu_ms=None if residual_ns is None else residual_ns/1e6,
                unreported_wall_ms=(owner['dur']-sum(v['dur'] for v in direct))/1e6))
    summaries = []
    for owner in OWNERS:
        for cohort in ('drawn', 'aborted', 'no-terminal'):
            selected = [p for p in partitions if p['owner'] == owner and p['cohort'] == cohort]
            if not selected:
                continue
            complete = [p for p in selected if p['partition_complete']]
            groups = {}
            for part in complete:
                for child in part['children']:
                    key = (child['kind'], child['category'])
                    group = groups.setdefault(key, dict(kind=key[0], category=key[1], scopes=0, cpu_total_ms=0., wall_total_ms=0.))
                    group['scopes'] += 1
                    group['cpu_total_ms'] += child['cpu_ms']
                    group['wall_total_ms'] += child['wall_ms']
            summaries.append(dict(owner=owner, cohort=cohort, observed_owners=len(selected),
                complete_partitions=len(complete), unknown_partitions=len(selected)-len(complete),
                owner_clock_statuses=dict(Counter(p['cpu_status'] for p in selected)),
                child_clock_statuses=dict(Counter(c['cpu_status'] for p in selected for c in p['children'])),
                overlapping_partitions=sum(p['overlapping_child_cpu'] for p in selected),
                cpu_total_ms=sum(p['cpu_ms'] for p in complete) if complete else None,
                unreported_cpu_total_ms=sum(p['unreported_cpu_ms'] for p in complete) if complete else None,
                cpu=distribution([p['cpu_ms'] for p in complete]) if complete else None,
                unreported_cpu=distribution([p['unreported_cpu_ms'] for p in complete]) if complete else None,
                direct_children=sorted(groups.values(), key=lambda g: (-g['cpu_total_ms'], g['kind'], g['category']))))
    return dict(kind='exact_main_direct_child_cpu_partitions', frames=len(matches), per_owner=partitions,
        summaries=summaries, performance_accepted=False,
        limits=['Actual direct children only: nested scopes are not added to their parents.',
            'Each complete partition shares one valid parent clock; missing/invalid/overlapping clocks stay unknown.',
            'Unreported CPU includes all work without recorded direct-child scopes, including tracing overhead.',
            'Owner groups overlap hierarchically; their totals/quantiles must not be added.',
            'Drawn means first draw attempt, not physical presentation; these diagnostics do not prove a speedup.'])

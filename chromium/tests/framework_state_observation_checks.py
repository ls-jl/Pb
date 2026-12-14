# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Validate diagnostic native window observations, not input admission."""


def decode_observation(raw):
    assert raw['v'] == 1 and isinstance(raw['t'], str)
    if 'h' in raw:
        header = raw['h']
        assert type(header['r']) is bool
        state = dict(ready=header['r'])
        if header['r']:
            state.update(ui_tid=header['u'], observed_us=header['us'], ime_height=header['h'],
                focus=header['f'], sequence=header['s'], windowCount=header['n'])
        return dict(tag=raw['t'], state=state)
    window = raw['w']
    value = dict(type=window['k'], left=window['x'], top=window['y'],
        layer=window['l'], flags=window['f'])
    # Older receipts did not collect dimensions; never fabricate them.
    for key, field in (('w', 'width'), ('h', 'height')):
        if key in window:
            assert type(window[key]) is int and 0 <= window[key] <= 16384
            value[field] = window[key]
    return dict(tag=raw['t'], seq=raw['s'], index=raw['i'], window=value)


def assess_observations(rows, ui_tid):
    groups = {}
    previous = 0
    for row in rows:
        state = row.get('state')
        if state is not None:
            if not state.get('ready'):
                continue
            sequence = state['sequence']
            assert type(sequence) is int and sequence > previous, 'Repeated or unordered native snapshot'
            assert state['ui_tid'] == ui_tid, 'Observer did not run on the verified UI looper'
            assert type(state['windowCount']) is int and 0 <= state['windowCount'] <= 32
            assert type(state['observed_us']) is int and state['observed_us'] > 0
            previous = sequence
            groups[sequence] = dict(state=state, windows={})
        elif 'window' in row:
            assert row['seq'] in groups, 'Window without its native snapshot'
            group = groups[row['seq']]
            index = row['index']
            assert type(index) is int and 0 <= index < group['state']['windowCount']
            assert index not in group['windows'], 'Duplicate window observation'
            group['windows'][index] = row['window']
    snapshots = []
    for sequence, group in groups.items():
        state, windows = group['state'], group['windows']
        assert len(windows) == state['windowCount'], 'Incomplete native window observation'
        assert not snapshots or state['observed_us'] > snapshots[-1]['observed_us']
        assert state['focus'] in {window['type'] for window in windows.values()}, 'Focus missing from native renderables'
        snapshots.append(dict(state, sequence=sequence, windows=list(windows.values())))
    assert snapshots, 'No native snapshots'
    control = next((item for item in snapshots if item['focus'] == 'control-center'), None)
    keyboard = next((item for item in snapshots if item['focus'] == 'keyboard'), None)
    assert control and keyboard and control['sequence'] < keyboard['sequence'], 'Real control-center/keyboard transitions missing'
    before = next((item for item in snapshots if item['focus'] == 'page' and item['sequence'] < control['sequence']), None)
    after = next((item for item in snapshots if item['focus'] == 'page' and item['sequence'] > keyboard['sequence'] and
                  not any(window['type'] == 'keyboard' for window in item['windows'])), None)
    assert before and after, 'Normal page before/after the real global windows was not observed'
    assert any(window['type'] == 'floating' and window['flags'] == 3 for window in before['windows'])
    # The height remains nonzero when no keyboard Window is rendered. This
    # regression specifically refuses to promote height-only visibility.
    assert before['ime_height'] > 0 and after['ime_height'] > 0
    return dict(native_window_transitions_observed=True, ui_tid=ui_tid,
        snapshots=len(snapshots), control_sequence=control['sequence'],
        keyboard_sequence=keyboard['sequence'], returned_sequence=after['sequence'],
        height_is_not_visibility=True, terminal_reason_observed=False,
        production_arbitration_accepted=False)


def assess_view_geometry(rows, observations):
    """Join complete diagnostic trees to their native snapshot, never grant input.

    Background bounds are observations, not proof that a custom View cannot
    paint elsewhere. In particular, a full-screen FloatingWindow is not a hole.
    """
    snapshots = {row['state']['sequence']: row['state'] for row in observations
                 if row.get('state', {}).get('ready')}
    windows = {(row['seq'], row['index']): row['window'] for row in observations if 'window' in row}
    groups = {}
    for row in rows:
        assert row['v'] == 1
        sequence = row['s']
        assert sequence in snapshots, 'View tree without its native snapshot'
        if 'n' in row:
            assert sequence not in groups, 'Repeated view-tree header'
            assert row['ok'] is True and row['done'] is True, 'Unsupported/truncated view tree'
            assert type(row['n']) is int and 0 <= row['n'] <= 96
            groups[sequence] = dict(count=row['n'], nodes={})
            continue
        assert sequence in groups, 'View row without its tree'
        group = groups[sequence]
        index = row['i']
        assert type(index) is int and 0 <= index < group['count']
        node = group['nodes'].setdefault(index, {})
        keys = [key for key in ('g', 'a', 'k') if key in row]
        assert len(keys) == 1 and keys[0] not in node, 'Missing/duplicate view chunk'
        node[keys[0]] = row[keys[0]]
    candidates = []
    for sequence, group in groups.items():
        assert len(group['nodes']) == group['count'], 'Incomplete view rows'
        projected = {}
        for index in range(group['count']):
            node = group['nodes'][index]
            assert set(node) == {'g', 'a', 'k'}, 'Incomplete geometry/style/type'
            assert isinstance(node['k'], str) and node['k'] != 'type_too_long'
            assert isinstance(node['g'], list) and len(node['g']) == 7
            assert all(type(value) is int for value in node['g'])
            window, parent, depth, x, y, width, height = node['g']
            assert 0 <= width <= 16384 and 0 <= height <= 16384 and 0 <= depth <= 12
            assert isinstance(node['a'], list) and len(node['a']) == 6
            color, alpha, visible, clickable, long_clickable, background = node['a']
            assert type(color) is int and 0 <= color <= 0xffffffff
            assert type(alpha) in (int, float) and 0 <= alpha <= 1
            assert all(type(flag) is int and flag in (0, 1) for flag in
                       (visible, clickable, long_clickable, background))
            owner = windows[(sequence, window)]
            assert owner['type'] == 'floating'
            if parent == -1:
                assert depth == 0
                origin = (owner['left'], owner['top'])
            else:
                assert 0 <= parent < index, 'Invalid/cyclic view parent'
                ancestor = projected[parent]
                assert ancestor['window'] == window and ancestor['depth'] + 1 == depth
                origin = (ancestor['x'], ancestor['y'])
            item = dict(window=window, depth=depth, x=origin[0] + x, y=origin[1] + y,
                        width=width, height=height, type=node['k'])
            projected[index] = item
            if visible and alpha > 0 and background:
                candidates.append(dict(item, sequence=sequence, clickable=bool(clickable or long_clickable)))
    assert groups, 'No view geometry observed'
    assert candidates, 'No background-bearing descendant observed'
    return dict(snapshots=len(groups), background_descendants=candidates,
                production_arbitration_accepted=False, custom_drawing_excluded=False)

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
"""Bounded native menu motion; count KMS completions only during real drags."""
import math
import shlex
import statistics
import time

from native_process_sample import sample_processes
from native_rotated_chrome_checks import panel_bounds


def active_commits(before, after, timing):
    assert timing['reverse_swipe_status'] == 0 and timing['clock'] == 'CLOCK_MONOTONIC'
    windows = timing['windows_ns']
    assert len(windows) == 2
    previous = before['sampled_ns']
    for start, end in windows:
        assert isinstance(start, int) and isinstance(end, int) and previous < start < end
        assert 450_000_000 <= end - start <= 800_000_000, 'Unexpected physical drag duration'
        previous = end
    assert previous < after['sampled_ns'] and after['last_ns'] <= after['sampled_ns']
    assert before['clock_errors'] == after['clock_errors'] == 0
    count = after['commits'] - before['commits']
    intervals = after['intervals_ns']
    assert 0 < count <= len(intervals), 'KMS ring does not cover this burst'
    assert after['last_ns'] >= before['last_ns']
    assert all(isinstance(value, int) and value > 0 for value in intervals[-count:])
    # Reconstruct device-clock completion times; never count the idle gap while
    # the host samples /proc, captures a frame or waits for the next command.
    end = after['last_ns']
    rows = []
    for interval in reversed(intervals[-count:]):
        rows.append((end - interval, end))
        end -= interval
    assert end == before['last_ns'], 'Presentation interval history is discontinuous'
    result = []
    for start, end in windows:
        completions = sorted(b for _, b in rows if start <= b <= end)
        covered = [b-a for a, b in rows if start <= a < b <= end]
        assert len(completions) >= 2 and covered, 'No sustained native menu presentation'
        result.append({'start_ns': start, 'end_ns': end, 'completed': len(completions),
            'intervals_ns': covered, 'first_completion_delay_ms': (completions[0]-start)/1e6})
    return result


def summarize_round(round_):
    strokes = [stroke for burst in round_['bursts']
        for stroke in active_commits(burst['before'], burst['after'], burst['timing'])]
    assert len(strokes) == 12, 'Six bounded reverse pairs are required per warm round'
    seconds = sum(row['end_ns']-row['start_ns'] for row in strokes)/1e9
    intervals = sorted(value/1e6 for row in strokes for value in row['intervals_ns'])
    samples = round_['samples']
    assert len(samples) == 7
    for role in ('browser', 'renderer', 'weston'):
        identities = [{(pid, p['birth']) for pid, p in row['processes'].items() if p['role'] == role}
            for row in samples]
        assert identities[0] and all(value == identities[0] for value in identities), 'Core process restarted'
    assert min(row['system']['MemAvailable'] for row in samples) >= 80*1024
    pss = [(row['pss_kb']+row['swap_pss_kb'])/1024 for row in samples]
    assert max(pss) <= 640, 'Protective stop: owned process memory exceeds 640 MiB'
    return {'active_seconds': seconds, 'kms_fps': sum(row['completed'] for row in strokes)/seconds,
        'kms_interval_p50_ms': statistics.median(intervals),
        'kms_interval_p95_ms': intervals[min(len(intervals)-1, math.floor(len(intervals)*.95))],
        'first_completion_delay_p95_ms': sorted(row['first_completion_delay_ms'] for row in strokes)[-1],
        'interburst_median_pss_swap_mib': statistics.median(pss), 'sampled_peak_pss_swap_mib': max(pss),
        'sampling_mean_ms': statistics.mean(row['sampling_seconds'] for row in samples)*1000}


def run_menu_performance_checks(endpoint, read_page, inject, capture, frame_stats,
        shell, runtime, work, current, directory, evidence, host_pid, host_birth, accelerated, frame_trace=None):
    from PIL import Image, ImageChops
    from cdp_client import Client, get_json
    from native_overflow_checks import logical_menu
    width, height, toolbar = current['width'], current['height'], current['toolbar']
    button = (width*.9, 59) if width < height else (width-min(80, max(1, width//12))/2, 22)
    _,top,menu_width,menu_height = panel_bounds(width,height,toolbar)
    start = (width-menu_width*.55, top+menu_height/2)
    end = (width-menu_width*.95, start[1])
    target = next(item for item in get_json(endpoint+'/json/list') if item['type'] == 'page')
    client = Client(target['webSocketDebuggerUrl'])
    q = shlex.quote
    trial = {'kind': 'native-overflow-drag', 'rounds': [], 'strokes_per_round': 12,
        'steps_per_stroke': 32, 'duration_ms': 480, 'menu_width': menu_width,
        'grid': [2, 3] if width < height else [3, 2], 'rounds_required': 3}
    if frame_trace:trial['native_trace_enabled']=True
    evidence['menu_performance'] = trial
    try:
        if accelerated:
            stopped = client.call('Runtime.evaluate', {'expression': 'window.stopRotationBenchmarkGpu?.()',
                'returnByValue': True})['result'].get('value')
            assert stopped is True, 'Cannot stop the fixture animation before native UI measurement'
        time.sleep(.5)
        gpu_frames = read_page().get('gpu', {}).get('frames') if accelerated else None
        idle = [frame_stats()]
        time.sleep(.5)
        idle.append(frame_stats())
        assert idle[1]['commits'] == idle[0]['commits'], 'Webpage is still presenting during menu-only trial'
        trial['idle_before'] = idle
        page_before = read_page()['result']
        inject('tap', button)
        first = current['mode']+'-menu-perf-before'
        capture(first)
        log_before = shell('cat '+q(work+'/chromium.log'))
        for number in range(3):
            round_ = {'round': number, 'bursts': [], 'samples': []}
            trial['rounds'].append(round_)
            if frame_trace:frame_trace('start')
            try:
                for burst in range(6):
                    assert shell('pidof miniapp') == host_pid and \
                        shell("awk '{print $22}' /proc/"+host_pid+'/stat') == host_birth, 'MiniApp host changed'
                    assert shell("awk '{print $3}' /proc/"+host_pid+'/stat') not in ('T', 't', 'Z')
                    sample = sample_processes(shell, runtime)
                    round_['samples'].append(sample)
                    assert sample['system']['MemAvailable'] >= 80*1024 and \
                        sample['pss_kb']+sample['swap_pss_kb'] <= 640*1024, 'Protective memory stop'
                    before = frame_stats()
                    timing = inject('swipe-reverse-timed', start, end)
                    time.sleep(.2)  # Snap may finish here; it is excluded from the active windows.
                    after = frame_stats()
                    row = {'before': before, 'after': after, 'timing': timing}
                    round_['bursts'].append(row)
                    active_commits(before, after, timing)
            finally:
                if frame_trace:
                    frame_trace('stop')
                    round_['frame_trace']=frame_trace('read')
            if frame_trace:
                from native_menu_trace import analyze_menu_trace
                round_['trace_summary']=analyze_menu_trace(round_['frame_trace'],round_['bursts'],accelerated)
            round_['samples'].append(sample_processes(shell, runtime))
            round_['summary'] = summarize_round(round_)
        log = shell('cat '+q(work+'/chromium.log'))[len(log_before):]
        import re
        begins = re.findall(r'Pen overflow begin page=(\d+) offset=(\S+) visible_x=(-?\d+) model_x=(-?\d+) interrupted=([01])', log)
        assert len(begins) == 36 and all(a == b and math.isfinite(float(offset))
            for _, offset, a, b, _ in begins), 'Lost/native menu model drifted during real input'
        assert not re.search(r'Pen panel=\d+ epoch=', log), 'Paging activated a menu cell'
        trial['native_begins'] = begins
        last = current['mode']+'-menu-perf-after'
        capture(last)
        images = [logical_menu(Image.open(directory/(name+'.png')).convert('RGB'),
            width, height, toolbar, current['rotation']) for name in (first, last)]
        error = max(high for _, high in ImageChops.difference(*images).getextrema())
        trial['stopped_pixel_error'] = error
        assert error <= 8, 'Reverse menu motion did not return to the same settled image'
        page_after = read_page()
        assert all(page_before[key] == page_after['result'][key] for key in ('clicks', 'touches', 'cancels', 'last'))
        assert not accelerated or page_after['gpu']['frames'] == gpu_frames, 'WebGL animation contaminated native UI measurements'
        trial['page_input_unchanged'] = True
        trial['animation_stopped'] = True
        inject('tap', button)
    finally:
        client.close()

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Aggregate private samples without treating RSS sums or idle time as load."""
import statistics


def summary(result, clock_ticks=100):
    samples = result['samples']
    if not samples:
        return {}
    start = result.get('start', {'at': samples[0]['at']})['at']
    finish = result.get('finish', {'at': samples[-1]['at']})['at']
    active = [s for s in samples if start <= s['at'] <= finish]
    ticks = elapsed = 0
    for earlier, later in zip(active, active[1:]):
        for pid, process in later['processes'].items():
            old = earlier['processes'].get(pid)
            if old and old['birth'] == process['birth']:
                ticks += max(0, process['ticks'] - old['ticks'])
        elapsed += later['at'] - earlier['at']
    return {'peak_pss_mib': max(s['pss_kb'] for s in samples) / 1024,
            'active_median_pss_mib': statistics.median(s['pss_kb'] for s in active) / 1024 if active else None,
            'peak_swap_pss_mib': max(s['swap_pss_kb'] for s in samples) / 1024,
            'cpu_one_core_percent': ticks * 100 / clock_ticks / elapsed if elapsed else None,
            'cpu_covered_seconds': elapsed,
            'min_available_mib': min(s['system']['MemAvailable'] for s in samples) / 1024,
            'benchmark': result.get('finish', {}).get('data')}

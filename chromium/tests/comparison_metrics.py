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

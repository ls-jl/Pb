"""Compare paired loopback diagnostics, never claim device FPS or full sandboxing."""
import argparse
import json
import statistics
from pathlib import Path


def summarize(control, candidate):
    if len(control) != len(candidate) or len(control) < 3:
        raise ValueError('need at least three pairs')
    ref = control[0]
    if ref['mode'] not in ('base','direct'):
        raise ValueError('expected a shared-UID control')
    for mode, runs in ((ref['mode'], control), ('split', candidate)):
        for row in runs:
            if (row['mode'] != mode or row['status'] != 'workload-pass'
                    or row['inputs'] != ref['inputs'] or row['proof'] != ref['proof']
                    or row.get('cleaned') is False):
                raise ValueError('different builds, results or incomplete run')
            marks = row['marks']
            if set(marks) != {'pb-uid-top', 'pb-uid-child'}:
                raise ValueError('missing frame attribution')
            pids = [row['browser'], *marks.values()]
            if len(set(pids)) != 3 or set(row['proc']) != set(map(str, pids)):
                raise ValueError('missing or shared PID')
            ids = []
            for pid in pids:
                fields = dict(line.split(':', 1) for line in row['proc'][str(pid)].splitlines()[1:])
                uid = int(fields['Uid'].split()[0])
                if (fields['Uid'].split() != [str(uid)]*4 or fields['Gid'].split() != [str(uid)]*4
                        or fields['Groups'].strip() or int(fields['NoNewPrivs']) != 1
                        or any(int(fields[key],16) for key in ('CapBnd','CapPrm','CapEff','CapInh'))):
                    raise ValueError('credentials mismatch')
                ids.append(uid)
            if (ids != row['uids'] or ids[0] != 58720 or not all(58720<=x<=58728 for x in ids) or
                    (len(set(ids)) != 3 if mode == 'split' else len(set(ids)) != 1)):
                raise ValueError('wrong role identities')
            for workload in ('scroll','game'):
                data = row[workload]
                if (data['visible'] != 'visible' or data['score'] <= 0 or
                        any(data[k] != ref[workload][k] for k in ('width','height'))):
                    raise ValueError('invalid workload')
            if sum(map(int, row['pss'].split())) != row['pss_kib']:
                raise ValueError('invalid memory sample')
    metrics = {'memory_mib': lambda x: x['pss_kib']/1024}
    for workload in ('scroll','game'):
        for key in ('fps','p95'):
            metrics[workload+'_'+key] = lambda x, w=workload, k=key: x[w][k]
    if all('host_to_both_results_ms' in row for row in control + candidate):
        metrics['host_to_both_results_ms'] = lambda x: x['host_to_both_results_ms']
    result = {}
    for name, get in metrics.items():
        a,b = ([get(row) for row in runs] for runs in (control, candidate))
        change = 100*(statistics.median(b)/statistics.median(a) - 1)
        result[name] = dict(base=a, split=b, median_change_percent=round(change,3))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for mode in ('base','split'):
        parser.add_argument('--'+mode, nargs='+', type=Path, required=True)
    args = parser.parse_args()
    paths = [p.resolve() for p in args.base+args.split]
    if len(set(paths)) != len(paths):
        parser.error('duplicate sample')
    print(json.dumps(summarize(*[[json.loads(path.read_text()) for path in group]
                                 for group in (args.base,args.split)]),indent=2))

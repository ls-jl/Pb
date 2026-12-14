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
"""Compare paired loopback diagnostics, never claim device FPS or full sandboxing."""
import argparse
import json
import statistics
from pathlib import Path


def summarize(control, candidate):
    if len(control) != len(candidate) or len(control) < 3:
        raise ValueError('need at least three pairs')
    ref = control[0]
    experiment = candidate[0]['mode']
    if ref['mode'] not in ('base','direct','split') or experiment not in ('split','warm') or ref['mode']==experiment:
        raise ValueError('expected distinct launch modes')
    for mode, runs in ((ref['mode'], control), (experiment, candidate)):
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
                if mode == 'warm':
                    exe = 'pen_seed'
                    if (not row.get('cleaned') or not row['proc'][str(pid)].splitlines()[0].endswith('/runtime/'+exe)
                            or 'runtime/pen_seed' not in row['inputs']):
                        raise ValueError('missing prewarm evidence')
                fields = dict(line.split(':', 1) for line in row['proc'][str(pid)].splitlines()[1:])
                uid = int(fields['Uid'].split()[0])
                if (fields['Uid'].split() != [str(uid)]*4 or fields['Gid'].split() != [str(uid)]*4
                        or fields['Groups'].strip() or int(fields['NoNewPrivs']) != 1
                        or any(int(fields[key],16) for key in ('CapBnd','CapPrm','CapEff','CapInh'))):
                    raise ValueError('credentials mismatch')
                ids.append(uid)
            if (ids != row['uids'] or ids[0] != 58720 or not all(58720<=x<=58728 for x in ids) or
                    (len(set(ids)) != 3 if mode in ('split','warm') else len(set(ids)) != 1)):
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
        result[name] = {ref['mode']:a,experiment:b,'median_change_percent':round(change,3)}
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

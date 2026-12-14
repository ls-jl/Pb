# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Attribute resident memory without adding overlapping kernel counters."""
import math
import re
import statistics

FIELDS=('Pss','Rss','Pss_Anon','Pss_File','Pss_Shmem','Private_Clean','Private_Dirty','Anonymous')
CLASSES=('Pss_Anon','Pss_File','Pss_Shmem')


def summarize_residency(samples):
    if not samples:raise ValueError('No residency samples')
    missing=set()
    previous=None
    for sample in samples:
        at=sample.get('at')
        if isinstance(at,bool) or not isinstance(at,(int,float)) or not math.isfinite(at) or (previous is not None and at<=previous):
            raise ValueError('Invalid residency sample clock')
        previous=at
        if not sample.get('processes'):raise ValueError('No owned process residency')
        for process in sample['processes'].values():
            if not isinstance(process.get('role'),str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}',process['role']):
                raise ValueError('Invalid process role')
            if not {'Pss','Rss'}<=process.keys():raise ValueError('Missing total residency counters')
            missing.update(set(FIELDS)-process.keys())
            for key in set(FIELDS)&process.keys():
                value=process[key]
                if isinstance(value,bool) or not isinstance(value,int) or value<0:
                    raise ValueError('Invalid residency counter: '+key)
            if (set(CLASSES)|{'Pss'})<=process.keys():
                if abs(sum(process[key] for key in CLASSES)-process['Pss'])>4:
                    raise ValueError('Inconsistent proportional memory classes')
        if 'pss_kb' in sample and sample['pss_kb']!=sum(p['Pss'] for p in sample['processes'].values()):
            raise ValueError('Group PSS differs from owned processes')
    if missing:
        return {'available':False,'missing_fields':sorted(missing),'samples':len(samples)}

    def series_summary(series):
        return {name:{key:operation(row[key]/1024 for row in series) for key in FIELDS}
            for name,operation in (('median_mib',statistics.median),
                ('first_mib',lambda values:next(iter(values))),
                ('last_mib',lambda values:list(values)[-1]))}

    groups=[];roles={}
    for sample in samples:
        group=dict.fromkeys(FIELDS,0);by_role={}
        for process in sample['processes'].values():
            role=by_role.setdefault(process['role'],dict.fromkeys(FIELDS,0))
            for key in FIELDS:
                group[key]+=process[key]
                role[key]+=process[key]
        groups.append(group)
        for role,values in by_role.items():roles.setdefault(role,[]).append(values)
    return {'available':True,'samples':len(samples),'group':series_summary(groups),
        'roles':{role:{'samples_present':len(values),**series_summary(values)} for role,values in roles.items()},
        'limits':['Kernel classes describe residency, not JS/native allocation stacks.',
            'Private/anonymous counters overlap PSS/RSS and must not be added to group PSS.',
            'Group medians use same-sample sums; independent role/class medians need not sum to them.',
            'A role absent from a sample is not assigned fabricated zero counters.',
            'Role first/last values refer to its first/last observed samples.']}

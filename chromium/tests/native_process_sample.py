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
"""Owned process PSS/ticks, never RSS sums or command-line/URL logging."""
import shlex
import time
from collect_gpu_scope import classify

# Optional kernel counters explain residency; they overlap with PSS/RSS and
# must never be added to the group totals or guessed when a kernel omits them.
MEMORY_FIELDS=('Pss','Rss','Swap','SwapPss','Pss_Anon','Pss_File','Pss_Shmem',
    'Private_Clean','Private_Dirty','Anonymous')

def stat_identity(raw,*,fault_counters=False):
    assert type(fault_counters) is bool,'Invalid process fault-counter mode'
    assert ')' in raw,'Missing process identity'
    fields=raw[raw.rfind(')')+2:].split()
    assert len(fields)>=20 and fields[19].isdecimal(),'Malformed process identity'
    result={'state':fields[0],'birth':fields[19],'ticks':int(fields[11])+int(fields[12])}
    if fault_counters:
        # The list starts at stat field 3; use process fields 10/12, not child faults.
        assert fields[7].isdecimal() and fields[9].isdecimal(),'Missing process fault counters'
        result.update(minor_faults=int(fields[7]),major_faults=int(fields[9]))
    return result


def device_fd_present(shell, pid, birth, node):
    """Observe a live owner's device without statting unrelated changing FDs."""
    pid = str(pid)
    assert pid.isdecimal() and str(birth).isdecimal(), 'Missing process identity'
    assert node.startswith('/') and not any(c in node for c in '\n\r\0'), 'Invalid device path'
    def verify():
        value = stat_identity(shell('cat /proc/' + pid + '/stat'))
        assert value['birth'] == str(birth) and value['state'] not in ('Z','X','T','t'), \
            'Device owner changed or stopped during FD observation'
    verify()
    root = '/proc/' + pid + '/fd'
    observed = shell(f'''test -r {root} -a -x {root} || exit 71
found=0
for fd in {root}/*; do
    [ -L "$fd" ] || continue
    if target=$(readlink "$fd"); then
        [ "$target" != {shlex.quote(node)} ] || found=1
    elif [ -L "$fd" ]; then
        exit 72
    fi
done
test -r {root} -a -x {root} || exit 73
printf 'PEN_DEVICE_FD=%s\\n' "$found"''').strip()
    verify()
    assert observed in ('PEN_DEVICE_FD=0', 'PEN_DEVICE_FD=1'), 'Malformed FD observation'
    return observed == 'PEN_DEVICE_FD=1'


def parse_sample(raw,runtime,*,fault_counters=False):
    assert type(fault_counters) is bool,'Invalid process fault-counter mode'
    result={'processes':{},'system':{}}
    current=None;pid=None
    for line in raw.splitlines():
        if line.startswith('PID='):
            pid=line[4:];current={};continue
        if line=='END':
            if current and current.get('before') and current.get('after') and current['before']['birth']==current['after']['birth'] and {'Pss','Rss','Swap','SwapPss'}<=current.keys():
                identity=current['after']
                if identity['state']!='Z' and current.get('exe','').startswith(runtime+'/'):
                    assert identity['state'] not in ('T','t'),'Owned process was suspended'
                    if fault_counters:
                        assert all(identity[key]>=current['before'][key] for key in ('minor_faults','major_faults')), \
                            'Process fault counters went backwards'
                    role='supervisor' if current['exe']==runtime+'/browser-supervisor' else classify(current.get('command',''),current['exe'])
                    result['processes'][pid]={**identity,'role':role,
                        **{key:current[key] for key in MEMORY_FIELDS if key in current}}
            current=None;continue
        if line.startswith(('MemAvailable:','SwapFree:')):
            key,value=line.split(':',1);result['system'][key]=int(value.split()[0]);continue
        if current is None:continue
        if line.startswith('EXE='):current['exe']=line[4:]
        elif line.startswith('CMD='):current['command']=line[4:]
        elif line.startswith('BEFORE='):current['before']=stat_identity(line[7:],fault_counters=fault_counters)
        elif line.startswith('AFTER='):current['after']=stat_identity(line[6:],fault_counters=fault_counters)
        elif ':' in line:
            key,value=line.split(':',1)
            if key in MEMORY_FIELDS:
                amount=int(value.split()[0])
                assert amount>=0,'Negative process memory counter'
                current[key]=amount
    assert {'browser','renderer','weston'}<={process['role'] for process in result['processes'].values()},'Incomplete owned process sample'
    assert {'MemAvailable','SwapFree'}<=result['system'].keys(),'Incomplete system pressure sample'
    result['pss_kb']=sum(process['Pss'] for process in result['processes'].values())
    result['swap_pss_kb']=sum(process.get('SwapPss',0) for process in result['processes'].values())
    return result


def sample_processes(shell,runtime,native_probe=None,*,fault_counters=False):
    assert type(fault_counters) is bool,'Invalid process fault-counter mode'
    if native_probe is not None:
        assert not fault_counters,'Native snapshot does not expose this fault-counter schema'
        from native_resource_snapshot import read_snapshot
        before=time.monotonic();result=read_snapshot(shell,native_probe,runtime);after=time.monotonic()
        assert after>=before,'Host resource observation clock went backwards'
        result.update(at=(before+after)/2,sampling_seconds=after-before)
        return result
    root=shlex.quote(runtime)
    command=f'''for p in $(pidof pen_browser weston browser-supervisor pen-vis-copy pen-alpha-reader); do
exe=$(readlink /proc/$p/exe)
case "$exe" in {root}/*)
echo PID=$p; echo EXE=$exe
echo BEFORE=$(cat /proc/$p/stat)
printf 'CMD='; tr '\\000' ' ' < /proc/$p/cmdline; echo
grep -E '^(Rss|Pss|Swap|SwapPss|Pss_Anon|Pss_File|Pss_Shmem|Private_Clean|Private_Dirty|Anonymous):' /proc/$p/smaps_rollup
echo AFTER=$(cat /proc/$p/stat)
echo END
;; esac
done
grep -E '^(MemAvailable|SwapFree):' /proc/meminfo'''
    before=time.monotonic();raw=shell(command);after=time.monotonic()
    result=parse_sample(raw,runtime,fault_counters=fault_counters)
    result.update(at=(before+after)/2,sampling_seconds=after-before)
    return result

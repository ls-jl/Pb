# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Read-only MiniApp mapping accounting; named PSS is not allocator ownership."""
import hashlib
import re
import time

HEADER = re.compile(r'^[0-9a-f]+-[0-9a-f]+\s+\S+\s+[0-9a-f]+\s+(\S+)\s+(\d+)\s*(.*)$')
FIELDS = ('Pss','Rss','Private_Clean','Private_Dirty','SwapPss')


def mapping_category(path, inode, package):
    path = path.removesuffix(' (deleted)')
    if not path: return 'anonymous_unlabeled'
    if path == '[heap]': return 'heap_label'
    if re.fullmatch(r'\[stack(?::[0-9]+)?\]', path): return 'stack_label'
    if path.startswith('[anon:'): return 'anonymous_labeled'
    if path.startswith('/dev/ashmem/'): return 'ashmem'
    if path.startswith(('/memfd:', 'memfd:')): return 'memfd'
    if path.startswith('/dev/'): return 'device_mapped'
    if path.startswith(package + '/'):
        if '/libs/' in path and re.fullmatch(r'libjsapi_browser_[A-Za-z0-9_]+\.so', path.rsplit('/', 1)[-1]):
            return 'owned_browser_bridge'
        return 'other_owned_package'
    if path.startswith('/userdisk/secondary/miniapp/data/mini_app/pkg/'):
        return 'other_miniapp_package'
    if inode != '0' and path.startswith('/'):
        return 'system_file' if path.startswith(('/usr/', '/lib/', '/bin/')) else 'other_file'
    return 'special_or_unknown'


def parse_smaps(raw, package, *, residency=False):
    totals = dict.fromkeys(FIELDS, 0)
    objects = {}
    current = None
    sections = 0
    categories = {}
    largest = []
    device_nodes = {}
    def finish():
        if current is None: return
        assert all(key in current['memory'] for key in FIELDS), 'Incomplete smaps section'
        for key in FIELDS: totals[key] += current['memory'][key]
        path = current['path'].removesuffix(' (deleted)')
        if residency:
            category = mapping_category(current['path'], current['inode'], package)
            row = categories.setdefault(category, {'vmas':0, 'virtual_kib':0,
                                                    'memory_kb':dict.fromkeys(FIELDS, 0)})
            start, end = current['span']
            row['vmas'] += 1
            row['virtual_kib'] += (end - start) // 1024
            for field in FIELDS: row['memory_kb'][field] += current['memory'][field]
            if re.fullmatch(r'/dev/(?:dri/(?:card[0-9]+|renderD[0-9]+)|mali[0-9]+|rga)', path):
                device = device_nodes.setdefault(path, {'vmas':0, 'memory_kb':dict.fromkeys(FIELDS, 0)})
                device['vmas'] += 1
                for field in FIELDS: device['memory_kb'][field] += current['memory'][field]
            identity = ':'.join((current['device'], current['inode'], str(start), str(end), current['path']))
            largest.append({'mapping_id':hashlib.sha256(identity.encode()).hexdigest()[:24],
                'category':category, 'virtual_kib':(end - start) // 1024,
                'memory_kb':dict(current['memory'])})
        if (path.startswith(package+'/') and '/libs/' in path and
                re.fullmatch(r'libjsapi_browser_[A-Za-z0-9_]+\.so', path.rsplit('/',1)[-1])):
            assert current['inode'] != '0', 'Bridge mapping has no backing identity'
            identity = current['device']+':'+current['inode']
            key = hashlib.sha256(identity.encode()).hexdigest()[:16]
            item = objects.setdefault(key, {'deleted':current['path'].endswith(' (deleted)'),
                                            'memory_kb':dict.fromkeys(FIELDS,0),'segments':0})
            item['segments'] += 1
            for field in FIELDS:item['memory_kb'][field] += current['memory'][field]
    for line in raw.splitlines():
        header = HEADER.match(line)
        if header:
            finish();sections += 1
            current = {'device':header[1],'inode':header[2],'path':header[3],'memory':{}}
            if residency:
                start, end = (int(value, 16) for value in line.split()[0].split('-'))
                assert 0 <= start < end and (end - start) % 1024 == 0, 'Invalid mapping span'
                current['span'] = (start, end)
        elif current:
            match = re.fullmatch(r'(Pss|Rss|Private_Clean|Private_Dirty|SwapPss):\s+(\d+) kB',line)
            if match:
                assert match[1] not in current['memory'], 'Duplicate smaps counter'
                current['memory'][match[1]] = int(match[2])
    finish()
    assert sections > 0, 'Missing smaps data is not zero memory'
    result = {'host_memory_kb':totals,'bridge_objects':objects,'smaps_sections':sections,
            'named_bridge_pss_kb':sum(row['memory_kb']['Pss'] for row in objects.values())}
    if residency:
        assert sum(row['vmas'] for row in categories.values()) == sections
        assert all(sum(row['memory_kb'][field] for row in categories.values()) == totals[field] for field in FIELDS)
        largest.sort(key=lambda row:row['memory_kb']['Pss'] + row['memory_kb']['SwapPss'], reverse=True)
        result['residency'] = {'categories':categories, 'largest_mappings':largest[:12], 'device_nodes':device_nodes,
            'limits':['Disjoint pathname classes conserve the same smaps counters, not allocator ownership.',
                'PSS and SwapPss are distinct; RSS and private counters overlap and must not be added.',
                'Unlabeled mappings are not proof of JS, malloc, cached or reclaimable objects.',
                'Device-mapping PSS does not account for all physical DMA-BUF/GPU allocations.',
                'Mapping IDs are opaque; only whitelisted device nodes, not original file paths, addresses or contents, are retained.',
                'smaps is a live, non-atomic observation even when PID/birth remains unchanged.']}
    return result


def sample_host(shell, pid, birth, package, *, residency=False):
    assert pid.isdecimal() and birth.isdecimal()
    began = time.monotonic()
    def check():
        value = shell('cat /proc/'+pid+'/stat').strip()
        fields = value[value.rfind(')')+2:].split()
        assert value.startswith(pid+' (') and fields[19] == birth and fields[0] not in ('T','t','Z'), 'Host exited, paused or changed identity'
    check()
    result = parse_smaps(shell('cat /proc/'+pid+'/smaps'),package,residency=residency)
    listing = shell('ls -1 /proc/'+pid+'/fd 2>&1; printf \'FD_LIST_STATUS:%s\\n\' "$?"').strip().splitlines()
    assert listing and listing[-1] == 'FD_LIST_STATUS:0', 'Unreadable FD directory is not zero descriptors'
    fds = listing[:-1]
    assert fds and all(name.isdecimal() for name in fds) and len(fds) == len(set(fds)), 'Incomplete FD enumeration'
    result['fd_count'] = len(fds)
    check()
    result['sampling_seconds'] = time.monotonic()-began
    return result


def summarize_host_samples(samples):
    assert len(samples) >= 11, 'Need the initial snapshot and ten actual Home exits'
    baseline = set(samples[1]['bridge_objects'])
    assert baseline, 'No actual browser bridge mapping was observed'
    assert all(set(sample['bridge_objects']) == baseline for sample in samples[1:]), 'Bridge backing objects multiplied within one installation'
    return {'initial_bridge_objects':len(samples[0]['bridge_objects']),
            'post_home_bridge_objects':len(baseline),
            'named_bridge_pss_range_kb':[min(s['named_bridge_pss_kb'] for s in samples[1:]),max(s['named_bridge_pss_kb'] for s in samples[1:])],
            'host_pss_range_kb':[min(s['host_memory_kb']['Pss'] for s in samples[1:]),max(s['host_memory_kb']['Pss'] for s in samples[1:])],
            'fd_range':[min(s['fd_count'] for s in samples[1:]),max(s['fd_count'] for s in samples[1:])],
            'limits':['Same installation, not library update/reinstall reclamation.',
                      'Named bridge mappings exclude anonymous heap allocations made by the SDK/bridge.',
                      'Whole MiniApp PSS and FDs include stock apps, audio, networking and framework caches.',
                      'Stable mappings do not certify callback quiescence or safe dlclose.']}

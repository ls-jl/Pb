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
"""Owned-process resource observations, not allocator attribution or leak proof."""
import re
import subprocess
import time
from native_process_sample import sample_processes, stat_identity


def fd_counts(raw):
    descriptors={}
    for line in raw.splitlines():
        if ' -> ' not in line:continue
        before,target=line.split(' -> ',1)
        number=before.split()[-1]
        assert number.isdecimal() and number not in descriptors,'Malformed descriptor listing'
        descriptors[number]=target
    assert descriptors,'Missing descriptor listing is not zero open descriptors'
    def dma_buf(target):
        target=target.removesuffix(' (deleted)')
        return target in ('anon_inode:dmabuf','anon_inode:[dmabuf]','/dmabuf') or target.startswith('/dmabuf:')
    return {'fd_count':len(descriptors),'named_dma_buf_fds':sum(dma_buf(target) for target in descriptors.values())}


def owned_fd_listing(shell,runtime,pid,birth):
    assert pid.isdecimal() and int(pid)>1
    def identity():
        current=stat_identity(shell('cat /proc/'+pid+'/stat'))
        assert current['birth']==birth and current['state'] not in ('T','t','Z'),'Descriptor owner changed'
        assert shell('readlink /proc/'+pid+'/exe').strip()==runtime+'/pen_browser','Foreign descriptor owner'
    for attempt in range(3):
        identity()
        try:
            raw=shell('LC_ALL=C ls -l /proc/'+pid+'/fd')
        except subprocess.CalledProcessError as error:
            output=error.output if isinstance(error.output,str) else ''
            error.pen_fd_observation=dict(pid=pid,birth=birth,attempt=attempt,
                returncode=error.returncode,output=output[:32768],truncated=len(output)>32768)
            errors=[line for line in output.splitlines() if line.startswith(('ls:','/bin/ls:'))]
            churn=error.returncode==1 and errors and all('No such file or directory' in line and
                re.search(re.escape('/proc/'+pid+'/fd/')+r'[0-9]+[\'": ]',line) for line in errors)
            if not churn:raise
            identity()
            if attempt==2:raise
            time.sleep(.02)
            continue
        identity()
        return raw,attempt
    raise AssertionError('No owned descriptor snapshot')


def sample_media_memory(shell,runtime):
    result=sample_processes(shell,runtime)
    gpu=[(pid,row) for pid,row in result['processes'].items() if row['role']=='gpu']
    assert len(gpu)==1,'Need exactly one live owned GPU process'
    pid,process=gpu[0]
    assert shell('readlink /proc/'+pid+'/exe').strip()==runtime+'/pen_browser'
    final=stat_identity(shell('cat /proc/'+pid+'/stat'))
    assert final['birth']==process['birth'] and final['state'] not in ('T','t','Z'),'GPU changed during resource observation'
    result['gpu']={'pid':pid,'birth':process['birth'],'descriptor_census':'not_requested'}
    # A protective test stop, not a production memory policy or successful sample.
    assert result['pss_kb']+result['swap_pss_kb']<=640*1024,'Owned media test exceeded 640MiB PSS plus SwapPss'
    assert result['system']['MemAvailable']>=80*1024,'Insufficient system headroom for continued media testing'
    return result


def sample_media_resources(shell,runtime,fd_reader=None):
    result=sample_media_memory(shell,runtime)
    gpu=result['gpu'];pid,birth=gpu['pid'],gpu['birth']
    if fd_reader:
        from native_fd_snapshot import validate_snapshot
        snapshot=validate_snapshot(fd_reader(pid,birth,runtime+'/pen_browser'),pid,birth)
        descriptors={key:snapshot[key] for key in ('fd_count','named_dma_buf_fds','mpp_fds')}
        retries=snapshot['retries']
        gpu.update(descriptor_method='native-proc-v1',descriptor_duration_ns=snapshot['duration_ns'],descriptor_atomic=False)
    else:
        raw,retries=owned_fd_listing(shell,runtime,pid,birth)
        descriptors=fd_counts(raw)
    final=stat_identity(shell('cat /proc/'+pid+'/stat'))
    assert final['birth']==birth and final['state'] not in ('T','t','Z'),'GPU changed during resource observation'
    gpu.update(descriptor_census='complete',descriptor_snapshot_retries=retries,**descriptors)
    return result


def summarize_media_resources(cycles):
    assert len(cycles)==10,'Require ten actual open/seek/release cycles'
    assert [row['cycle'] for row in cycles]==list(range(1,11))
    released=[row['released'] for row in cycles]
    all_samples=[sample for row in cycles for sample in (row['playing'],row['released'])]
    assert all(row['gpu'].get('descriptor_census')=='complete' for row in all_samples), \
        'Resource lifecycle requires complete descriptor snapshots, not memory-only observations'
    identities={(row['gpu']['pid'],row['gpu']['birth']) for row in all_samples}
    assert len(identities)==1,'GPU restarted during repeated media lifecycle'
    assert all(row['playing']['gpu']['named_dma_buf_fds']>row['released']['gpu']['named_dma_buf_fds'] for row in cycles), 'No observable DMA-BUF lease increase during playback; do not certify zero or unknown buffers'
    for role in ('browser','renderer','weston','supervisor'):
        identities_by_sample=[{(pid,process['birth']) for pid,process in row['processes'].items()
            if process['role']==role} for row in all_samples]
        assert identities_by_sample[0] and all(value==identities_by_sample[0] for value in identities_by_sample),role+' restarted during repeated media lifecycle'
    # Warm-up is explicit and fixed in advance; never select a favorable baseline
    # after seeing the measurements. Counts may fluctuate with compositor leases.
    warm=released[2:]
    base=warm[0]
    fd_growth=max(row['gpu']['fd_count'] for row in warm)-base['gpu']['fd_count']
    dma_growth=max(row['gpu']['named_dma_buf_fds'] for row in warm)-base['gpu']['named_dma_buf_fds']
    memory=lambda row:row['pss_kb']+row['swap_pss_kb']
    memory_growth=max(memory(row) for row in warm)-memory(base)
    assert fd_growth<=8,'Released-phase GPU FD growth exceeds eight-descriptor tolerance'
    assert dma_growth<=4,'Released-phase named DMA-BUF FD growth exceeds four-descriptor tolerance'
    assert memory_growth<=32*1024,'Released-phase owned PSS plus SwapPss grows over 32MiB after warm-up'
    return {'cycles':10,'gpu_identity':list(next(iter(identities))),
        'released_gpu_fd_range':[min(row['gpu']['fd_count'] for row in warm),max(row['gpu']['fd_count'] for row in warm)],
        'released_named_dma_buf_fd_range':[min(row['gpu']['named_dma_buf_fds'] for row in warm),max(row['gpu']['named_dma_buf_fds'] for row in warm)],
        'released_pss_swap_pss_range_kb':[min(memory(row) for row in warm),max(memory(row) for row in warm)],
        'growth':{'gpu_fds':fd_growth,'named_dma_buf_fds':dma_growth,'pss_swap_pss_kb':memory_growth},
        'limits':['Named DMA-BUF FDs are descriptors, not unique allocations or all driver memory.',
            'PSS plus SwapPss is process residency accounting, not allocator ownership.',
            'A bounded plateau does not prove absence of all leaks or prolonged-session stability.'],
        'verified':True}

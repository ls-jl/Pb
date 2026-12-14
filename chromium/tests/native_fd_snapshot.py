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
"""Complete, non-atomic FD scans of an explicitly identified owned process."""
import json
import hashlib
from pathlib import Path
import shlex
import subprocess


def _read_snapshot(shell, probe, pid, birth, executable, details=False):
    pid, birth = str(pid), str(birth)
    assert pid.isdecimal() and int(pid) > 1 and birth.isdecimal() and int(birth) > 0
    assert probe.startswith('/userdisk/pen-') and executable.startswith('/userdisk/'), 'Explicit owned probe/bundle required'
    command = (probe, pid, birth, executable) + (('--dma-objects',) if details else ())
    def object_hook(pairs):
        result = {}
        for key, value in pairs:
            assert key not in result, 'Duplicate FD snapshot field'
            result[key] = value
        return result
    try:
        raw = shell('/bin/timeout -s KILL 3 ' + ' '.join(shlex.quote(value) for value in command))
    except subprocess.CalledProcessError as error:
        record=dict(pid=pid,birth=birth,returncode=error.returncode,native_detail=None,all_entries_required=True)
        lines=(error.output or '').splitlines() if isinstance(error.output,str) else []
        candidates=[line for line in lines if line.startswith('{"kind":"proc-fd-snapshot-error"')]
        if len(candidates)==1 and len(candidates[0])<=1024:
            try:
                detail=json.loads(candidates[0],object_pairs_hook=object_hook)
                assert set(detail)=={'kind','version','pid','birth','complete','errno','phase','attempts','owner_checked'}
                assert detail['kind']=='proc-fd-snapshot-error' and type(detail['version']) is int and detail['version']==1
                assert type(detail['pid']) is int and detail['pid']==int(pid) and detail['birth']==birth
                assert detail['complete'] is False and type(detail['errno']) is int and 0<detail['errno']<=4095
                assert detail['phase'] in ('arguments','clock','process_open','identity_before','identity_after',
                                           'scan','scan_consistency','budget','retry_wait','process_close')
                assert type(detail['attempts']) is int and 0<=detail['attempts']<=3 and type(detail['owner_checked']) is bool
                record['native_detail']=detail
            except (ValueError,AssertionError,TypeError):record['malformed_native_detail']=True
        error.pen_fd_observation=record
        raise
    value = json.loads(raw, object_pairs_hook=object_hook)
    return validate_dma_snapshot(value,pid,birth) if details else validate_snapshot(value,pid,birth)


def snapshot_fds(shell, probe, pid, birth, executable):
    return _read_snapshot(shell,probe,pid,birth,executable)


def snapshot_dma_objects(shell, probe, pid, birth, executable):
    return _read_snapshot(shell,probe,pid,birth,executable,True)


def validate_dma_snapshot(value,pid,birth):
    extras={'consistent_passes','dma_objects'}
    assert type(value.get('version')) is int and value['version']==2
    base={key:item for key,item in value.items() if key not in extras}
    base['version']=1
    validate_snapshot(base,pid,birth)
    assert extras<=value.keys() and type(value['consistent_passes']) is int and value['consistent_passes']==2
    rows=value['dma_objects'];assert isinstance(rows,list) and len(rows)==value['named_dma_buf_fds']<=512
    previous=-1;objects={}
    for row in rows:
        assert set(row)=={'fd','device','inode','bytes'}
        assert type(row['fd']) is int and previous<row['fd']<=2147483647
        previous=row['fd']
        assert all(type(row[field]) is str and row[field].isdecimal() and str(int(row[field]))==row[field]
            and int(row[field])<=18446744073709551615 for field in ('device','inode'))
        assert int(row['inode'])>0 and type(row['bytes']) is int and 0<row['bytes']<=9223372036854775807
        key=(row['device'],row['inode'])
        assert key not in objects or objects[key]==row['bytes'],'Aliased DMA-BUF size changed'
        objects[key]=row['bytes']
    return value


def dma_object_summary(value):
    validate_dma_snapshot(value,value['pid'],value['birth'])
    objects={(row['device'],row['inode']):row['bytes'] for row in value['dma_objects']}
    return dict(named_descriptors=len(value['dma_objects']),unique_objects=len(objects),
        descriptor_aliases=len(value['dma_objects'])-len(objects),unique_logical_bytes=sum(objects.values()),
        limits=['Only recognized named DMA-BUF descriptors, not all GPU memory.',
            'Two matching passes are non-atomic; identities are snapshot-bounded.',
            'Exported logical length is not unique physical RAM or allocator ownership.'])


def validate_snapshot(value,pid,birth):
    assert set(value) == {'version','pid','birth','complete','atomic','fd_count','named_dma_buf_fds','mpp_fds','retries','duration_ns'}
    assert type(value['version']) is int and value['version'] == 1
    assert type(value['pid']) is int and value['pid'] == int(pid) and value['birth'] == str(birth)
    assert value['complete'] is True and value['atomic'] is False
    for name in ('fd_count','named_dma_buf_fds','mpp_fds','retries','duration_ns'):
        assert type(value[name]) is int, 'Non-integer FD snapshot counter'
    assert 0 < value['fd_count'] <= 8192 and 0 <= value['named_dma_buf_fds'] <= value['fd_count']
    assert 0 <= value['mpp_fds'] <= value['fd_count'] and 0 <= value['retries'] <= 2
    assert 0 < value['duration_ns'] < 250000000
    return value


def build_probe(project,output):
    source=Path(project)/'tools/diagnostics/pen_proc_fd_snapshot.c'
    binary=Path(output)/'proc-fds'
    assert not binary.exists() and not binary.is_symlink()
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    command=['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
        '-fuse-ld=lld-18','-std=c11','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(binary)]
    subprocess.run(command,check=True,timeout=60)
    subprocess.run(['node',str(Path(project)/'scripts/verify_elf_abi.mjs'),str(binary)],check=True,timeout=30)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==digest,'FD probe source changed during compilation'
    return binary,dict(source_sha256=digest,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
        adapter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),command=command,
        mutates_peer=False,stops_peer=False,atomic_snapshot=False,all_entries_required=True,
        external_deadline_seconds=3)

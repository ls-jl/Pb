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
"""Read-only Orange/Y02 proof for nested production GPU/allocator ownership."""
import base64
import configparser
import hashlib
import re

from native_stock_gpu_guard import NativeStockGpuGuard
from system_heap_inputs import pins,verify_manifest

MODULE='/sys/module/pen_system_heap'
NODE='/dev/dma_heap/system'
MISC='/sys/class/misc/pen-system-heap'
IDENTITY=('boot','session','generation','pid','birth','trial')


class NativeSystemHeapGuard:
    def __init__(self,shell,serial,policy,work,manifest):
        assert serial in ('MEB0400008900794','MEA2300009007113'),'Allocator observation requires a measured stock-owner device'
        assert verify_manifest(manifest),'Missing current-source allocator descriptor'
        self.pin=pins();self.shell=shell;self.work=work
        self.core=NativeStockGpuGuard(shell,serial,policy,work)
        self.before=self.snapshot()
        assert not any(self.before.values()),'Preserve foreign allocator resources'
        self._active=None;self._terminal=None
        self.heap=dict(before=self.before,active=[],terminal=None,after=None)
        self.receipt=self.core.receipt;self.receipt['system_heap']=self.heap

    def snapshot(self):
        return {name:self.shell('if test -e '+path+'; then stat -Lc %d:%i '+path+'; fi')
            for name,path in (('module',MODULE),('parent','/dev/dma_heap'),('node',NODE),('misc',MISC))}

    def journal(self):
        parsed=configparser.ConfigParser(interpolation=None,strict=True)
        parsed.read_string(self.core.private('gpu-heap-state'))
        assert parsed.sections()==['owner'],'Invalid allocator journal sections'
        row=dict(parsed['owner'])
        assert set(row)==set(IDENTITY)|{'version','phase','operation','borrowed','uncertain','reason','module0'},'Invalid allocator journal keys'
        assert row['version']=='1' and row['borrowed']=='0' and row['uncertain']=='0' and row['operation']=='-1','Uncertain allocator ownership'
        return row

    def verify_active(self,session,mode):
        self.core.verify_active(session,mode)
        gpu=self.core.owned_active();state=self.journal()
        assert state['phase']=='ready' and all(state[k]==gpu[k] for k in IDENTITY),'Allocator/GPU owner identity mismatch'
        parts=state['module0'].split(':')
        assert len(parts)==4 and parts[0]==self.pin['sha256'] and parts[3]==self.pin['note_sha256'],'Unverified allocator cohort'
        assert all(re.fullmatch('[0-9]+',v) and int(v)>0 for v in parts[1:3]),'Malformed allocator inode'
        assert self.shell('stat -c %d:%i '+MODULE)==':'.join(parts[1:3]),'Allocator module identity changed'
        raw=base64.b64decode(''.join(self.shell('base64 '+MODULE+'/notes/.note.gnu.build-id').split()),validate=True)
        assert hashlib.sha256(raw).hexdigest()==self.pin['note_sha256'],'Allocator build note changed'
        assert self.shell('if test -c '+NODE+'; then stat -c %d:%i '+NODE+'; fi'),'Missing real allocator device'
        node=self.shell('stat -c %d:%i '+NODE)
        fd=self.shell('for f in /proc/'+state['pid']+'/fd/*; do if test "$(readlink "$f")" = '+NODE+
            '; then stat -Lc %d:%i "$f"; fi; done')
        assert fd==node,'Missing or ambiguous allocator FD lease'
        counters={name:self.shell('cat '+MODULE+suffix) for name,suffix in
            (('references','/refcnt'),('bytes','/parameters/allocated_bytes'))}
        assert all(re.fullmatch('[0-9]+',value) for value in counters.values()),'Unreadable allocator counters'
        assert int(counters['references'])>=1 and int(counters['bytes'])<=128*1024**2,'Invalid allocator charge or lease'
        self._active=dict(state);self._terminal=None
        self.heap['active'].append(dict(journal=dict(state),counters=counters,node=node))
        self.heap['terminal']=None

    def terminal(self):
        assert self._active is not None,'No verified allocator owner'
        row=self.journal()
        assert row['phase']=='complete' and row['module0']==self.pin['sha256'],'Allocator retained or cohort changed'
        assert all(row[k]==self._active[k] for k in IDENTITY),'Stale allocator terminal identity'
        return row

    def capture_terminal(self):
        self._terminal=None;self.heap['terminal']=None
        self.core.capture_terminal()
        after=self.snapshot();self.heap['after']=after
        assert after==self.before,'Owned allocator resources remain'
        self._terminal=self.terminal();self.heap['terminal']=dict(self._terminal)

    def verify_after(self):
        complete=False
        try:
            self.core.verify_after()
            self.receipt['owner_returned']=False
            after=self.snapshot();self.heap['after']=after
            assert after==self.before,'Allocator resource identity not restored'
            assert self._active is None or self._terminal is not None,'Missing allocator terminal proof'
            if self._terminal is not None:assert self.terminal()==self._terminal,'Allocator terminal changed after cleanup'
            complete=True
            return self.receipt
        finally:self.receipt['owner_returned']=complete

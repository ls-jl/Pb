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
"""Real observer at read-only shell/GPU-proof boundaries; no device access."""
import base64
import hashlib
import unittest
from unittest.mock import Mock,patch

import native_system_heap_guard as observer


class HeapGuardTests(unittest.TestCase):
    def setUp(self):
        self.pin=dict(sha256='1'*64,note_sha256=hashlib.sha256(b'heap-note').hexdigest())
        self.state=dict(version='1',boot='boot',session='a'*32,generation='1',pid='1234',birth='99',trial='b'*16,
            phase='ready',operation='-1',borrowed='0',uncertain='0',reason='heap-ready',
            module0=':'.join((self.pin['sha256'],'10','20',self.pin['note_sha256'])))
        self.core=Mock();self.core.receipt={};self.core.owned_active.return_value=dict(self.state)
        self.enterContext(patch.object(observer,'NativeStockGpuGuard',return_value=self.core))
        self.admission=self.enterContext(patch.object(observer,'verify_manifest',return_value=True))
        self.enterContext(patch.object(observer,'pins',return_value=dict(self.pin)))
        self.present={};self.refs='3';self.bytes='8192';self.fd='10:30';self.node='10:30'
        self.note=base64.b64encode(b'heap-note').decode()
        self.core.private.side_effect=lambda name:'[owner]\n'+''.join(k+'='+v+'\n' for k,v in self.state.items())

    def shell(self,command):
        if command.startswith('if test -e '):
            return self.present.get(command.split()[3].rstrip(';'),'')
        if command=='stat -c %d:%i '+observer.MODULE:return '10:20'
        if command=='base64 '+observer.MODULE+'/notes/.note.gnu.build-id':return self.note
        if command.startswith('if test -c '):return self.node
        if command=='stat -c %d:%i '+observer.NODE:return self.node
        if command.startswith('for f in /proc/1234/fd/'):return self.fd
        if command=='cat '+observer.MODULE+'/refcnt':return self.refs
        if command=='cat '+observer.MODULE+'/parameters/allocated_bytes':return self.bytes
        raise AssertionError('Unexpected IO: '+command)

    def guard(self):return observer.NativeSystemHeapGuard(self.shell,'MEA2300009007113','stock-owned-development-v1','/work',{'fixture':True})

    def test_valid_lifecycle_keeps_existing_gpu_proof_and_checks_heap_terminal(self):
        guard=self.guard();guard.verify_active('a'*32,'native')
        self.core.verify_active.assert_called_once_with('a'*32,'native')
        self.admission.assert_called_once_with({'fixture':True})
        self.state.update(phase='complete',module0=self.pin['sha256'])
        guard.capture_terminal();self.assertIs(guard.verify_after(),self.core.receipt)
        self.assertTrue(guard.receipt['owner_returned'])
        self.core.capture_terminal.assert_called_once();self.core.verify_after.assert_called_once()
        self.assertEqual(guard.heap['terminal']['module0'],self.pin['sha256'])

    def test_orange_uses_the_same_nested_owner_and_does_not_admit_y07(self):
        guard=observer.NativeSystemHeapGuard(self.shell,'MEB0400008900794',
            'stock-owned-development-v1','/work',{'fixture':True})
        guard.verify_active('a'*32,'native')
        self.core.verify_active.assert_called_once_with('a'*32,'native')
        with self.assertRaises(AssertionError):
            observer.NativeSystemHeapGuard(self.shell,'7G12000010905426',
                'stock-owned-development-v1','/work',{'fixture':True})

    def test_wrong_device_unadmitted_manifest_and_foreign_resources_are_rejected(self):
        with self.assertRaises(AssertionError):observer.NativeSystemHeapGuard(self.shell,'other','stock-owned-development-v1','/work',{})
        self.admission.return_value=False
        with self.assertRaises(AssertionError):self.guard()
        self.admission.return_value=True
        for path in (observer.MODULE,'/dev/dma_heap',observer.NODE,observer.MISC):
            self.present={path:'10:99'}
            with self.subTest(path=path),self.assertRaises(AssertionError):self.guard()
        self.present={}

    def test_stale_identity_and_unknown_or_unpinned_allocator_cannot_be_active(self):
        original=dict(self.state)
        for key,value in dict(session='b'*32,generation='2',pid='4321',birth='100',trial='c'*16,boot='other',
                phase='retained',borrowed='1',uncertain='1',operation='0',module0='foreign',extra='unknown').items():
            self.state=dict(original,**{key:value})
            with self.subTest(key=key),self.assertRaises(AssertionError):self.guard().verify_active('a'*32,'native')
        self.state=original
        for refs,charge,fd,node,note in (
            ('0','0','10:30','10:30',self.note),('bad','0','10:30','10:30',self.note),
            ('1',str(128*1024**2+1),'10:30','10:30',self.note),('1','0','','10:30',self.note),
            ('1','0','10:31','10:30',self.note),('1','0','10:30','',self.note),
            ('1','0','10:30','10:30',base64.b64encode(b'changed').decode())):
            self.refs,self.bytes,self.fd,self.node,self.note=refs,charge,fd,node,note
            with self.subTest(refs=refs,charge=charge,fd=fd),self.assertRaises(AssertionError):self.guard().verify_active('a'*32,'native')

    def test_busy_resource_or_wrong_terminal_never_confirms_cleanup(self):
        original=dict(self.state)
        for key,value in dict(phase='retained',module0='still:owned',session='b'*32,trial='c'*16,uncertain='1').items():
            self.state=dict(original);guard=self.guard();guard.verify_active('a'*32,'native')
            self.state.update(phase='complete',module0=self.pin['sha256']);self.state[key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):guard.capture_terminal()
        self.state=dict(original);guard=self.guard();guard.verify_active('a'*32,'native')
        self.state.update(phase='complete',module0=self.pin['sha256']);self.present={observer.MODULE:'10:20'}
        with self.assertRaises(AssertionError):guard.capture_terminal()
        self.present={}
        with self.assertRaises(AssertionError):guard.verify_after()
        self.assertFalse(guard.receipt['owner_returned'])


if __name__=='__main__':unittest.main()

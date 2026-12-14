# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import importlib.util
from pathlib import Path
import tempfile
import unittest

SOURCE=Path(__file__).resolve().parents[2]/'tools/diagnostics/verify_framework_y02.py'
spec=importlib.util.spec_from_file_location('verify_framework_y02',SOURCE)
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


class FirmwareAudit(unittest.TestCase):
    def test_only_identical_readonly_string_readdressing_is_allowed(self):
        # ADRP X1,0x889000; ADD X1,X1,#0x100, then #0x110. No vendor bytes.
        address=0x889000
        adrp=(0x90000001).to_bytes(4,'little')
        add=lambda immediate:(0x91000021|(immediate<<10)).to_bytes(4,'little')
        old=adrp+add(0x100);new=adrp+add(0x110);calls=[]
        def read(address,size,ro):
            calls.append((address,size,ro));return b'fixture\0'+bytes(504)
        result=audit.verify_changes(old,new,address,read,read,(4,))
        self.assertEqual(len(result),1)
        self.assertEqual(calls,[(address+0x100,512,True),(address+0x110,512,True)])
        for bad in (adrp+add(0x120),adrp+(0xd503201f).to_bytes(4,'little'),
                    adrp+(0x91044042).to_bytes(4,'little'),bytes(4)+add(0x110)):
            with self.assertRaises(AssertionError):audit.verify_changes(old,bad,address,read,read,(4,))
        with self.assertRaises(AssertionError):audit.verify_changes(old,new,address,read,read,())
        for constant in (b'',b'different',b'x'*512):
            with self.assertRaises(AssertionError):
                audit.verify_changes(old,new,address,read,lambda *_:constant,(4,))

    def test_unpinned_or_linked_firmware_stops_before_elf_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'unknown';p.write_bytes(b'not firmware')
            with self.assertRaisesRegex(AssertionError,'Unpinned'):audit.Image(p,audit.Y02_SHA)
            link=Path(directory)/'link';link.symlink_to(p)
            with self.assertRaisesRegex(AssertionError,'regular'):audit.Image(link,audit.Y02_SHA)

    def test_metadata_cannot_hide_duplicate_first_runtime_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'metadata.h'
            row='{"fixture",0x10,0x20,0x4,UINT64_C(0x30)}'
            p.write_text(row)
            self.assertEqual(audit.metadata(p,1),{'fixture':(16,32,4,48)})
            for value in ('',row+row,row+row.replace('0x30','0x31')):
                p.write_text(value)
                with self.assertRaises(AssertionError):audit.metadata(p,1)


if __name__=='__main__':unittest.main()

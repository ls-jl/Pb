# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded production instruction decoder; fixtures do not prove native ABI."""
import hashlib
from pathlib import Path
import struct
import sys
import unittest

SCRIPTS=Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0,str(SCRIPTS))
import inspect_stock_sync_abi as reader
import compile_g17_sync_layout as compiler


def fixture():
    names=('__mutex_init','init_timer_key','dev_pm_qos_add_request',
        '__dev_pm_qos_add_request','freq_qos_add_request','kstrtouint_from_user',
        'kstrtoull_from_user','__stack_chk_fail')
    offsets={name:i*256 for i,name in enumerate(names)};image=bytearray(256*len(names))
    def put(name,at,value):struct.pack_into('<I',image,offsets[name]+at,value)
    for at,value in enumerate((0xf900001f,0x91004001,0xf9000801,
        0xb900081f,0xb9000c1f,0xf9000c01,0xd65f03c0)):
        put('__mutex_init',at*4,value)
    for at,value in ((4,0xaa0003e3),(12,0xf900041f),(16,0xf9000c01),(56,0xb9002062)):
        put('init_timer_key',at,value)
    for at,value in ((24,0xaa0003f4),(36,0xaa0103f5),(40,0x2a0203f6),
        (48,0x2a0303f7),(56,0x2a1703e3),(60,0x2a1603e2),(64,0xaa1503e1),(68,0xaa1403e0)):
        put('dev_pm_qos_add_request',at,value)
    delta=(offsets['__dev_pm_qos_add_request']-offsets['dev_pm_qos_add_request']-72)//4
    put('dev_pm_qos_add_request',72,0x94000000|(delta&0x3ffffff))
    for at,value in ((24,0xaa0003f4),(28,0xaa0103f3),(36,0x2a0203f5),
        (60,0xf9402260),(68,0xf9410280),(84,0xb9000275),(88,0xf9002274),(112,0x91002261)):
        put('__dev_pm_qos_add_request',at,value)
    for at,value in ((4,0xaa0003e4),(28,0xaa0103f3),(36,0xf9401820),
        (52,0x2a0203e1),(56,0xb9000261),(60,0xf9001a64)):
        put('freq_qos_add_request',at,value)
    for protected in ('kstrtouint_from_user','kstrtoull_from_user'):
        for at,value in ((32,0xd5384102),(40,0xf941e043),(44,0xf9002fe3),
            (96,0xd5384101),(100,0xf9402fe2),(104,0xf941e023),(108,0xeb030042)):
            put(protected,at,value)
        delta=(offsets['__stack_chk_fail']-offsets[protected]-120)//4
        put(protected,120,0x94000000|(delta&0x3ffffff))
    return image,offsets


class SyncAbiTests(unittest.TestCase):
    def decode(self,image,offsets):
        return reader.analyze_layout(image,offsets,allowed_images={hashlib.sha256(image).hexdigest()})

    def test_selected_fields_are_observed_not_whole_sizes(self):
        report=self.decode(*fixture());fields=report['observed_layout']
        self.assertEqual(set(fields),set(reader.FIELDS))
        self.assertEqual(fields['dev_pm_qos_request.dev'],64)
        self.assertEqual(fields['device.power_qos'],512)
        self.assertEqual(fields['mutex.osq'],12)
        self.assertEqual(fields['timer_list.flags'],32)
        self.assertEqual(fields['task_struct.stack_canary'],960)
        self.assertFalse(report['stock_structure_sizes_proven'])
        self.assertFalse(report['full_kernel_abi_accepted'])
        self.assertFalse(report['driver_loading_allowed'])

    def test_wrong_opcode_register_dataflow_or_branch_is_rejected(self):
        for name,at,value in (
            ('__mutex_init',0,0xd503201f),('__mutex_init',4,0x91004002),
            ('__mutex_init',20,0xf9001001),('__mutex_init',24,0xd503201f),
            ('init_timer_key',4,0xaa0003e4),('init_timer_key',56,0xb9002082),
            ('dev_pm_qos_add_request',24,0xaa0003f5),
            ('dev_pm_qos_add_request',72,0x94000001),
            ('dev_pm_qos_add_request',72,0x1400002e),
            ('__dev_pm_qos_add_request',88,0xf9002674),
            ('freq_qos_add_request',28,0xaa0103f4),
            ('freq_qos_add_request',60,0xf9001e64),
            ('kstrtouint_from_user',32,0xd5384103),
            ('kstrtoull_from_user',104,0xf941e423),
            ('kstrtouint_from_user',120,0x94000001)):
            image,offsets=fixture();struct.pack_into('<I',image,offsets[name]+at,value)
            with self.subTest(name=name,at=at),self.assertRaises(ValueError):self.decode(image,offsets)

    def test_unknown_truncated_unaligned_inputs_fail(self):
        image,offsets=fixture()
        with self.assertRaises(ValueError):reader.analyze_layout(image,offsets)
        for bad in (-1,len(image)-4,3):
            with self.subTest(offset=bad),self.assertRaises(ValueError):
                self.decode(image,dict(offsets,__mutex_init=bad))

    def test_backward_internal_branch_is_decoded(self):
        image,offsets=fixture()
        first=offsets['dev_pm_qos_add_request'];second=offsets['__dev_pm_qos_add_request']
        image[first:first+256],image[second:second+256]=image[second:second+256],image[first:first+256]
        offsets['dev_pm_qos_add_request'],offsets['__dev_pm_qos_add_request']=second,first
        delta=(first-second-72)//4
        struct.pack_into('<I',image,second+72,0x94000000|(delta&0x3ffffff))
        self.assertEqual(self.decode(image,offsets)['observed_layout']['device.power_qos'],512)

    def test_compile_flags_remove_original_outputs(self):
        text='cmd_/tmp/mali_kbase_jm_hw.o := /gcc -Wp,-MMD,/old/file.d -D__KERNEL__ -c -o /old/mali_kbase_jm_hw.o /old/mali_kbase_jm_hw.c'
        self.assertEqual(compiler.flags_from_command(text),['/gcc','-D__KERNEL__'])
        for bad in ('not a command',text.replace('-c -o','-E -o'),
            text.replace('-D__KERNEL__','-MF /old/deps'),text.replace('-D__KERNEL__',';')):
            with self.subTest(text=bad),self.assertRaises(ValueError):compiler.flags_from_command(bad)

    def test_actual_guard_flags_must_match_header_and_stock_offset(self):
        fields={'task_struct.stack_canary':960}
        argv=['/gcc','-mstack-protector-guard=sysreg','-mstack-protector-guard-reg=sp_el0',
            '-mstack-protector-guard-offset=960']
        reader.validate_stack_guard(fields,argv)
        for bad in (argv[:-1],argv+[argv[-1]],argv[:-1]+['-mstack-protector-guard-offset=968'],
            [arg.replace('sp_el0','tpidr_el1')for arg in argv]):
            with self.subTest(argv=bad),self.assertRaises(ValueError):reader.validate_stack_guard(fields,bad)


if __name__=='__main__':unittest.main()

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Test the actual bounded ARM64 ABI decoder; synthetic words are not native acceptance."""
import copy
import hashlib
import importlib.util
from pathlib import Path
import struct
import unittest
from unittest import mock

ENTRY = Path(__file__).resolve().parents[1]/'scripts/inspect_stock_platform_abi.py'
SPEC = importlib.util.spec_from_file_location('platform_abi_reader', ENTRY)
READER = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(READER)


def fixture():
    names = ('platform_match', 'platform_device_alloc', 'platform_get_resource', 'dev_bus_name',
             'dev_driver_string', '__device_driver_lock', 'device_match_of_node', 'device_driver_attach',
             'kobject_get', 'kobject_uevent_env')
    offsets = {name: 4096*i for i,name in enumerate(names)}
    image = bytearray(4096*len(names))
    def put(name, at, word): struct.pack_into('<I', image, offsets[name]+at, word)
    def load(name, at, value, rt, rn): put(name, at, 0xf9400000 | (value//8)<<10 | rn<<5 | rt)
    def add(name, at, value, rd, rn, sub=False):
        put(name, at, (0xd1000000 if sub else 0x91000000) | value<<10 | rn<<5 | rd)
    add('platform_match',12,16,23,0,True); load('platform_match',32,808,0,23)
    add('platform_device_alloc',28,825,0,0); add('platform_device_alloc',68,16,0,19)
    add('platform_device_alloc',136,760,0,19)
    load('platform_device_alloc',104,600,0,19); load('platform_device_alloc',120,592,0,19)
    put('platform_get_resource',36,0x8b041860); load('platform_get_resource',40,24,3,0)
    load('dev_bus_name',0,96,1,0); load('dev_driver_string',0,104,1,0)
    add('__device_driver_lock',40,128,0,19); load('device_match_of_node',0,648,0,0)
    load('device_driver_attach',24,64,1,1); add('kobject_get',20,56,0,0)
    put('kobject_uevent_env',1432,0x3940f280); put('kobject_uevent_env',1436,0x37200120)
    return image,offsets


class PlatformAbiTests(unittest.TestCase):
    def decode(self, image, offsets):
        return READER.analyze_layout(image, offsets, allowed_images={hashlib.sha256(image).hexdigest()})

    def test_actual_decoder_derives_fields_and_suppression(self):
        image,offsets=fixture();r=self.decode(image,offsets)
        self.assertEqual(r['critical_layout']['platform_device.driver_override'],808)
        self.assertEqual(r['critical_layout']['device.sizeof'],744)
        self.assertEqual(r['critical_layout']['device.dma_mask'],576)
        self.assertEqual(r['uevent'],dict(byte_offset=60,mask=16))
        self.assertFalse(r['full_kernel_abi_accepted'])

    def test_wrong_opcode_register_container_and_flag_are_rejected(self):
        for name,relative,word in (('platform_match',32,0xd503201f),
                                   ('platform_match',32,0xf94196c0),
                                   ('platform_device_alloc',68,0x91008260),
                                   ('kobject_uevent_env',1436,0x37180120)):
            with self.subTest(name=name,word=word):
                image,offsets=fixture();struct.pack_into('<I',image,offsets[name]+relative,word)
                with self.assertRaises(ValueError):self.decode(image,offsets)

    def test_unknown_image_and_truncated_instruction_are_rejected(self):
        image,offsets=fixture()
        with self.assertRaises(ValueError):READER.analyze_layout(image,offsets)
        offsets['platform_match']=len(image)
        with self.assertRaises(ValueError):self.decode(image,offsets)

    def test_module_witness_kernel_binding_and_stale_evidence(self):
        image,offsets=fixture();r=self.decode(image,offsets)
        r.update(stock_boot_sha256='1'*64,kernel_version='Linux version 5.10.160 fixture')
        module={'platform_layout':r['critical_layout']};exports={'image_sha256':r['image_sha256']}
        with mock.patch.object(READER,'KNOWN_IMAGES',{r['image_sha256']}):
            READER.validate_platform_abi(module,r,exports)
            for changed in ({'analyzer_sha256':'0'*64},{'code_checks':[]},
                            {'stock_boot_sha256':'not-a-hash'},{'uevent':{'byte_offset':61,'mask':16}}):
                with self.subTest(change=changed),self.assertRaises(ValueError):
                    READER.validate_platform_abi(module,dict(r,**changed),exports)
            bad=copy.deepcopy(module);bad['platform_layout']['device.bus']+=8
            with self.assertRaises(ValueError):READER.validate_platform_abi(bad,r,exports)
            with self.assertRaises(ValueError):READER.validate_platform_abi(module,r,{'image_sha256':'0'*64})


if __name__=='__main__': unittest.main()

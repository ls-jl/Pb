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
"""Actual loader refusal plus capability/source bindings; no GPU acceptance."""
import copy
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import visibility_gpu_policy as policy

PROJECT=Path(__file__).resolve().parents[2]


class GpuPolicyTests(unittest.TestCase):
    def fixture(self,root):
        module=root/policy.MODULE;module.parent.mkdir();module.write_bytes(b'fixture, not an ELF');module.chmod(0o644)
        (root/'visibility-gpu').write_text('gpu-v1\n');(root/'visibility-gpu').chmod(0o644)
        inputs={'chromium/platform/'+name:'a'*64 for name in policy.PEERS}
        sdk='/sdk';project='/fixture'
        command=['clang-18','--target=aarch64-linux-gnu','--sysroot='+sdk,'-fuse-ld=lld-18',
            '-std=c11','-O2','-fPIC','-shared','-Wall','-Wextra','-Werror','-Wl,--no-undefined',
            '-I'+sdk+'/usr/include/libdrm',project+'/chromium/platform/pen-alpha-gpu.c',
            project+'/chromium/platform/pen-alpha-context.c','-lEGL','-lGLESv2','-o','/stage/pen-gpu-reader.so']
        info=dict(version=policy.VERSION,sha256=policy.digest(module),compile_command=command,
            dependency_inputs={project+'/'+name:value for name,value in inputs.items()})
        return dict(visibility_gpu=policy.VERSION,engine='pen_browser',distribution_variant='gpu-private',
            platform=dict(available='cooperative',build=dict(inputs=inputs,gpu_reader=info)))

    def test_capability_and_code_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);policy.verify_runtime(root,{})
            m=self.fixture(root);policy.verify_runtime(root,m)
            for key,value in [('visibility_gpu',None),('visibility_gpu','wrong'),('visibility_reader','alpha-v2'),
                ('visibility_transfer','worker-v1'),('engine','content_shell'),('distribution_variant','cpu-clean')]:
                with self.subTest(key=key),self.assertRaises(AssertionError):policy.verify_runtime(root,{**m,key:value})
            for name in policy.PEERS:
                bad=copy.deepcopy(m);bad['platform']['build']['inputs'].pop('chromium/platform/'+name)
                with self.subTest(name=name),self.assertRaises(AssertionError):policy.verify_runtime(root,bad)
            for name in policy.PEERS[2:]:
                bad=copy.deepcopy(m);bad['platform']['build']['inputs']['chromium/platform/'+name]='b'*64
                with self.subTest(name=name),self.assertRaises(AssertionError):policy.verify_runtime(root,bad)
            for arg in ['-DUNBOUND=1','-include','--target=arm-linux-gnueabihf']:
                bad=copy.deepcopy(m);bad['platform']['build']['gpu_reader']['compile_command'].insert(1,arg)
                with self.assertRaises(AssertionError):policy.verify_runtime(root,bad)
            for member in ('visibility-gpu',policy.MODULE):
                path=root/member;path.chmod(0o666)
                with self.assertRaises(AssertionError):policy.verify_runtime(root,m)
                path.chmod(0o644)
            (root/policy.MODULE).write_bytes(b'changed')
            with self.assertRaises(AssertionError):policy.verify_runtime(root,m)

    def test_real_dlopen_refuses_symlinks_modes_and_abi(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'libexec').mkdir()
            options=['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined']
            loader=root/'loader'
            subprocess.run([*options,'-fno-pie','-no-pie',str(PROJECT/'chromium/tests/gpu_loader_test.c'),'-ldl','-o',str(loader)],check=True)
            for abi in (0,1):
                subprocess.run([*options,'-fPIC','-shared','-DPEN_GPU_FIXTURE_ABI='+str(abi),
                    str(PROJECT/'chromium/tests/gpu_loader_module.c'),'-o',str(root/('module'+str(abi)+'.so'))],check=True)
            env={**os.environ,'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'}
            def check(accepted):subprocess.run([str(loader),str(root),'1' if accepted else '0'],env=env,check=True,timeout=10)
            check(False)
            target=root/policy.MODULE
            shutil.copy2(root/'module0.so',target);check(False)
            shutil.copy2(root/'module1.so',target);target.chmod(0o644);check(True)
            target.chmod(0o666);check(False);target.unlink()
            target.symlink_to(root/'module1.so');check(False)


if __name__=='__main__':unittest.main()

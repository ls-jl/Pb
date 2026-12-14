# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run the actual encoder loader ABI gate under ASan/UBSan, without dlopen or MPP."""
import os
import ast
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
import sys
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'chromium'))
from encoder_inputs import ENCODER_SONAME,verify_encoder_soname


class EncoderAbiTests(unittest.TestCase):
    def test_actual_cmake_and_assembly_copy_agree_on_soname_two(self):
        with tempfile.TemporaryDirectory(prefix='mpp-encoder-packaging-') as temporary:
            root=Path(temporary);prefix=root/'mpp';headers=prefix/'include/rockchip';headers.mkdir(parents=True)
            (headers/'rk_mpi.h').write_text('/* Configure-only MPP header boundary. */\n')
            (prefix/'lib').mkdir()
            subprocess.run(['cc','-x','c','-','-fPIC','-shared','-o',str(prefix/'lib/librockchip_mpp.so')],
                input='void mpp_fixture(void) {}\n',text=True,check=True,timeout=15)
            build=root/'build';query=build/'.cmake/api/v1/query';query.mkdir(parents=True)
            (query/'codemodel-v2').touch()
            subprocess.run(['cmake','-G','Ninja','-S',str(ROOT/'chromium/encoder'),'-B',str(build),
                '-DMPP_PREFIX='+str(prefix),'-DCMAKE_CXX_COMPILER='+shutil.which('c++')],
                check=True,timeout=30,stdout=subprocess.DEVNULL)
            target=json.loads(next((build/'.cmake/api/v1/reply').glob('target-pen_mpp_encoder-*.json')).read_text())
            self.assertIn({'path':'libpen_mpp_encoder.so'},target['artifacts'])
            ninja=(build/'build.ninja').read_text()
            self.assertIn('build libpen_mpp_encoder.so.2.0.0:',ninja)
            self.assertIn('SONAME = '+ENCODER_SONAME,ninja)
            candidate=root/'candidate';(candidate/'lib').mkdir(parents=True)
            library=candidate/'lib'/ENCODER_SONAME
            subprocess.run(['cc','-x','c','-','-fPIC','-shared','-Wl,-soname,'+ENCODER_SONAME,'-o',str(library)],
                input='unsigned pen_mpp_encoder_abi_version(void) { return 2; }\n',text=True,check=True,timeout=15)
            stage=root/'stage';(stage/'lib').mkdir(parents=True)
            source=ROOT/'chromium/assemble_runtime.py';tree=ast.parse(source.read_text())
            blocks=[node for node in ast.walk(tree) if isinstance(node,ast.If) and
                isinstance(node.test,ast.Name) and node.test.id=='encoder_inputs' and
                any(isinstance(child,ast.Constant) and child.value=='mpp-encoder' for child in ast.walk(node))]
            self.assertEqual(len(blocks),1)
            exec(compile(ast.Module(body=blocks,type_ignores=[]),str(source),'exec'),
                dict(encoder_inputs={'inputs':{'encoder_abi_version':2}},strip=shutil.which('strip'),
                    temporary=stage,args=SimpleNamespace(mpp_encoder=candidate),subprocess=subprocess))
            self.assertEqual((stage/'mpp-encoder').read_text(),'h264\n')
            self.assertEqual({p.name for p in (stage/'lib').iterdir()},{ENCODER_SONAME})
            verify_encoder_soname(stage/'lib'/ENCODER_SONAME)

    def test_actual_loader_rejects_old_or_incomplete_library_before_calls(self):
        source=(ROOT/'chromium/platform/media/pen-mpp-encoder-library.h').read_text()
        fixture=Path(__file__).with_name('mpp_encoder_abi_fixture.cc').read_text()
        fixture=fixture.replace('PRODUCTION_LIBRARY',method(source,'struct MppEncoderLibrary {')+';\nusing Library=MppEncoderLibrary;')
        with tempfile.TemporaryDirectory(prefix='mpp-encoder-abi-') as temporary:
            path=Path(temporary)/'test.cc';binary=path.with_suffix('');path.write_text(fixture)
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'chromium/encoder'),
                str(path),'-o',str(binary)],check=True,timeout=30)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))


if __name__=='__main__':unittest.main()

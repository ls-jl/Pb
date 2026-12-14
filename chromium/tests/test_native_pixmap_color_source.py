# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile actual EGL attribute selection; native/EGL boundaries are not tested."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PROJECT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
UNIT='ui/ozone/common/native_pixmap_egl_binding.cc'
GN='ui/ozone/common/BUILD.gn'
PATCH=PROJECT/'chromium/patches/0420-honor-pen-dmabuf-color-matrix.patch'
BASE='d3091a1912a6669eb7bf4afac17352c9c314b04d'


def digest(data):return hashlib.sha256(data).hexdigest()


def block(text):
    first='  if (format_ == viz::MultiPlaneFormat::kNV12 ||'
    last='  if (!plane_index_.has_value()) {'
    assert text.count(first)==text.count(last)==1,'Unknown actual color-selection boundary'
    return text[text.index(first):text.index(last)]


HARNESS=r'''
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <iostream>
#include <vector>
namespace viz { enum class MultiPlaneFormat { kNV12,kYV12,kP010,kRGBX }; }
namespace gfx {
struct ColorSpace {
  enum class MatrixID { BT709,BT2020_NCL,SMPTE170M,INVALID };
  enum class RangeID { FULL,LIMITED,INVALID };
  MatrixID matrix; RangeID range;
  MatrixID GetMatrixID()const{return matrix;}
  RangeID GetRangeID()const{return range;}
};
}
std::vector<EGLint> selected(viz::MultiPlaneFormat format_,gfx::ColorSpace color_space){
  std::vector<EGLint> attrs;
/* ACTUAL_COLOR_BLOCK */
  return attrs;
}
int main(){
  unsigned cases=0;
  for(auto format:{viz::MultiPlaneFormat::kNV12,viz::MultiPlaneFormat::kYV12,viz::MultiPlaneFormat::kP010})
    for(auto matrix:{gfx::ColorSpace::MatrixID::BT709,gfx::ColorSpace::MatrixID::BT2020_NCL,
                     gfx::ColorSpace::MatrixID::SMPTE170M,gfx::ColorSpace::MatrixID::INVALID})
      for(auto range:{gfx::ColorSpace::RangeID::FULL,gfx::ColorSpace::RangeID::LIMITED,gfx::ColorSpace::RangeID::INVALID}){
        auto attrs=selected(format,{matrix,range});
        auto expected=matrix==gfx::ColorSpace::MatrixID::BT2020_NCL?EGL_ITU_REC2020_EXT:
          EXPECT_DECLARED_MATRIX&&matrix==gfx::ColorSpace::MatrixID::BT709?EGL_ITU_REC709_EXT:EGL_ITU_REC601_EXT;
        if(attrs.size()!=4||attrs[0]!=EGL_YUV_COLOR_SPACE_HINT_EXT||attrs[1]!=expected||
           attrs[2]!=EGL_SAMPLE_RANGE_HINT_EXT||attrs[3]!=(range==gfx::ColorSpace::RangeID::FULL?
             EGL_YUV_FULL_RANGE_EXT:EGL_YUV_NARROW_RANGE_EXT)){
          std::cerr<<"Actual imported matrix differs from declared BT709; case="<<cases<<"\n";return 42;
        }
        ++cases;
      }
  if(!selected(viz::MultiPlaneFormat::kRGBX,{gfx::ColorSpace::MatrixID::BT709,gfx::ColorSpace::RangeID::FULL}).empty())return 43;
  std::cout<<"actual source cases="<<cases+1<<"\n";
}
'''


def run():
    assert subprocess.check_output(['git','-C',str(SOURCE),'rev-parse','HEAD'],text=True).strip()==BASE
    original={name:subprocess.check_output(['git','-C',str(SOURCE),'show',BASE+':'+name],text=True)
              for name in (UNIT,GN)}
    actual={name:(SOURCE/name).read_text() for name in (UNIT,GN)}
    outcomes={}
    with tempfile.TemporaryDirectory(prefix='pen-pixmap-color-') as directory:
        root=Path(directory)
        for name,text in original.items():
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)
        subprocess.run(['git','apply','--check',str(PATCH)],cwd=root,check=True)
        subprocess.run(['git','apply',str(PATCH)],cwd=root,check=True)
        assert all((root/name).read_text()==text for name,text in actual.items()),'Patch differs from actual production source'
        for mode,text,flag,expected in (('original',original[UNIT],1,1),
                ('pen',actual[UNIT],1,1),('legacy',actual[UNIT],0,0)):
            unit=root/(mode+'.cc');binary=root/mode
            unit.write_text(HARNESS.replace('/* ACTUAL_COLOR_BLOCK */',block(text)))
            command=['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(SOURCE/'third_party/khronos'),'-I'+str(SOURCE),
                '-DPEN_NATIVE_PIXMAP_COLOR_SPACE='+str(flag),'-DEXPECT_DECLARED_MATRIX='+str(expected),
                str(unit),'-o',str(binary)]
            try:subprocess.run(command,check=True,capture_output=True,text=True,timeout=60)
            except subprocess.CalledProcessError as error:
                print(error.stderr,file=sys.stderr);raise
            result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=15,
                env={**os.environ,'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'})
            assert result.returncode==(42 if mode=='original' else 0),(mode,result.stderr)
            assert ('Actual imported matrix differs' in result.stderr) if mode=='original' else not result.stderr
            outcomes[mode]=dict(returncode=result.returncode,stdout=result.stdout,stderr=result.stderr)
    return dict(kind='actual-native-pixmap-color-source-v1',base=BASE,
        source_sha256={name:digest(text.encode()) for name,text in actual.items()},
        original_sha256={name:digest(text.encode()) for name,text in original.items()},
        patch_sha256=digest(PATCH.read_bytes()),runner_sha256=digest(Path(__file__).read_bytes()),
        results=outcomes,hardware_accepted=False,
        boundaries_mocked=['SharedImageFormat','ColorSpace getters','EGL attribute destination'],
        limits=['Actual color-selection source block only; real EGL import/scanout and actual GN flags need separate checks.'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path);args=parser.parse_args()
    if not SOURCE.is_dir():
        if args.output:raise ValueError('Pinned Chromium source required')
        print('SKIP native pixmap actual-source test: source unavailable; no download or hardware acceptance')
    else:
        result=run()
        if args.output:
            with args.output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
        print(json.dumps(result,indent=2))

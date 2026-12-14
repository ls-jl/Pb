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
"""Compile the native DOM patch against pinned ARM64 Blink flags; no Ninja."""
from pathlib import Path
import argparse
import shlex
import subprocess
import tempfile
from check_application_chromium_syntax import flags

project = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source',type=Path,default=Path('/srv/Pb-build/research/chromium/chromium-150'))
source = parser.parse_args().source.resolve()
output = source / 'out/dictpen-arm64'
name = Path('third_party/blink/renderer/core/exported/web_element.cc')
with tempfile.TemporaryDirectory(prefix='pen-native-internal-') as temporary:
    root = Path(temporary)
    path = root / name
    path.parent.mkdir(parents=True)
    path.write_bytes(subprocess.check_output(['git','-C',str(source),'show','HEAD:'+name.as_posix()]))
    for patch in ('0820-native-internal-page-presentation.patch',
                  '0870-preserve-internal-page-scroll-position.patch',
                  '0890-document-bound-internal-images.patch',
                  '0930-native-orientation-calibration-diagram.patch',
                  '0980-internal-page-structured-rows.patch',
                  '1000-pb-internal-pages-and-dino.patch'):
        subprocess.run(['git', 'apply', '--include=third_party/blink/renderer/core/exported/web_element.cc',
                        str(project / 'chromium/patches' / patch)], cwd=root, check=True)
    values = flags(output / 'obj/third_party/blink/renderer/core/core.ninja')
    arguments = ['-I' + temporary]
    for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps'):
        arguments.extend(shlex.split(values.get(key, '')))
    arguments = [value for value in arguments if not value.startswith('-fcrash-diagnostics-dir=')]
    arguments += ['-fcrash-diagnostics-dir=' + temporary, '-c',
                  '-fmodule-name=' + values['cc_module_name'] + '_Private',
                  str(path), '-o', str(root / 'web_element.o')]
    subprocess.run([str(source / 'third_party/llvm-build/Release+Asserts/bin/clang++'), *arguments],
                   cwd=output, check=True, timeout=120)
print('Native internal-page DOM patch: ARM64 Blink object compilation passed')

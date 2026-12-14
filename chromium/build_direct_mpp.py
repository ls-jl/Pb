#!/usr/bin/env python3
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
"""Build a separate official-API adapter candidate; never change runtime/AMRs."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

project = Path(__file__).resolve().parent
from direct_mpp_inputs import verify_candidate
from media_source import stage_mpp, verify_checkout
from mpp_license import MPP_CONTROLS, MPP_NOTICES, verify_mpp
from sdk_config import SDKConfig

config = SDKConfig(media=True)
root = config.root
source = root / 'sources/mpp'
mpp_revision = verify_checkout('mpp', source)
sdk = config.sysroot
gcc = config.gcc
toolchain = config.record(cxx=True)
c_toolchain = config.record()
jobs = int(os.environ.get('JOBS', '6'))
assert 1 <= jobs <= 72


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(command, **options):
    subprocess.run([str(item) for item in command], check=True, stdin=subprocess.DEVNULL, **options)


inputs = {'media/' + name: digest(project / 'media' / name) for name in
          ('CMakeLists.txt', 'exports.map', 'pen_mpp.cc', 'pen_mpp.h', 'pen_mpp_allocator.c')}
for path in (project / 'media-toolchain.cmake', project / 'toolchain.cmake', project / 'sdk_config.py', project / 'media_source.py',
             project / 'tests/direct_mpp_probe.cc', *(project / name for name in sorted(MPP_CONTROLS)), Path(__file__)):
    inputs[str(path.relative_to(project))] = digest(path)
fingerprint = {'sources': inputs, 'mpp_revision': mpp_revision,
    'project_license_sha256': digest(project.parent / 'LICENSE'),
    'sdk': str(sdk), 'gcc': str(gcc), 'clang': toolchain['compiler']['version'], 'toolchain': toolchain,
    'c_toolchain': c_toolchain,
    'configuration': {'type': 'MinSizeRel', 'mpp_tests': False, 'jobs': jobs, 'chromium_integrated': False}}
key = hashlib.sha256(json.dumps(fingerprint, sort_keys=True).encode()).hexdigest()[:16]
build = root / 'build' / ('direct-mpp-' + key)
prefix = build / 'sdk'
output = build / 'candidate'
env = dict(os.environ, CHROMIUM_MEDIA_SYSROOT=str(sdk), CHROMIUM_MEDIA_GCC=str(gcc),
    CHROMIUM_CLANG=config.compiler(), CHROMIUM_CLANGXX=config.compiler(cxx=True))
for name in ('LD_LIBRARY_PATH', 'LD_PRELOAD', 'PKG_CONFIG_PATH'):
    env.pop(name, None)
lock = (root / 'build.lock').open('a')
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
build.mkdir(parents=True, exist_ok=True)
marker = build / 'inputs.json'
if marker.exists():
    assert json.loads(marker.read_text()) == fingerprint, 'Existing build input mismatch'
else:
    assert not any(build.iterdir()), 'Inspect incomplete build before reuse'
    marker.write_text(json.dumps(fingerprint, indent=2) + '\n')
manifest = output / 'adapter-manifest.json'
if manifest.exists():
    sealed = verify_candidate(output, project)
    assert sealed['inputs'] == fingerprint
    print('DIRECT_MPP_CANDIDATE=' + str(output))
    sys.exit(0)

common = ['-G', 'Ninja', '-DCMAKE_TOOLCHAIN_FILE=' + str(project / 'media-toolchain.cmake'),
          '-DCMAKE_BUILD_TYPE=MinSizeRel', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON', '-DCMAKE_INSTALL_LIBDIR=lib']
staged_source = build / 'mpp-source'
stage_mpp(source, staged_source)
run(['cmake', '-S', staged_source, '-B', build / 'mpp', *common, '-DCMAKE_INSTALL_PREFIX=' + str(prefix),
     '-DRKPLATFORM=ON', '-DHAVE_DRM=ON', '-DBUILD_TEST=OFF'], env=env)
database = build / 'mpp/compile_commands.json'
verify_mpp(staged_source, database)
database_hash = digest(database)
run(['cmake', '--build', build / 'mpp', '-j', jobs], env=env)
run(['cmake', '--install', build / 'mpp'], env=env)
run(['cmake', '-S', project / 'media', '-B', build / 'adapter', *common,
     '-DMPP_PREFIX=' + str(prefix), '-DCMAKE_INSTALL_PREFIX=' + str(output)], env=env)
run(['cmake', '--build', build / 'adapter', '-j', jobs], env=env)
run(['cmake', '--install', build / 'adapter'], env=env)
shutil.copy2((prefix / 'lib/librockchip_mpp.so.1').resolve(), output / 'lib/librockchip_mpp.so.1')
(output / 'licenses/mpp').mkdir(parents=True, exist_ok=True)
for destination, name in MPP_NOTICES.items():
    shutil.copy2(project / name, output / destination)
assert digest(project.parent / 'LICENSE') == fingerprint['project_license_sha256'], 'Project license changed during compilation'
assert config.record(cxx=True) == toolchain, 'Direct MPP toolchain changed during compilation'
assert config.record() == c_toolchain, 'Direct MPP C toolchain changed during compilation'
assert all(digest(project / name) == value for name, value in inputs.items()), 'Direct MPP source changed during compilation'
shutil.copy2(project.parent / 'LICENSE', output / 'licenses/project-LICENSE')
commands = {name: digest(build / name / 'compile_commands.json') for name in ('mpp', 'adapter')}
verify_mpp(staged_source, database)
if commands['mpp'] != database_hash:
    raise ValueError('MPP compile commands changed during build')
manifest.write_text(json.dumps({'kind': 'direct-mpp-native-candidate', 'inputs': fingerprint,
    'compile_commands_sha256': commands, 'files': {str(path.relative_to(output)): digest(path)
    for path in sorted(output.rglob('*')) if path.is_file()},
    'limits': ['Native adapter candidate only; not wired into Chromium or public release.',
               'H264 default and explicit HEVC Main8 decode entry; progressive NV12 only, no Main10/AFBC or browser acceptance.']}, indent=2) + '\n')
verify_candidate(output, project)
print('DIRECT_MPP_CANDIDATE=' + str(output))

#!/usr/bin/env python3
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
from media_source import verify_checkout

root = Path(os.environ.get('CHROMIUM_PEN_ROOT', '/srv/wpe-build/chromium-pen')).resolve()
source = root / 'sources/mpp'
mpp_revision = verify_checkout('mpp', source)
sdk = Path(os.environ.get('CHROMIUM_MEDIA_SYSROOT', '/srv/wpe-build/sdk/debian12-arm64')).resolve()
gcc = Path(os.environ.get('CHROMIUM_MEDIA_GCC', '/srv/wpe-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1')).resolve()
jobs = int(os.environ.get('JOBS', '6'))
assert 1 <= jobs <= 72


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(command, **options):
    subprocess.run([str(item) for item in command], check=True, stdin=subprocess.DEVNULL, **options)


inputs = {'media/' + name: digest(project / 'media' / name) for name in
          ('CMakeLists.txt', 'exports.map', 'pen_mpp.cc', 'pen_mpp.h', 'pen_mpp_allocator.c')}
for path in (project / 'media-toolchain.cmake', project / 'media_source.py',
             project / 'tests/direct_mpp_probe.cc', Path(__file__)):
    inputs[str(path.relative_to(project))] = digest(path)
fingerprint = {'sources': inputs, 'mpp_revision': mpp_revision,
    'sdk': str(sdk), 'gcc': str(gcc), 'clang': subprocess.check_output(['clang++-18', '--version'], text=True),
    'configuration': {'type': 'MinSizeRel', 'mpp_tests': False, 'jobs': jobs, 'chromium_integrated': False}}
key = hashlib.sha256(json.dumps(fingerprint, sort_keys=True).encode()).hexdigest()[:16]
build = root / 'build' / ('direct-mpp-' + key)
prefix = build / 'sdk'
output = build / 'candidate'
env = dict(os.environ, CHROMIUM_MEDIA_SYSROOT=str(sdk), CHROMIUM_MEDIA_GCC=str(gcc))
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
    sealed = json.loads(manifest.read_text())
    assert sealed['inputs'] == fingerprint
    for relative, expected in sealed['files'].items():
        assert digest(output / relative) == expected, 'Changed candidate: ' + relative
    print('DIRECT_MPP_CANDIDATE=' + str(output))
    sys.exit(0)

common = ['-G', 'Ninja', '-DCMAKE_TOOLCHAIN_FILE=' + str(project / 'media-toolchain.cmake'),
          '-DCMAKE_BUILD_TYPE=MinSizeRel', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON', '-DCMAKE_INSTALL_LIBDIR=lib']
run(['cmake', '-S', source, '-B', build / 'mpp', *common, '-DCMAKE_INSTALL_PREFIX=' + str(prefix),
     '-DRKPLATFORM=ON', '-DHAVE_DRM=ON', '-DBUILD_TEST=OFF'], env=env)
run(['cmake', '--build', build / 'mpp', '-j', jobs], env=env)
run(['cmake', '--install', build / 'mpp'], env=env)
run(['cmake', '-S', project / 'media', '-B', build / 'adapter', *common,
     '-DMPP_PREFIX=' + str(prefix), '-DCMAKE_INSTALL_PREFIX=' + str(output)], env=env)
run(['cmake', '--build', build / 'adapter', '-j', jobs], env=env)
run(['cmake', '--install', build / 'adapter'], env=env)
shutil.copy2((prefix / 'lib/librockchip_mpp.so.1').resolve(), output / 'lib/librockchip_mpp.so.1')
shutil.copytree(source / 'LICENSES', output / 'licenses/mpp', dirs_exist_ok=True)
shutil.copy2(project.parent / 'LICENSE', output / 'licenses/project-LICENSE')
commands = {name: digest(build / name / 'compile_commands.json') for name in ('mpp', 'adapter')}
manifest.write_text(json.dumps({'kind': 'direct-mpp-native-candidate', 'inputs': fingerprint,
    'compile_commands_sha256': commands, 'files': {str(path.relative_to(output)): digest(path)
    for path in sorted(output.rglob('*')) if path.is_file()},
    'limits': ['Native adapter candidate only; not wired into Chromium or public release.',
               'H264 default and explicit HEVC Main8 decode entry; progressive NV12 only, no Main10/AFBC or browser acceptance.']}, indent=2) + '\n')
print('DIRECT_MPP_CANDIDATE=' + str(output))

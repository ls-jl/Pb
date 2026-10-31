#!/usr/bin/env python3
"""Verify pinned media sources and generate isolated cross-build inputs."""
import hashlib
import json
import os
import subprocess
import tarfile
from pathlib import Path
from media_source import verify_checkout

project = Path(__file__).resolve().parent
root = Path(os.environ.get('CHROMIUM_PEN_ROOT', '/srv/wpe-build/chromium-pen'))
sdk = Path(os.environ['CHROMIUM_MEDIA_SYSROOT']).resolve()
gcc = Path(os.environ['CHROMIUM_MEDIA_GCC']).resolve()
assert (sdk / 'usr/include/stdlib.h').is_file(), sdk
assert (gcc / 'bin/aarch64-buildroot-linux-gnu-gcc').is_file(), gcc
sources = json.loads((project / 'sources.json').read_text())
repositories = {'mpp': root / 'sources/mpp',
                'libv4l_rkmpp': Path(os.environ.get('LIBV4L_RKMPP_SOURCE',
                    '/srv/wpe-build/research/chromium/libv4l-rkmpp'))}
for name, repository in repositories.items():
    verify_checkout(name, repository)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


archive = root / 'sources/v4l-utils_1.22.1.orig.tar.bz2'
expected = '65c6fbe830a44ca105c443b027182c1b2c9053a91d1e72ad849dfab388b94e31'
assert digest(archive) == expected, archive
patches = sorted((project / 'dependency-patches').glob('*.patch'))
fingerprint = {'v4l_utils_orig_sha256': expected,
               'patches': {p.name: digest(p) for p in patches},
               'repositories': {name: sources[name]['revision'] for name in repositories},
               'sysroot': str(sdk), 'gcc_toolchain': str(gcc)}
target = root / 'sources/v4l-utils-pen'
marker = target / '.pen-inputs.json'
if target.exists():
    assert marker.is_file() and json.loads(marker.read_text()) == fingerprint, \
        f'Existing media stage has different inputs; preserve and inspect {target}'
else:
    temporary = root / 'sources/v4l-utils-pen.staging'
    assert not temporary.exists(), f'Inspect incomplete media stage: {temporary}'
    temporary.mkdir()
    with tarfile.open(archive) as stream:
        stream.extractall(temporary, filter='data')
    extracted = temporary / 'v4l-utils-1.22.1'
    for patch in patches:
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i', str(patch)],
                       cwd=extracted, check=True)
    (extracted / '.pen-inputs.json').write_text(json.dumps(fingerprint, indent=2))
    os.rename(extracted, target)
    temporary.rmdir()

cross = root / 'media-cross.ini'
cross.write_text(f'''[binaries]
c = ['clang-18', '--target=aarch64-buildroot-linux-gnu', '--gcc-toolchain={gcc}', '--sysroot={sdk}']
cpp = ['clang++-18', '--target=aarch64-buildroot-linux-gnu', '--gcc-toolchain={gcc}', '--sysroot={sdk}']
ar = '{gcc}/bin/aarch64-buildroot-linux-gnu-ar'
strip = '{gcc}/bin/aarch64-buildroot-linux-gnu-strip'
pkg-config = 'pkg-config'
[host_machine]
system = 'linux'
cpu_family = 'aarch64'
cpu = 'cortex-a53'
endian = 'little'
[properties]
needs_exe_wrapper = true
[built-in options]
c_args = ['-mcpu=cortex-a53', '-D_FILE_OFFSET_BITS=64', '-D_LARGEFILE64_SOURCE']
c_link_args = ['-fuse-ld=lld-18']
cpp_link_args = ['-fuse-ld=lld-18']
''')
(root / 'logs').mkdir(exist_ok=True)
(root / 'logs/media-inputs.json').write_text(json.dumps(fingerprint, indent=2))
print(f'Pinned media inputs verified: {target}')

"""Isolated AArch64 fixture pins, never evidence for vendor delivery or hardware."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from unittest.mock import patch

import mali_inputs

PROJECT = Path(__file__).resolve().parents[2]
SDK = Path('/srv/chromium-build/sdk')
SYSROOT = SDK / 'debian12-arm64'
TOOLCHAIN = SDK / 'toolchains/aarch64--glibc--stable-2018.11-1'
AVAILABLE = (SYSROOT.is_dir() and TOOLCHAIN.is_dir() and
             shutil.which('clang-18') is not None and shutil.which('ld.lld-18') is not None)


def create_helper_fixture(root):
    project = root / 'verifier-project'
    for name in mali_inputs.SOURCES:
        destination = project / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT / name, destination)
    shutil.copytree(PROJECT / 'licenses/mali', project / 'licenses/mali')
    # The real wrapper/shim are compiled; a minimal probe avoids pretending this
    # synthetic driver implements EGL/GLES. Production always builds the real probe.
    (project / 'chromium/runtime/pen-gpu-probe.c').write_text('int main(void) { return 0; }\n')
    header = project / 'chromium/gpu/helper-fixture.h'
    header.write_text('#define HELPER_FIXTURE 1\n')
    facade = project / 'chromium/gpu/mali-api-wrapper.c'
    facade.write_text('#include "helper-fixture.h"\n' + facade.read_text())
    driver_source = root / 'driver.c'
    driver_source.write_text('int mali_fixture(void) { return 0; }\n')
    driver = root / 'libmali.so.1'
    subprocess.run(['clang-18', '--target=aarch64-linux-gnu', '-fuse-ld=lld-18',
        '-shared', '-fPIC', '-nostdlib', str(driver_source), '-Wl,-soname,libmali.so.1',
        '-o', str(driver)], check=True, capture_output=True, timeout=30)
    provenance = project / 'licenses/mali/source.json'
    pinned = json.loads(provenance.read_text())
    pinned['sha256'] = hashlib.sha256(driver.read_bytes()).hexdigest()
    provenance.write_text(json.dumps(pinned))
    build = root / 'helper-build'
    with patch.object(mali_inputs, 'PROJECT', project):
        mali_inputs.build_helpers(build, 'clang-18', 'ld.lld-18', TOOLCHAIN, SYSROOT, driver)
    stage = root / 'gpu-stage'
    libraries = stage / 'gpu/mali/lib'
    libraries.mkdir(parents=True)
    for name in mali_inputs.HELPERS:
        if name == 'pen-gpu-probe':
            destination = stage / 'libexec' / name
            destination.parent.mkdir()
        else:
            destination = libraries / name
        shutil.copy2(build / name, destination)
    shutil.copy2(build / 'helper-build.json', stage / mali_inputs.HELPER_RECEIPT)
    shutil.copy2(driver, libraries / driver.name)
    notices = stage / 'share/licenses/mali'
    notices.mkdir(parents=True)
    for name in (*pinned['notices'], 'source.json'):
        shutil.copy2(project / 'licenses/mali' / name, notices / name)
    shutil.copy2(project / 'LICENSE', stage / 'share/licenses/mali/WRAPPERS-LICENSE.txt')
    (stage / mali_inputs.PROFILE_MARKER).write_text(pinned['profile']+'\n')
    return stage, project, build

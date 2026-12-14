# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Build and validate the control-only actor against the fixed normal source kit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import shlex
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'chromium'))
from gpu_owner_inputs import pins, source_pins

HEADERS = ('mali_kbase_ioctl.h', 'jm/mali_kbase_jm_ioctl.h', 'mali_base_common_kernel.h')
KIT = Path(os.environ['PEN_GPU_NORMAL_SOURCE_KIT']) if os.environ.get('PEN_GPU_NORMAL_SOURCE_KIT') else None


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def inspect_elf(binary):
    from elftools.elf.elffile import ELFFile
    with binary.open('rb') as stream:
        elf = ELFFile(stream)
        assert elf['e_machine'] == 'EM_AARCH64' and elf['e_type'] in ('ET_EXEC', 'ET_DYN')
        dynamic = elf.get_section_by_name('.dynamic')
        assert dynamic is not None
        needed = [tag.needed for tag in dynamic.iter_tags() if tag.entry.d_tag == 'DT_NEEDED']
        assert needed == ['libc.so.6'], 'Control actor must not load Mali/EGL/GBM or other runtime DSOs'
    return needed


def normal_source_headers(kit):
    assert kit is not None, 'Specify --source-kit or PEN_GPU_NORMAL_SOURCE_KIT; no retired-kit fallback'
    kit = Path(kit).resolve(strict=True)
    raw = (kit / 'SOURCE-MANIFEST.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == source_pins()['manifest_sha256'], 'Wrong normal source kit'
    manifest = json.loads(raw)
    assert manifest['target'] == 'g17-reset-refs' and manifest['diagnostic_only'] is False
    assert manifest['module_hashes'] == {name: row['sha256'] for name, row in pins().items()}
    scripts = str(PROJECT / 'chromium/scripts')
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from export_g17_stock_source import verify
    from package_g17_source_bundle import git_environment
    verified = verify(kit)
    assert verified['verified'] is True and verified['diagnostic_only'] is False
    revision = manifest['upstream']['revision']
    environment = git_environment()
    environment['GIT_NO_LAZY_FETCH'] = '1'
    headers = {}
    for name in HEADERS:
        headers[name] = subprocess.run(['git', '--git-dir=' + str(kit / 'reference.git'), 'show',
            revision + ':include/uapi/gpu/arm/bifrost/' + name], check=True,
            capture_output=True, env=environment, timeout=30).stdout
    return manifest, headers


def validate_tool(binary, kit=None):
    """Check original receipt bytes against current pins and the verified normal kit."""
    binary = Path(binary).absolute()
    assert binary.is_file() and not binary.is_symlink()
    manifest = binary.parent / 'reset-control-build.json'
    assert manifest.is_file() and not manifest.is_symlink()
    row = json.loads(manifest.read_text())
    assert row['kind'] == 'normal-gpu-reset-control-build-v1'
    assert row['source_sha256'] == digest(PROJECT / 'tools/diagnostics/pen_gpu_reset_control.c')
    assert row['builder_sha256'] == digest(Path(__file__))
    assert row['profile_sha256'] == digest(PROJECT / 'chromium/runtime/pen-gpu-stock-profile.h')
    assert row['abi_inspector_sha256'] == digest(PROJECT / 'scripts/verify_elf_abi.mjs')
    assert row['binary_sha256'] == digest(binary)
    assert row['source_kit_manifest_sha256'] == source_pins()['manifest_sha256']
    assert row['normal_module_pins'] == pins()
    assert type(row['headers']) is dict and set(row['headers']) == set(HEADERS)
    manifest, headers = normal_source_headers(KIT if kit is None else kit)
    assert row.get('revision') == manifest['upstream']['revision'], 'Wrong reset-control source revision'
    for name, data in headers.items():
        assert (binary.parent / 'uapi' / name).read_bytes() == data, 'Changed upstream UAPI: ' + name
        assert row['headers'][name] == hashlib.sha256(data).hexdigest(), 'Wrong UAPI receipt digest: ' + name
    assert row['hardware_accepted'] is False and row['retirement_accepted'] is False
    assert inspect_elf(binary) == row['needed']
    subprocess.run(['node', str(PROJECT / 'scripts/verify_elf_abi.mjs'), str(binary)],
                   check=True, timeout=30)
    return row


def build(output, kit=None):
    output = Path(output).resolve()
    assert not output.exists(), 'Use a new build directory; preserve earlier receipts'
    assert output.is_relative_to(Path('/srv/Pb-build')) and output.parent.is_dir()
    assert shutil.disk_usage(output.parent).free >= 20 * 1024**3 + 16 * 1024**2, 'Preserve20GiB disk reserve'
    frozen = {str(path): digest(path) for path in (Path(__file__),
        PROJECT / 'chromium/runtime/pen-gpu-stock-profile.h', PROJECT / 'scripts/verify_elf_abi.mjs')}
    module_pins, source_binding = pins(), source_pins()
    kit = KIT if kit is None else kit
    assert kit is not None, 'Specify --source-kit or PEN_GPU_NORMAL_SOURCE_KIT; no retired-kit fallback'
    kit = Path(kit).resolve(strict=True)
    manifest, upstream_headers = normal_source_headers(kit)
    output.mkdir(parents=True, mode=0o700)
    source = PROJECT / 'tools/diagnostics/pen_gpu_reset_control.c'
    source_hash = digest(source)
    staged = output / 'reset-control.c'
    shutil.copy2(source, staged)
    assert digest(staged) == source_hash
    uapi = output / 'uapi'
    revision = manifest['upstream']['revision']
    headers = {}
    for name, data in upstream_headers.items():
        path = uapi / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        headers[name] = hashlib.sha256(data).hexdigest()
    binary = output / 'gpu-reset-control'
    command = ['clang-18', '--target=aarch64-linux-gnu', '--sysroot=/srv/Pb-build/sdk/debian12-arm64',
               '-fuse-ld=lld-18', '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror',
               '-DMALI_USE_CSF=0', '-I' + str(uapi), str(staged), '-o', str(binary)]
    environment = dict(os.environ)
    for key in ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'CPATH', 'C_INCLUDE_PATH', 'LIBRARY_PATH'):
        environment.pop(key, None)
    subprocess.run(command, check=True, env=environment, timeout=60)
    assert digest(source) == source_hash and digest(staged) == source_hash
    assert all(digest(Path(name)) == value for name, value in frozen.items()), 'Build controller/profile changed'
    assert pins() == module_pins and source_pins() == source_binding
    row = dict(kind='normal-gpu-reset-control-build-v1', command=command,
               source_sha256=source_hash, builder_sha256=frozen[str(Path(__file__))],
               profile_sha256=frozen[str(PROJECT / 'chromium/runtime/pen-gpu-stock-profile.h')],
               abi_inspector_sha256=frozen[str(PROJECT / 'scripts/verify_elf_abi.mjs')],
               binary_sha256=digest(binary), source_kit_manifest_sha256=source_binding['manifest_sha256'],
               revision=revision, normal_module_pins=module_pins, headers=headers,
               needed=inspect_elf(binary), hardware_accepted=False, retirement_accepted=False)
    record = output / 'reset-control-build.json'
    record.write_text(json.dumps(row, indent=2) + '\n')
    record.chmod(0o600)
    validate_tool(binary, kit=kit)
    return binary, row


def run_actor(shell, executable, runtime, work, native_owner, serial, phase, evidence):
    """One checked RPC, never retry a timed-out/short/error reset or close."""
    assert phase in (1, 2, 3) and type(phase) is int
    assert serial in ('MEB0400008900794', 'MEA2300009007113')
    path = executable.rsplit('/', 1)[0] + '/reset-' + str(phase) + '.stderr'
    q = shlex.quote
    arguments = (runtime, work, native_owner['pid'], native_owner['birth'], native_owner['boot'],
                 native_owner['module2'].split(':')[2], native_owner['trial'], serial, '10000')
    row = dict(phase=phase, returned=False, exit_code=None, result=None)
    evidence.setdefault('kernel_reset_actor_calls', []).append(row)
    shell('test ! -e ' + q(path) + ' && test ! -L ' + q(path))
    command = 'umask 077\nenv -i PATH=/usr/sbin:/usr/bin:/sbin:/bin ' + q(executable) + ' ' + \
        ' '.join(q(str(value)) for value in arguments) + ' 2>' + q(path)
    try:
        output = shell(command, timeout=30)
        row.update(returned=True, exit_code=0)
        value = json.loads(output)
        assert isinstance(value, dict)
        row['result'] = value
        return value
    except subprocess.CalledProcessError as error:
        row.update(returned=True, exit_code=error.returncode)
        try:
            row['result'] = json.loads(error.output)
        except (ValueError, TypeError):
            pass
        raise
    except BaseException as error:
        row['observation_error'] = type(error).__name__
        raise
    finally:
        try:
            row['stderr'] = shell('if test -f ' + q(path) + ' && test ! -L ' + q(path) +
                                  '; then cat ' + q(path) + '; fi')
        except Exception as error:
            row['stderr_observation_error'] = type(error).__name__


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--source-kit', type=Path, default=KIT, required=KIT is None)
    arguments = parser.parse_args()
    binary, metadata = build(arguments.output, arguments.source_kit)
    print(json.dumps(dict(binary=str(binary), **metadata), indent=2))

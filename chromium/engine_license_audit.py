#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Strict upstream GN-license discovery; not a legal or release approval."""
import argparse
import contextlib
import copy
import fcntl
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace

PROJECT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def notice_inputs(source, metadata):
    """Keep original file bytes bound even when upstream normalizes text."""
    source = Path(source).resolve(strict=True)
    require(isinstance(metadata, list) and len(metadata) > 1, 'No third-party notices discovered')
    components, files = [], {}
    for item in metadata:
        require(isinstance(item, dict) and all(isinstance(item.get(k), str) and item[k]
                for k in ('Name', 'URL', 'License')), 'Invalid upstream notice metadata')
        paths = item.get('License File')
        require(isinstance(paths, list) and paths and all(isinstance(p, str) and p for p in paths),
                'Component has no resolved license file: ' + item['Name'])
        names = []
        for name in paths:
            path = Path(name)
            path = path if path.is_absolute() else source / path
            resolved = path.resolve(strict=True)
            require(resolved.is_relative_to(source) and resolved.is_file(), 'License escapes source tree')
            data = resolved.read_bytes()
            require(0 < len(data) <= 4 * 1024**2, 'Empty or oversized license')
            data.decode('utf-8')  # Do not silently replace invalid notice bytes.
            relative = path.relative_to(source).as_posix()
            require('..' not in Path(relative).parts, 'Noncanonical license path')
            record = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                          resolved=resolved.relative_to(source).as_posix())
            require(relative not in files or files[relative] == record, 'Inconsistent notice identity')
            files[relative] = record
            names.append(relative)
        components.append(dict(name=item['Name'], url=item['URL'], license=item['License'],
                               directory=item.get('dir', ''), files=names))
    require(sum(row['bytes'] for row in files.values()) <= 128 * 1024**2, 'Notice inventory too large')
    return components, files


def discovery_complete(had_errors, diagnostics, components):
    # licenses.py's generation commands return0 even when discovery has errors.
    require(type(had_errors) is bool and isinstance(diagnostics, str), 'Malformed upstream result')
    return not had_errors and bool(components)


def completed_gn(root):
    stage = json.loads((root / 'logs/gn.json').read_text())
    command = stage.get('command')
    require(stage.get('state') == 'completed' and stage.get('exit_code') == 0 and
            isinstance(command, list) and len(command) >= 3 and
            command[1:3] == ['gen', 'out/dictpen-arm64'], 'Missing completed build GN command')
    program = Path(command[0])
    require(program.is_absolute() and program.is_file(), 'Missing actual build GN executable')
    return dict(path=str(program), sha256=digest(program), stage_sha256=digest(root / 'logs/gn.json'))


def verify_working_source(source, root):
    path = root / 'logs/source-inputs.json'
    before = path.read_bytes()
    result = subprocess.run([sys.executable, str(PROJECT / 'chromium/verify_source.py'), str(source)],
                            check=True, capture_output=True, text=True, timeout=180)
    require(path.read_bytes() == before, 'Source/config changed after the completed engine build')
    return result.stdout.strip()


def load_upstream(source, revision):
    entry = source / 'tools/licenses/licenses.py'
    original = subprocess.check_output(['git', '-C', str(source), 'show',
                                        revision + ':tools/licenses/licenses.py'])
    require(hashlib.sha256(original).hexdigest() == digest(entry), 'Upstream license tool changed')
    require(not os.environ.get('LICENSES_GN_PATH'), 'External GN override is not a pinned license input')
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(entry.parent))
    spec = importlib.util.spec_from_file_location('pen_upstream_licenses', entry)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(source, root, output, metadata_profile=None):
    from engine_build import validate_engine_build
    source, root = source.resolve(strict=True), root.resolve(strict=True)
    require(not output.exists() and not output.is_symlink() and output.parent.is_dir(), 'Output must be new')
    expected = json.loads((PROJECT / 'chromium/sources.json').read_text())['chromium']['revision']
    require(subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() == expected,
            'Unpinned Chromium revision')
    source_verification = verify_working_source(source, root)
    engine = validate_engine_build(root, source, 'pen_browser')
    upstream = load_upstream(source, expected)
    gn = completed_gn(root)
    correction = resource_scope = None
    original_cases = None
    if metadata_profile is not None:
        from engine_license_profile import prepare_profile
        overrides, correction, resource_scope = prepare_profile(source, metadata_profile, gn['path'], expected)
        original_cases = upstream.SPECIAL_CASES
        upstream.SPECIAL_CASES = {**original_cases, **copy.deepcopy(overrides)}
    dependencies = []
    find = upstream.FindThirdPartyDeps

    def observed_find(*args, **kwargs):
        result = find(*args, **kwargs)
        dependencies.extend(result)
        return result

    args = SimpleNamespace(scan_root=str(source), gn_target='//pen_browser',
        gn_out_dir=str(source / 'out/dictpen-arm64'), exclude_dirs=[], extra_third_party_dirs=[],
        extra_allowed_dirs=[], enable_warnings=True, shipped_only=True)
    messages = io.StringIO()
    upstream.FindThirdPartyDeps = observed_find
    find_gn = upstream._GnBinary
    # Use the actual completed build's GN, not a different source-tree binary.
    upstream._GnBinary = lambda: [gn['path']]
    try:
        with contextlib.redirect_stdout(messages), contextlib.redirect_stderr(messages):
            metadata, had_errors = upstream._DiscoverMetadatas(args)
    finally:
        upstream.FindThirdPartyDeps = find
        upstream._GnBinary = find_gn
        if original_cases is not None:
            upstream.SPECIAL_CASES = original_cases
    diagnostics = messages.getvalue()
    require(len(diagnostics) <= 2 * 1024**2, 'Unbounded upstream diagnostics')
    components, files = notice_inputs(source, metadata)
    inputs = {'tools/licenses/licenses.py': digest(source / 'tools/licenses/licenses.py'),
              'out/dictpen-arm64/args.gn': digest(source / 'out/dictpen-arm64/args.gn')}
    if correction:
        require(set(correction['applied_directories']) <= set(dependencies), 'Profile hides an undiscovered dependency')
        from engine_license_profile import verify_counterparts
        verify_counterparts(correction, components, files)
        inputs.update(correction['source_file_hashes'])
        inputs.update({'out/dictpen-arm64/' + name: value for name, value in resource_scope['shipping_paks'].items()})
        inputs[resource_scope['excluded']['path']] = resource_scope['excluded']['sha256']
    for directory in dependencies:
        for name in upstream.METADATA_FILE_NAMES:
            path = source / directory / name
            if path.is_file():
                inputs[path.relative_to(source).as_posix()] = digest(path)
    for module in list(sys.modules.values()):
        name = getattr(module, '__file__', None)
        if not name:
            continue
        path = Path(name).resolve()
        if path.is_relative_to(source) and path.suffix == '.py' and path.is_file():
            inputs[path.relative_to(source).as_posix()] = digest(path)
    complete = discovery_complete(had_errors, diagnostics, components)
    report = dict(kind='chromium-engine-license-audit-v1', source_revision=expected,
        engine_build=engine, gn_tool=gn, source_verification=source_verification,
        target='//pen_browser', shipped_only=True,
        diagnostics=diagnostics, upstream_had_errors=had_errors,
        discovery_complete=complete, components=components, license_files=files,
        inputs=inputs, dependency_directories=dependencies, outputs={},
        producer_sha256=digest(__file__), public_release_accepted=False,
        limits=['GN-discovered engine notices, not the complete runtime dependency/source offering.',
                'Metadata discovery is not a legal, codec-patent, sandbox or hardware approval.'])
    report['metadata_profile'] = correction
    report['resource_scope'] = resource_scope
    report['producer_inputs'] = {name: digest(PROJECT / name) for name in
        ('chromium/engine_license_audit.py', 'chromium/engine_build.py', 'chromium/verify_source.py', 'chromium/source_patches.py', 'chromium/sources.json')}
    if correction:
        report['producer_inputs']['chromium/engine_license_profile.py'] = digest(PROJECT / 'chromium/engine_license_profile.py')
    def validate_current_inputs():
        validate_inputs(source, root, engine, gn, files, inputs)
        if correction:
            require(digest(metadata_profile) == correction['profile_sha256'], 'Metadata profile changed during generation')
    if complete:
        with tempfile.TemporaryDirectory(prefix='.engine-notices-', dir=output.parent) as directory:
            stage = Path(directory) / 'bundle'
            stage.mkdir(mode=0o700)
            text = upstream.GenerateLicenseFilePlainText(metadata, str(source))
            (stage / 'THIRD_PARTY_LICENSES.txt').write_text(text, encoding='utf-8')
            for name in files:
                path = stage / 'original-notices' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((source / name).read_bytes())
            if engine['kind'] == 'completed_engine_build_v1':
                from linked_notices import supplement
                supplement(source, stage, report)
            for path in stage.rglob('*'):
                if path.is_file():
                    report['outputs'][path.relative_to(stage).as_posix()] = digest(path)
            validate_current_inputs()
            (stage / 'notice-manifest.json').write_text(json.dumps(report, indent=2) + '\n')
            require(not output.exists() and not output.is_symlink(), 'Output appeared during audit')
            stage.rename(output)
    else:
        validate_current_inputs()
    return report


def validate_inputs(source, root, engine, gn, files, inputs):
    from engine_build import validate_engine_build
    require(all(digest(source / name) == row['sha256'] for name, row in files.items()), 'Notice changed during generation')
    require(all(digest(source / name) == value for name, value in inputs.items()), 'License input changed during generation')
    require(completed_gn(root) == gn, 'GN executable or stage changed during audit')
    require(validate_engine_build(root, source, 'pen_browser') == engine, 'Engine changed during license audit')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from sdk_config import SDKConfig
    config = SDKConfig()
    parser.add_argument('--source', type=Path, default=config.source)
    parser.add_argument('--root', type=Path, default=config.root)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--metadata-profile', type=Path, help='Explicit reviewed source/GN/resource-bound metadata corrections')
    args = parser.parse_args()
    require(args.report.parent.is_dir() and not args.report.exists() and not args.report.is_symlink(), 'Report must be new')
    require(not args.report.resolve().is_relative_to(args.output.resolve()), 'Report must be outside the output bundle')
    with (args.root / 'build.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        report = run(args.source, args.root, args.output, args.metadata_profile)
    fd = os.open(args.report, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(dict(discovery_complete=report['discovery_complete'],
        components=len(report['components']), files=len(report['license_files']), report=str(args.report)), indent=2))
    if not report['discovery_complete']:
        print('Engine notice bundle blocked by upstream metadata errors; no bundle published.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

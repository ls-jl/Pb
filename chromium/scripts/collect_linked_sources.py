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
"""Archive the matched non-Debian libraries and Chromium's other LGPL inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from relink_ffmpeg import digest, require

CHROMIUM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CHROMIUM))
from source_patches import git, verify_repository
from glibc231_weston import SOURCE_SHA256 as WESTON_SHA

RUNTIME = 'assets/browser-runtime/'
TREES = ('third_party/blink', 'third_party/speech-dispatcher', 'third_party/wayland-protocols')


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)+'\n')


def add_checkout(archive, source, label, trees, changes, result):
    """No recursive filesystem walk through Git repositories, caches or links."""
    def put(path, name, mode, blob=None):
        require(path.is_file() and not path.is_symlink(), 'Not a regular checkout source: '+name)
        item = tarfile.TarInfo(name)
        item.mode, item.size = int(mode, 8) & 0o755, path.stat().st_size
        if blob:
            sha = hashlib.sha1(f'blob {item.size}\0'.encode())
            sha.update(path.read_bytes())
            require(sha.hexdigest() == blob, 'Unmatched source: '+name)
        with path.open('rb') as stream:
            archive.addfile(item, stream)
        result['file_count'] += 1

    index = git(source, 'ls-files', '-t', '--stage', '-z', '--', *trees).split(b'\0')
    for entry in filter(None, index):
        attributes, name = entry.decode().split('\t', 1)
        flag, mode, blob, stage = attributes.split()
        dest = label+name
        require(stage == '0', 'Unmerged input: '+dest)
        if flag == 'S':
            require(dest.startswith('third_party/blink/web_tests/'), 'Missing source: '+dest)
            result['skipped_web_tests'] += 1
            continue
        path = source/name
        if mode == '160000':
            require(git(path, 'rev-parse', 'HEAD', text=True).strip() == blob, 'Wrong gitlink: '+dest)
            result['gitlinks'][dest] = blob
            add_checkout(archive, path, dest+'/', (), set(), result)
        elif mode == '120000':
            require(dest == 'third_party/blink/renderer/core/GEMINI.md' and path.readlink().as_posix() == 'AGENTS.md',
                    'Unexpected source symlink: '+dest)
            result['omitted_aliases'][dest] = 'AGENTS.md'
        else:
            require(mode in ('100644', '100755'), 'Unexpected source mode')
            put(path, dest, mode, None if name in changes else blob)
    extra = set(filter(None, git(source, 'ls-files', '--others', '--exclude-standard', '-z',
                                 '--', *trees, text=True).split('\0')))
    require(extra <= changes, 'Unreviewed added inputs: '+str(sorted(extra-changes)[:2]))
    for name in sorted(extra):
        put(source/name, label+name, '100644')


def archive_chromium(out, src, rt):
    revision = git(src, 'rev-parse', 'HEAD', text=True).strip()
    require(revision == rt['source']['revision'], 'Wrong engine source revision')
    rows = verify_repository(src, CHROMIUM/'patches/series', rt['source']['patched_dependencies'])
    require(rows == rt['source']['patches'], 'Different Chromium patches')
    changed = set()
    for row in rows:
        stats = git(src, 'apply', '--numstat', '-z', str(CHROMIUM/'patches'/row['file']))
        changed.update(s.rsplit(b'\t', 1)[-1].decode() for s in stats.split(b'\0') if s)
    info = dict(revision=revision, file_count=0, gitlinks={}, omitted_aliases={}, skipped_web_tests=0,
                scope=list(TREES), patches_replayed=len(rows))
    with tempfile.TemporaryFile() as temp:
        with tarfile.open(fileobj=temp, mode='w|') as archive:
            add_checkout(archive, src, '', TREES, changed, info)
        temp.seek(0)
        with (out/'chromium-lgpl-inputs.tar.zst').open('xb') as target:
            subprocess.run(['zstd', '-q', '-T2', '-c'], stdin=temp, stdout=target, check=True)
    return info


def collect(args, out):
    amr_hash = digest(args.amr)
    with zipfile.ZipFile(args.amr) as z:
        contract = json.loads(z.read('assets/browser-launch-contract.json'))
        raw = z.read(RUNTIME+'runtime-manifest.json')
        require(hashlib.sha256(raw).hexdigest() == contract['runtime_manifest_sha256'], 'Runtime hash mismatch')
        rt = json.loads(raw)
        shipped = {r['path']:r['sha256'] for r in rt['files']}
        libs = {}

        def bind(name, expected, source):
            with z.open(RUNTIME+name) as stream:
                actual = hashlib.file_digest(stream, 'sha256').hexdigest()
            require(actual == expected == shipped[name] and name not in libs, 'Library mismatch: '+name)
            libs[name] = dict(source=source, sha256=actual)

        base = json.loads(args.weston_receipt.read_text())
        supervised = rt['weston_supervised']
        require(digest(args.weston_receipt) == supervised['build_inputs']['baseline_sha256'] and
                base['source_sha256'] == WESTON_SHA, 'Wrong Weston baseline')
        for name in ('lib/libweston-10.so.0', 'lib/libweston-desktop-10.so.0',
                     'modules/drm-backend.so', 'modules/gl-renderer.so'):
            bind(name, base['files']['runtime/'+name], 'weston')
        for name in ('weston', 'lib/libexec_weston.so.0'):
            bind(name, supervised['files'][name], 'weston-supervised')
        v4l = rt['media_inputs']
        require(not v4l['inputs']['legacy'], 'Unsupported legacy media configuration')
        for name in ('lib/libv4l2.so.0', 'lib/libv4lconvert.so.0'):
            bind(name, v4l['files'][name], 'v4l-utils')
        for filename, sha in (('weston_10.0.1.orig.tar.gz', WESTON_SHA),
                              ('v4l-utils_1.22.1.orig.tar.bz2', v4l['inputs']['archive_sha256'])):
            shutil.copyfile(args.sources/filename, out/filename)
            require(digest(out/filename) == sha, 'Wrong source archive: '+filename)
        decoder, encoder = rt['direct_mpp_inputs'], rt['mpp_encoder_inputs']
        from direct_mpp_inputs import verify_candidate
        from encoder_inputs import verify_encoder
        require(verify_candidate(args.decoder) == decoder and verify_encoder(args.encoder) == encoder,
                'Wrong MPP candidate or source review')
        mpp_build = args.decoder.resolve(strict=True).parent
        revision = decoder['inputs']['mpp_revision']
        repo = args.sources/'mpp'
        require(git(repo, 'rev-parse', 'HEAD', text=True).strip() == revision ==
                encoder['inputs']['mpp_revision'], 'MPP source mismatch')
        with (out/'mpp-original.tar.gz').open('xb') as target:
            subprocess.run(['git', '-C', repo, 'archive', '--format=tar.gz', revision],
                           stdout=target, check=True)
        for name, stage, receipt in [('lib/libpen_mpp.so.1', args.decoder, decoder),
                                     ('lib/librockchip_mpp.so.1', args.decoder, decoder),
                                     ('lib/libpen_mpp_encoder.so.2', args.encoder, encoder)]:
            require(digest(stage/name) == receipt['files'][name], 'Wrong MPP build: '+name)
            with tempfile.TemporaryDirectory() as tmp:
                binary = Path(tmp)/'stripped'
                subprocess.run([args.source/'third_party/llvm-build/Release+Asserts/bin/llvm-strip',
                                '--strip-all', '-o', binary, stage/name], check=True)
                bind(name, digest(binary), 'mpp')
    controls = {**supervised['sources'], **{'chromium/'+k:v for block in (
        decoder['inputs']['sources'], encoder['inputs']['source'], v4l['inputs']['sources'])
        for k,v in block.items()}}
    for name, sha in controls.items():
        require(name in contract['source_inputs'] and contract['source_inputs'][name] == sha,
                'Unbound control: '+name)
        path = CHROMIUM.parent/name
        require(path.is_file() and path.resolve().is_relative_to(CHROMIUM.parent) and digest(path) == sha,
                'Wrong recipe: '+name)
        target = out/'build-controls'/name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(path, target)
    info = archive_chromium(out, args.source, rt)
    require(amr_hash == digest(args.amr), 'AMR changed during collection')
    files = {str(f.relative_to(out)): digest(f) for f in sorted(out.rglob('*')) if f.is_file()}
    return dict(amr_sha256=amr_hash, libraries=libs, chromium=info, mpp_revision=revision,
                mpp_build_path=str(mpp_build),
                files=files, whole_product_source_verified=False, public_release_approved=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('amr', 'source', 'sources', 'weston-receipt', 'decoder', 'encoder', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    require(sys.flags.optimize == 0, 'Run with assertions enabled')
    require(not args.output.exists(), 'Output must be new')
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
        root = Path(temp)
        report = collect(args, root)
        save_json(root/'manifest.json', report)
        root.rename(args.output)
    print('Matched', len(report['libraries']), 'ELFs;', report['chromium'])


if __name__ == '__main__':
    main()

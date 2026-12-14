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
"""Map pinned pen_browser link inputs to GN compile edges and component notices."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import os
import subprocess
import tomllib
import zipfile

BUILD = 'source/out/dictpen-arm64/'
NOTICES = 'assets/browser-runtime/share/licenses/chromium-engine/'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def edges(out, wanted, *, generators=True):
    # GN emits explicit rules in subninjas. Do not include host toolchains or
    # implicit build ordering edges in the archive member list.
    result = {}
    for name in out.rglob('*.ninja'):
        if name.relative_to(out).parts[0] not in ('obj', 'toolchain.ninja', 'build.ninja'):
            continue
        with name.open('rb') as f:
            for raw in f:
                if not raw.startswith(b'build '):
                    continue
                targets, _, rule = raw[6:].decode('utf-8', 'surrogateescape').partition(': ')
                members = [n for n in targets.split() if n in wanted or (generators and n.startswith('gen/'))]
                if not members:
                    continue
                fields = rule.partition(' |')[0].split()
                if any(n.startswith('gen/') for n in members):
                    fields = rule.partition(' ||')[0].replace(' | ', ' ').split()
                for n in members:
                    if n in result:
                        raise ValueError('Duplicate GN target '+n)
                    result[n] = (fields[0], fields[1:], name.relative_to(out).as_posix())
    return result



EXTRA = {
    'third_party/skia': ('LICENSE',),
    'v8': ('LICENSE', 'LICENSE.v8', 'LICENSE.fdlibm', 'LICENSE.strongtalk'),
    'v8/third_party/glibc': ('README.v8', 'LICENSE'),
    'v8/third_party/siphash': ('LICENSE',),
    'third_party/libc++': ('src/LICENSE.TXT',),
    'third_party/libc++abi': ('src/LICENSE.TXT',),
    'third_party/webrtc_overrides': ('README.chromium', 'LICENSE'),
    'base/third_party/nspr': ('README.chromium', 'LICENSE'),
    'net/third_party/mozilla_security_manager': ('README.chromium', 'LICENSE'),
    'url/third_party/mozilla': ('README.chromium', 'LICENSE.txt'),
    'third_party/libdrm': ('README.chromium',),
}


def pb_inputs(project):
    indexes = {}
    for d in ['embedder','input-method','media','encoder','shared']:
        base = project/'chromium'/d
        for src, dest in json.loads((base/'overlay.json').read_bytes()).items():
            indexes[dest] = str(((project if d=='shared' else base)/src).relative_to(project))
    return indexes


def cargo(src, name):
    for d in (src/name).parents:
        if d == src:
            break
        if (d/'Cargo.toml').is_file():
            cfg = tomllib.loads((d/'Cargo.toml').read_text())['package']
            paths = [d/'Cargo.toml', *sorted(d.glob('LICENSE*')), *sorted(d.glob('COPYING*'))]
            return cfg['name'], cfg.get('license'), [str(p.relative_to(src)) for p in paths if p.is_file()]
    raise ValueError('No Cargo origin: '+name)


def archive_members(tool, base, name, pin):
    archive = base/name
    if digest(archive) != pin:
        raise ValueError('Wrong archive: '+name)
    members = subprocess.check_output([tool, 't', archive], text=True).splitlines()
    if name.endswith('.a'):
        return [str(Path(os.path.normpath(x)).relative_to(base)) for x in members]
    return members


def trace_inputs(rows, trace, manifest):
    if digest(trace/'pen_browser') != manifest['pen_browser_sha256']:
        raise ValueError('Trace is not for the original executable')
    extracted = defaultdict(list)
    external = {}
    direct = set()
    for line in (trace/'link-trace.txt').read_text().splitlines():
        name, sep, member = line.partition('(')
        if sep:
            if not member.endswith(')'):
                raise ValueError(line)
            extracted[name].append(member[:-1])
        elif name.startswith(BUILD):
            direct.add(name[len(BUILD):])
        else:
            external[name] = manifest['files'][name]
    if not direct <= rows.keys():
        raise ValueError('Unknown direct input')
    for path in direct:
        rows[path]['direct'] = True
    archives = set()
    ff = {Path(cmd[-1]).name: cmd[-1] for cmd in manifest['commands']}
    stats = (trace/'archives.tsv').read_text().splitlines()
    if not stats or stats[0] != 'members\textracted\tarchive':
        raise ValueError('Missing archive statistics header')
    seen = set()
    seen_ffmpeg = False
    for line in stats[1:]:
        count, used, name = line.split('\t')
        if name in seen and name.startswith(BUILD):
            raise ValueError('Repeated build archive: '+name)
        seen.add(name)
        members = extracted[name]
        if len(members) != int(used):
            raise ValueError('Trace count mismatch: '+name)
        if name.endswith('/libffmpeg_internal.a'):
            if (seen_ffmpeg or len(ff) != int(count) or len(set(members)) != len(members)
                    or not set(members) <= ff.keys()):
                raise ValueError('Different FFmpeg archive')
            seen_ffmpeg = True
            for key, path in ff.items():
                rows[path]['extracted'] = key in members
            continue
        if not name.startswith(BUILD):
            external[name] = manifest['files'][name]
            continue
        key = name[len(BUILD):]
        archives.add(key)
        archive = rows[key]
        if name.endswith('.a'):
            members = [os.path.normpath(Path(key).parent/x) for x in members]
        if int(count) != len(archive['members']) or Counter(members) - Counter(archive['members']):
            raise ValueError('Wrong archive members: '+key)
        archive['extracted_members'] = members
    if set(extracted) - seen or bool(ff) != seen_ffmpeg:
        raise ValueError('Unmatched archive in trace')
    if archives != {path for path in rows if path.endswith(('.rlib','.a'))}:
        raise ValueError('Archive missing from link statistics')
    return external


# Build-time ELF inputs only; these are not the AMR's installed DSO versions.
PACKAGES = {
    'glibc': 'Scrt1.o crti.o crtn.o libc_nonshared.a libdl.so libpthread.so librt.so libresolv.so libm.so libc.so.6 ld-linux-aarch64.so.1',
    'gcc-10': 'crtbeginS.o crtendS.o libgcc.a libgcc_s.so.1',
    'libffi': 'libffi_pic.a',
    'glib2.0': 'libglib-2.0.so libgmodule-2.0.so libgobject-2.0.so libgthread-2.0.so libgio-2.0.so',
    'nspr': 'libnspr4.so libplc4.so libplds4.so',
    'nss': 'libnss3.so libnssutil3.so libsmime3.so',
    'atk1.0': 'libatk-1.0.so', 'at-spi2-atk': 'libatk-bridge-2.0.so',
    'expat': 'libexpat.so', 'util-linux': 'libuuid.so', 'dbus': 'libdbus-1.so',
    'libxkbcommon': 'libxkbcommon.so', 'zlib': 'libz.so', 'mesa': 'libgbm.so',
    'libdrm': 'libdrm.so', 'pciutils': 'libpci.so', 'cairo': 'libcairo.so',
    'harfbuzz': 'libharfbuzz.so', 'pango1.0': 'libpango-1.0.so libpangocairo-1.0.so',
    'systemd': 'libudev.so', 'alsa-lib': 'libasound.so', 'at-spi2-core': 'libatspi.so',
    'libglvnd': 'libEGL.so libGLESv2.so', 'cups': 'libcups.so',
}


def external_sources(external, source, by_dir):
    packages = {name: pkg for pkg, names in PACKAGES.items() for name in names.split()}
    packages_file = source/'build/linux/sysroot_scripts/generated_package_lists/bullseye.arm64'
    urls = defaultdict(list)
    for link in packages_file.read_text().splitlines():
        urls[Path(link).parent.name].append(link)
    for path, sha in external.items():
        if not path.startswith('source/') or digest(source/path[7:]) != sha:
            raise ValueError('Different external input: '+path)
        name = Path(path).name
        row = external[path] = dict(sha256=sha, link='dynamic' if '.so' in name else 'static')
        if name == 'libclang_rt.builtins.a':
            row.update(notices=by_dir['third_party/compiler-rt'], origin='Clang compiler-rt')
            continue
        origin = packages[name]
        if not urls[origin]:
            raise ValueError('No Debian source identity for '+path)
        row.update(origin=origin, package_candidates=urls[origin])
    return digest(packages_file)


def main(args):
    manifest = json.loads((args.kit/'relink.json').read_bytes())
    if manifest['amr_sha256'] != digest(args.amr):
        raise ValueError('Wrong AMR')
    with zipfile.ZipFile(args.amr) as z:
        report = json.loads(z.read(NOTICES+'notice-manifest.json'))
        if report['source_revision'] != manifest['chromium']:
            raise ValueError('Wrong Chromium')
        for name, pin in report['outputs'].items():
            if hashlib.sha256(z.read(NOTICES+name)).hexdigest() != pin:
                raise ValueError('Changed notice: '+name)
    if not report['discovery_complete'] or report['upstream_had_errors']:
        raise ValueError('Incomplete Chromium license metadata')
    out = args.source/'out/dictpen-arm64'
    overlay = pb_inputs(args.project)
    ownership = json.loads((args.project/'docs/licensing/copyright-scope.json').read_bytes())['files']
    tool = args.source/'third_party/llvm-build/Release+Asserts/bin/llvm-ar'
    if digest(tool) != manifest['llvm']['llvm-ar']:
        raise ValueError('Unexpected LLVM archiver')
    files = {k[len(BUILD):]: v for k,v in manifest['files'].items() if k.startswith(BUILD)}
    for cmd in manifest['commands']:
        files[cmd[-1]] = manifest['ffmpeg_objects'][Path(cmd[-1]).name]
    graph = edges(out, files)
    if set(files) - graph.keys():
        raise ValueError('Missing rules for linked inputs')
    by_dir = defaultdict(list)
    for i, c in enumerate(report['components']):
        by_dir[c['directory']].append(i)
    rows = {}
    generators = {}
    unresolved = Counter()
    notices = {}
    def include(paths):
        for f in paths:
            if f not in notices:
                data = (args.source/f).read_bytes()
                notices[f] = hashlib.sha256(data).hexdigest()
                dest = args.output.parent/'upstream'/f
                if '..' in Path(f).parts or not dest.is_relative_to(args.output.parent):
                    raise ValueError(f)
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(data)
        return paths
    for path, pin in sorted(files.items()):
        row = rows[path] = dict(sha256=pin)
        rule, deps, gn = graph[path]
        row.update(rule=rule, gn=gn)
        if path.endswith(('.a', '.rlib')):
            row['members'] = archive_members(tool, args.kit/BUILD, path, pin)
            if path.endswith('.a'):
                if row['members'] != deps or not set(deps) <= files.keys():
                    raise ValueError('Archive membership differs: '+path)
                continue
        if not deps:
            unresolved['no-src'] += 1
            continue
        unit = deps[0]
        if unit.startswith('gen/'):
            row['generated'] = unit
            if unit in graph:
                rule_id, inputs, file = graph[unit]
                key = hashlib.sha256(json.dumps(graph[unit]).encode()).hexdigest()
                generators[key] = dict(rule=rule_id, inputs=inputs, gn=file)
                row['generator'] = key
            else:
                unresolved['no-generator'] += 1
        name = unit.removeprefix('../../').removeprefix('gen/')
        row['source'] = unit
        if unit.startswith('../../'):
            unit_path = args.source/name
            row['source_sha256'] = digest(unit_path)
            with unit_path.open('rb') as stream:
                header = stream.read(4096)
            if b'BSD-style license' in header and b'Chromium Authors' in header:
                row['chromium_header'] = by_dir['']
            if b'Mozilla Public License' in header or b'Version: MPL' in header or name.startswith('base/third_party/nspr/'):
                unit_files = [name]
                if unit_path.with_suffix('.h').is_file():
                    unit_files.append(str(Path(name).with_suffix('.h')))
                row['retained_source'] = include(unit_files)
            if b'SPDX-License-Identifier:' in header:
                row['spdx_header'] = [line.decode(errors='replace') for line in
                                      header.splitlines() if b'SPDX-License-Identifier:' in line]
        if name.startswith('pen_browser/'):
            origin = name.split('.mojom')[0]+'.mojom' if 'generated' in row else name
            pb = overlay[origin]
            row.update(project_file=pb, attribution=ownership[pb])
            if digest(args.project/pb) != digest(args.source/origin):
                raise ValueError('Pb source mismatch: '+pb)
            continue
        if name.startswith(('third_party/rust/chromium_crates_io/vendor/', 'third_party/rust-toolchain/')):
            crate, license_name, origins = cargo(args.source, name)
            row.update(crate=crate, cargo_license=license_name, additional=include(origins))
            if name.startswith('third_party/rust-toolchain/'):
                if crate == 'compiler_builtins':
                    row['additional'] += include(['third_party/rust-toolchain/lib/rustlib/src/rust/library/compiler-builtins/LICENSE.txt'])
                row['rust_revision'] = (args.source/'third_party/rust-toolchain/VERSION').read_text().strip()
                continue
            if gn.startswith('obj/third_party/rust/'):
                name = gn[4:]
            elif crate == 'cxx':
                name = 'third_party/rust/cxx/v1'
            else:
                raise ValueError('Unknown crate target: '+gn)
        elif 'generated' in row and gn.startswith('obj/third_party/') and not name.startswith('third_party/'):
            # Generator output roots (e.g. logging/) need not match their owners.
            name = gn[4:]
        elif name == 'library_loaders/libspeechd.cc':
            name = 'third_party/speech-dispatcher'
        candidates = [str(x) for x in [Path(name), *Path(name).parents] if str(x) != '.']
        for scope in candidates:
            if scope in by_dir:
                row['notices'] = by_dir[scope]
                break
            if scope in EXTRA:
                paths = [scope+'/'+n for n in EXTRA[scope]]
                if scope == 'third_party/libdrm':
                    paths.append(name)
                row['additional'] = include(paths)
                break
        if name.count('third_party/') > 1:
            sub = name.rsplit('third_party/',1)
            base = sub[0]+'third_party/'+sub[1].split('/')[0]
            local = [str(t.relative_to(args.source)) for t in sorted((args.source/base).glob('LICENSE*')) if t.is_file()]
            if local:
                row['nested'] = include(local)
        if not row.get('notices') and not row.get('additional'):
            if 'third_party' in name.split('/'):
                unresolved[name] += 1
            else:
                row['notices'] = by_dir['']
                row['basis'] = 'chromium-root'
    for path, row in rows.items():
        if path.endswith('.a'):
            row['notices'] = sorted({i for member in row['members'] for i in rows[member].get('notices',[])})
            row['additional'] = sorted({i for member in row['members'] for field in ('additional','nested')
                                        for i in rows[member].get(field,[])})
    external = trace_inputs(rows, args.trace, manifest)
    sysroot = external_sources(external, args.source, by_dir)
    covered = {k for k, v in rows.items() if 'direct' in v or 'extracted' in v}
    covered.update(m for k,v in rows.items() if k.endswith('.a') for m in v['members'])
    if covered != {k for k in files if k.endswith('.o')}:
        raise ValueError('Unaccounted object file')
    if unresolved:
        raise ValueError(str(unresolved.most_common(10)))
    args.output.write_text(json.dumps(dict(chromium=manifest['chromium'], kit_sha256=digest(args.kit/'relink.json'),
                                           external=external, sysroot_index=sysroot, generators=generators, amr=manifest['amr_sha256'], components=report['components'],
                                           rows=rows, original_notices=notices, unresolved=unresolved),separators=(',',':')))
    print(len(rows),Counter(v.get('rule') for v in rows.values()).most_common(12),unresolved.most_common(45))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('kit', 'source', 'amr', 'output', 'project', 'trace'):
        parser.add_argument('--'+key, required=True, type=Path)
    main(parser.parse_args())

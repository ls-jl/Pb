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
"""Archive the actual verified merged source, never a sparse Git archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile

OMIT = {'.git', '__pycache__'}
PRIVATE = {'.netrc', '.git-credentials', '.env', 'browser-log-upload.json'}


def regular_files(root):
    for folder, dirs, names in os.walk(root, followlinks=False):
        base = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in OMIT and not (base == root and d == 'out')
                         and not (base == root/'build/linux' and d.endswith('-sysroot')))
        for name in sorted(names + [d for d in dirs if (base/d).is_symlink()]):
            path = base/name
            if name in OMIT: continue
            rel = path.relative_to(root).as_posix()
            if name in PRIVATE:
                raise ValueError('Unexpected private input: '+rel)
            if path.is_symlink():
                target = path.resolve(strict=False)
                if not target.is_relative_to(root) or target.is_relative_to(root/'out'):
                    raise ValueError('External or directory source alias: '+rel)
            elif not path.is_file():
                raise ValueError('Special source input: '+rel)
            yield rel, path


def collect(source, output, manifest):
    source = source.resolve(strict=True)
    if output.exists() or manifest.exists() or output.resolve().is_relative_to(source):
        raise ValueError('New external output required')
    revision=subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True,
                                     env=dict(os.environ,GIT_DISCOVERY_ACROSS_FILESYSTEM='1')).strip()
    rows = {}
    with output.open('xb') as f:
        zstd = subprocess.Popen(['zstd','-q','-T2','-c'], stdin=subprocess.PIPE, stdout=f)
        try:
            with tarfile.open(fileobj=zstd.stdin, mode='w|') as tar:
                for rel,path in regular_files(source):
                    size = path.lstat().st_size if path.is_symlink() else path.stat().st_size
                    entry = tarfile.TarInfo('source/'+rel)
                    if path.is_symlink():
                        link=os.path.relpath(path.resolve(strict=False),path.parent)
                        entry.type=tarfile.SYMTYPE;entry.linkname=link
                        tar.addfile(entry)
                        rows[rel]=dict(link=link)
                        continue
                    entry.size = size
                    entry.mode = 0o755 if os.access(path,os.X_OK) else 0o644
                    with path.open('rb') as data:
                        pin = hashlib.file_digest(data,'sha256').hexdigest()
                        data.seek(0)
                        tar.addfile(entry,data)
                    if path.stat().st_size != size:
                        raise ValueError('Source changed during archive: '+rel)
                    rows[rel] = dict(sha256=pin, bytes=size)
                    if len(rows)%25000==0:
                        print('source files',len(rows),flush=True)
            zstd.stdin.close()
            if zstd.wait():
                raise ValueError('Compression failed')
        except BaseException:
            zstd.stdin.close()
            zstd.terminate();zstd.wait()
            output.unlink(missing_ok=True)
            raise
    result=dict(schema=1, scope='Existing merged checkout, excluding VCS, pycache, root out and downloadable build/linux sysroots',
                root_revision=revision,
                files=rows, source_complete_claim=False)
    manifest.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    return result


def verify(archive, manifest):
    expected=json.loads(manifest.read_bytes())['files']
    seen=set()
    process=subprocess.Popen(['zstd','-qdc','--',archive],stdout=subprocess.PIPE)
    try:
        with tarfile.open(fileobj=process.stdout,mode='r|') as tar:
            for entry in tar:
                if not entry.name.startswith('source/') or not (entry.isfile() or entry.issym()):
                    raise ValueError('Unexpected archive entry')
                rel=entry.name[len('source/'):]
                if '..' in Path(rel).parts or rel not in expected or rel in seen:
                    raise ValueError('Unexpected/duplicate snapshot path')
                if entry.issym():
                    if expected[rel] != dict(link=entry.linkname):
                        raise ValueError('Changed source alias')
                    seen.add(rel);continue
                data=tar.extractfile(entry)
                if (entry.size!=expected[rel]['bytes'] or
                    hashlib.file_digest(data,'sha256').hexdigest()!=expected[rel]['sha256']):
                    raise ValueError('Snapshot differs: '+rel)
                seen.add(rel)
        if seen!=expected.keys() or process.wait()!=0:
            raise ValueError('Incomplete source snapshot')
    finally:
        process.stdout.close()
        if process.poll() is None:process.terminate();process.wait()
    return len(seen)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--verify',action='store_true')
    a=p.parse_args()
    if a.verify:print('verified source files',verify(a.archive,a.manifest))
    else:
        if a.source is None:p.error('--source is required for collection')
        result=collect(a.source,a.archive,a.manifest)
        print('collected source files',len(result['files']))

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
"""Explicit source-built RGA output candidate; not an ordinary/default promotion."""
from pathlib import Path
import hashlib
import json
import stat

from rga_source import SPEC, LOCK, require, source_path, verify_candidate, verify_source_archive

VERSION='rga-copy-v1'
LIBRARY='libexec/rga/librga.so.2'


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def payload(spec):
    result={'lib/librga.so.2':LIBRARY,
            'share/sources/librga-source.tar.gz':'share/sources/rga/librga-source.tar.gz'}
    for name in spec['notices']:
        result['licenses/rga/'+name]='share/licenses/rga/'+name+('.txt' if name.endswith('.h') else '')
    return result


def verify_build(build,candidate):
    source=verify_candidate(candidate);candidate=Path(candidate).resolve(strict=True)
    info=build.get('rga_output')
    require(isinstance(info,dict) and info.get('version')==VERSION and
        info.get('manifest_sha256')==digest(candidate/'rga-manifest.json'),'Unbound RGA backend source manifest')
    require(info.get('input_fingerprint')==source['input_fingerprint'] and
        info.get('library_sha256')==source['files']['lib/librga.so.2'],'RGA backend/library build mismatch')
    command=build.get('compile_command')
    require(isinstance(command,list) and all(isinstance(v,str) for v in command),'Invalid RGA backend command')
    require(command.count('-DPEN_RGA_OUTPUT_TRIAL')==1 and '-I'+str(candidate/'include/rga') in command,
        'RGA backend missing explicit source/header selection')
    for name in ('pen-rga-output.c','pen-backend.c'):
        require(sum(arg.endswith('/'+name) for arg in command)==1,'Missing/duplicate RGA backend translation unit')
    require(isinstance(build.get('backend_dependency_inputs'),dict) and
        any(name.endswith('/include/rga/im2d.h') for name in build['backend_dependency_inputs']),'Missing RGA header dependency')
    return source


def verify_runtime(root,manifest):
    root=Path(root);version=manifest.get('rga_output');marker=root/'rga-output'
    require(version in (None,VERSION),'Unknown RGA output version')
    require(not marker.is_symlink() and marker.exists()==bool(version),'RGA output marker mismatch')
    if not version:
        require(not (root/LIBRARY).exists() and not (root/LIBRARY).is_symlink(),'Unmarked RGA output library')
        return
    require(manifest.get('engine')=='pen_browser' and manifest.get('distribution_variant')=='gpu-private',
        'RGA output requires the explicit GPU candidate')
    require(manifest['platform']['available']=='cooperative' and manifest.get('wayland_sync_file') is True,
        'RGA output requires cooperative explicit synchronization')
    info=marker.lstat()
    require(stat.S_ISREG(info.st_mode) and not info.st_mode&0o7022 and info.st_size==len(VERSION)+1,
        'Unsafe RGA output marker')
    require(marker.read_text()==VERSION+'\n','Invalid RGA output marker')
    source=manifest['rga_output_inputs']
    require(source['kind']=='rga_source_candidate_v1','Invalid RGA source candidate kind')
    require(source['source_spec_sha256']==digest(SPEC) and source['source_lock_sha256']==digest(LOCK),'Changed RGA source authority')
    require(source.get('source')==json.loads(SPEC.read_text()),'RGA declared source differs from authority')
    build=manifest['platform']['build'];info=build['rga_output']
    require(info['version']==VERSION,'RGA backend version mismatch')
    require(info['input_fingerprint']==source['input_fingerprint'] and info['library_sha256']==source['files']['lib/librga.so.2'],
        'RGA backend/library mismatch')
    require(build['compile_command'].count('-DPEN_RGA_OUTPUT_TRIAL')==1,'RGA backend is not explicitly selected')
    for name,target in payload(json.loads(SPEC.read_text())).items():
        p=source_path(root,target)
        require(not p.stat().st_mode&0o7022 and digest(p)==source['files'][name],'Changed/unsafe RGA runtime payload')
    verify_source_archive(root/'share/sources/rga/librga-source.tar.gz',json.loads(LOCK.read_text())['files'])


def verify_launch(manifest,gpu,diagnostic,timeout):
    version=manifest.get('rga_output')
    require(version in (None,VERSION),'Unknown RGA output version')
    if version:
        require(gpu in ('auto','required') and diagnostic is True and type(timeout) is int and 15<=timeout<=600,
            'RGA output requires explicit bounded GPU diagnostics')

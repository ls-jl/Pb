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
"""Read-only validation for the independent official-API encoder candidate."""
import hashlib
import json
import re
import subprocess
from pathlib import Path
from mpp_license import MPP_NOTICES, verify_notices

ENCODER_ABI_VERSION=2
ENCODER_SONAME='libpen_mpp_encoder.so.2'


def runtime_encoder_library(manifest,*,current=False):
    """Old immutable runtimes remain inspectable, never newly packageable."""
    encoder=manifest.get('mpp_encoder_inputs')
    if encoder is None:return None
    assert isinstance(encoder,dict) and encoder,'Invalid native encoder capability'
    inputs=encoder.get('inputs',{})
    assert isinstance(inputs,dict),'Invalid encoder inputs'
    version=inputs.get('encoder_abi_version',1)
    allowed=(ENCODER_ABI_VERSION,) if current else (1,ENCODER_ABI_VERSION)
    assert type(version) is int and version in allowed,'Unsupported encoder ABI'
    return f'libpen_mpp_encoder.so.{version}'


def verify_encoder_soname(path):
    dynamic=subprocess.check_output(['readelf','--dynamic','--wide',str(path)],
        text=True,stdin=subprocess.DEVNULL)
    assert re.findall(r'\(SONAME\)[^\n]*\[([^\]]+)\]',dynamic)==[ENCODER_SONAME],'Encoder SONAME mismatch'


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def verify_encoder(directory,project=None):
    directory=Path(directory).resolve(strict=True)
    project=Path(project) if project else Path(__file__).resolve().parent
    manifest=json.loads((directory/'encoder-manifest.json').read_text())
    inputs=manifest['inputs']
    assert inputs['kind']=='native-production-mpp-encoder'
    assert type(inputs.get('encoder_abi_version')) is int and inputs['encoder_abi_version']==ENCODER_ABI_VERSION,'Unsupported encoder ABI'
    project_license_sha256=digest(project.parent/'LICENSE')
    assert inputs.get('project_license_sha256')==project_license_sha256,'Missing or stale encoder project license identity'
    assert inputs['mpp_revision']==json.loads((project/'sources.json').read_text())['mpp']['revision']
    expected={'encoder/'+name for name in ('CMakeLists.txt','exports.map','pen_mpp_encoder.cc',
        'pen_mpp_encoder.h','pen_mpp_encoder_limits.h','pen_mpp_encoder_annexb.h')}
    expected.update(('build_mpp_encoder.py','encoder_inputs.py','media-toolchain.cmake','toolchain.cmake','sdk_config.py',
        'tests/mpp_encoder_probe.cc','media/pen_mpp.h'))
    assert set(inputs['source'])==expected,'Incomplete encoder source identity'
    for name,value in inputs['source'].items():
        assert digest(project/name)==value,'Stale encoder input: '+name
    files={'lib/'+name for name in ('libpen_mpp_encoder.so',ENCODER_SONAME,
        'libpen_mpp_encoder.so.2.0.0','libpen_mpp.so.1','librockchip_mpp.so.1')}
    files.update(('mpp-encoder-probe',*MPP_NOTICES,'licenses/project-LICENSE'))
    verify_notices(manifest['files'],project)
    assert set(manifest['files'])==files,'Unexpected encoder payload'
    assert manifest['files']['licenses/project-LICENSE']==project_license_sha256,'Encoder project license payload differs from current LICENSE'
    assert {p.relative_to(directory).as_posix() for p in directory.rglob('*') if p.is_file()}==files|{'encoder-manifest.json'},'Unlisted encoder payload'
    for name,value in manifest['files'].items():
        path=directory/name
        assert path.resolve().is_relative_to(directory) and digest(path)==value,'Modified encoder payload: '+name
    assert digest(directory.parent/'objects/compile_commands.json')==manifest['compile_commands_sha256']
    for name in ('libpen_mpp_encoder.so',ENCODER_SONAME,'libpen_mpp_encoder.so.2.0.0'):
        verify_encoder_soname(directory/'lib'/name)
    return manifest

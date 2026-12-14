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
"""Exact two-file owner review; never broaden to the surrounding Views integration."""
import hashlib,json,subprocess
from pathlib import Path

RECORD='docs/licensing/capsule-origin-20261214.json'
PATHS={'chromium/embedder/pen_capsule.h','chromium/tests/capsule_test.cc'}
HEADER=(b'// Copyright (c) 2026 ls-jl.\n'
        b'// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative\n'
        b'// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.\n')


def approved(root):
    if __package__:
        from .license_headers import convert
    else:
        from license_headers import convert
    record=json.loads((root/RECORD).read_bytes())
    if (record['schema']!=1 or set(record['files'])!=PATHS or record['author']!='ls-jl'
        or record['expression']!='AGPL-3.0-only OR LicenseRef-Pb-Alternative'):
        raise ValueError('Unexpected capsule ownership scope')
    result={}
    for name,row in record['files'].items():
        old=subprocess.check_output(['git','show',record['base_revision']+':'+name],cwd=root)
        data=(root/name).read_bytes()
        old_body=b''.join(old.splitlines(keepends=True)[3:])
        reviewed=HEADER+old_body
        if (hashlib.sha256(old).hexdigest()!=row['previous_sha256']
            or hashlib.sha256(reviewed).hexdigest()!=row['reviewed_sha256']
            or data!=convert(name,reviewed,'pb-original')[0]
            or hashlib.sha256(old_body).hexdigest()!=row['body_sha256']):
            raise ValueError('Capsule code/header changed beyond reviewed scope: '+name)
        result[name]=hashlib.sha256(data).hexdigest()
    return result

# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
"""Exact two-file owner review; never broaden to the surrounding Views integration."""
import hashlib,json,subprocess
from pathlib import Path

RECORD='docs/licensing/capsule-origin-20261214.json'
PATHS={'chromium/embedder/pen_capsule.h','chromium/tests/capsule_test.cc'}
HEADER=(b'// Copyright (c) 2026 ls-jl.\n'
        b'// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative\n'
        b'// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.\n')


def approved(root):
    record=json.loads((root/RECORD).read_bytes())
    if (record['schema']!=1 or set(record['files'])!=PATHS or record['author']!='ls-jl'
        or record['expression']!='AGPL-3.0-only OR LicenseRef-Pb-Alternative'):
        raise ValueError('Unexpected capsule ownership scope')
    result={}
    for name,row in record['files'].items():
        old=subprocess.check_output(['git','show',record['base_revision']+':'+name],cwd=root)
        data=(root/name).read_bytes()
        old_body=b''.join(old.splitlines(keepends=True)[3:])
        if (hashlib.sha256(old).hexdigest()!=row['previous_sha256'] or not data.startswith(HEADER)
            or hashlib.sha256(data).hexdigest()!=row['reviewed_sha256']
            or data[len(HEADER):]!=old_body
            or hashlib.sha256(old_body).hexdigest()!=row['body_sha256']):
            raise ValueError('Capsule code/header changed beyond reviewed scope: '+name)
        result[name]=row['reviewed_sha256']
    return result

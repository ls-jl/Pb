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
"""Report reviewed binary/configuration evidence, never patent entitlement."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'chromium'))
from ffmpeg_policy import expected_report

PREFIX = 'assets/browser-runtime/'
CONFIG = 'chromium/config/Chrome/linux/arm64/'


def digest(stream):
    return hashlib.file_digest(stream, 'sha256').hexdigest()


def registry(ffmpeg, report):
    def checked(name):
        key = CONFIG + name
        data = (ffmpeg/key).read_bytes()
        if hashlib.sha256(data).hexdigest() != report['dependencies'][key]:
            raise ValueError('Wrong FFmpeg input: ' + key)
        return data.decode('utf-8')

    flags = checked('config_components.h')
    table = checked('libavcodec/codec_list.c')
    entries = re.findall(r'^\s*&ff_(\w+)_(decoder|encoder),\s*$', table, re.M)
    if not entries or len(entries) != table.count('&') or len(set(entries)) != len(entries):
        raise ValueError('Unrecognized FFmpeg registry')
    for name, kind in entries:
        flag = 'CONFIG_' + (name+'_'+kind).upper()
        if not re.search(r'^#define '+flag+r' 1$', flags, re.M):
            raise ValueError('Unconfirmed FFmpeg registration: '+flag)
    return {kind: sorted(n for n, k in entries if k == kind) for kind in ('decoder','encoder')}


def inspect(amr, ffmpeg):
    proof = expected_report(ROOT)
    with amr.open('rb') as stream, zipfile.ZipFile(stream) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError('Duplicate ZIP paths')
        m = json.loads(z.read(PREFIX+'runtime-manifest.json'))
        build = m['engine_build']
        if (build['inputs']['ffmpeg_inputs'] != hashlib.sha256(proof).hexdigest()
                or build['outputs']['pen_browser'] != m['unstripped_content_sha256']):
            raise ValueError('Unreviewed browser build or FFmpeg evidence')
        libs = {}
        for path in ('pen_browser', 'lib/libpen_mpp.so.1', 'lib/libpen_mpp_encoder.so.2'):
            row, = [r for r in m['files'] if r['path'] == path]
            with z.open(PREFIX+path) as f:
                libs[path] = digest(f)
            if libs[path] != row['sha256']:
                raise ValueError('Binary differs: '+path)
        revision = m['direct_mpp_inputs']['inputs']['mpp_revision']
        if (m['mpp_backend'] != 'direct' or type(m['mpp_hevc']) is not bool
                or m['mpp_encoder_inputs']['inputs']['mpp_revision'] != revision):
            raise ValueError('Review MPP configuration')
        stream.seek(0)
        return dict(amr_sha256=digest(stream), engine_sha256=build['outputs']['pen_browser'],
                    chromium=m['source']['revision'], binaries=libs,
                    ffmpeg_proof_sha256=hashlib.sha256(proof).hexdigest(),
                    ffmpeg=registry(ffmpeg, json.loads(proof)), mpp_revision=revision,
                    mpp_hevc_enabled=m['mpp_hevc'],
                    scope='Direct MPP build and FFmpeg registry only; not reachability or patent clearance')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('amr', type=Path)
    parser.add_argument('ffmpeg', type=Path, help='Pinned Chromium third_party/ffmpeg directory')
    args = parser.parse_args()
    print(json.dumps(inspect(args.amr, args.ffmpeg), sort_keys=True, indent=2))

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
"""Bind a completed owned Ninja run to inputs and actual engine bytes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from sdk_config import SDKConfig
import ffmpeg_policy


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def snapshot(root,source,engine):
    assert engine in ('pen_browser','content_shell')
    logs=root/'logs';output=source/'out/dictpen-arm64'
    for name in ('gn','ninja'):
        value=json.loads((logs/(name+'.json')).read_text())
        assert value['state']=='completed' and value['exit_code']==0,'Engine build stage is incomplete: '+name
        assert Path(value['cwd']).resolve()==source.resolve(),'Engine build belongs to another source tree'
        if name=='ninja':assert engine in value['command'],'Engine build targets differ'
    names=(engine,'pen_state','pen-update-verify') if engine=='pen_browser' else (engine,)
    assert all((output/name).is_file() and not (output/name).is_symlink() for name in names), 'Missing engine output or linked replacement'
    inputs={name:digest(path) for name,path in (
        ('source_inputs',logs/'source-inputs.json'),('args_gn',output/'args.gn'),('build_ninja',output/'build.ninja'))}
    if engine=='pen_browser':
        report=logs/'ffmpeg-inputs.json'
        assert report.is_file() and not report.is_symlink() and report.read_bytes()==ffmpeg_policy.expected_report(
            Path(__file__).resolve().parents[1]), 'Missing or changed FFmpeg license audit'
        inputs['ffmpeg_inputs']=digest(report)
        for name,path in (('embedder_inputs',root/'embedder-inputs.json'),('production_dependencies',logs/'pen-browser-deps.json')):
            assert path.is_file() and not path.is_symlink(), 'Missing production embedder inputs'
            inputs[name]=digest(path)
    return dict(engine=engine,source=str(source.resolve()),
        inputs=inputs,
        stage_status={name:digest(logs/(name+'.json')) for name in ('gn','ninja')},
        outputs={name:digest(output/name) for name in names})


def validate_engine_build(root,source,engine):
    path=root/'logs/engine-build.json'
    assert path.is_file() and not path.is_symlink(),'Missing completed engine build provenance; rebuild before assembly'
    recorded=json.loads(path.read_text())
    assert recorded['kind']=='completed_engine_build_v1'
    actual=snapshot(root,source,engine)
    assert all(recorded[key]==value for key,value in actual.items()),'Stale engine build provenance; rebuild before assembly'
    return recorded


def record(root,source,engine,expected_source_sha,started_ns):
    assert type(started_ns) is int and 0<started_ns<=time.time_ns()
    logs=root/'logs';output=source/'out/dictpen-arm64';path=logs/'engine-build.json'
    value=snapshot(root,source,engine)
    assert value['inputs']['source_inputs']==expected_source_sha,'Engine source inputs changed during build'
    assert all((logs/(name+'.json')).stat().st_mtime_ns>=started_ns for name in ('gn','ninja')), \
        'Stage receipts predate the owned build'
    previous=None
    if path.exists():
        assert not path.is_symlink()
        previous=json.loads(path.read_text())
    fresh=(output/engine).stat().st_mtime_ns>=started_ns
    if not fresh:
        assert previous and previous['kind']=='completed_engine_build_v1' and all(
            previous[key]==value[key] for key in ('engine','source','inputs','outputs')), \
            'Unproven no-op engine output; a fresh build or matching previous provenance is required'
    receipt=dict(kind='completed_engine_build_v1',started_ns=started_ns,completed_ns=time.time_ns(),
        primary_relinked=fresh,previous_receipt_sha256=digest(path) if previous else None,**value)
    project=Path(__file__).resolve().parents[1]
    receipt['producer_inputs']={name:digest(project/name) for name in ffmpeg_policy.PRODUCERS}
    fd,name=tempfile.mkstemp(prefix='.engine-build-',suffix='.tmp',dir=logs)
    try:
        with os.fdopen(fd,'w') as stream:
            json.dump(receipt,stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
        os.replace(name,path)
        directory=os.open(logs,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory)
        finally:os.close(directory)
    finally:
        if Path(name).exists():Path(name).unlink()
    return validate_engine_build(root,source,engine)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=SDKConfig().root)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--engine',choices=('pen_browser','content_shell'),required=True)
    parser.add_argument('--expected-source-sha',required=True)
    parser.add_argument('--started-ns',type=int,required=True)
    args=parser.parse_args()
    subprocess.run([sys.executable,str(Path(__file__).with_name('verify_source.py')),str(args.source)],check=True)
    result=record(args.root,args.source,args.engine,args.expected_source_sha,args.started_ns)
    print(json.dumps(result,indent=2))

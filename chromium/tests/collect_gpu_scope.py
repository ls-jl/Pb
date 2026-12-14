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
"""Read actual owned mappings; command-line scope alone is never acceptance."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess


def classify(command, executable):
    if executable.endswith('/weston'):
        return 'weston'
    if executable.endswith('/libexec/pen-vis-copy'):
        return 'visibility-copy'
    if executable.endswith('/libexec/pen-alpha-reader'):
        return 'visibility-reader'
    match = re.search(r'(?:^|\s)--type=([^\s]+)', command)
    if match:
        kind = match[1]
        return 'gpu' if kind == 'gpu-process' else kind
    return 'browser'


def checked_mappings(raw):
    # File paths escape LF, but old Android anon-name pointers do not. Only
    # join explicitly opened anonymous names; never discard malformed records.
    rows=(raw[:-1] if raw.endswith('\n') else raw).split('\n')
    header=re.compile(r'^[0-9a-fA-F]+-[0-9a-fA-F]+[ \t]+[r-][w-][x-][ps][ \t]+'
        r'(?P<offset>[0-9a-fA-F]+)[ \t]+(?P<device>[0-9a-fA-F]+:[0-9a-fA-F]+)[ \t]+'
        r'(?P<inode>[0-9]+)(?:[ \t]+(?P<name>.*))?$')
    result=[];pending=None
    for line in rows:
        match=header.fullmatch(line)
        if pending is not None:
            if match or re.match(r'^[0-9a-fA-F]+-[0-9a-fA-F]+\s+',line):
                raise ValueError('New mapping inside unterminated anonymous name')
            pending+='\n'+line
            if len(pending)>4096:raise ValueError('Unbounded anonymous mapping name')
            if line.endswith(']'):result.append(pending);pending=None
            continue
        if match is None:
            raise ValueError('Missing or unreadable process maps are not an empty library set')
        name=match['name'] or ''
        if name.startswith('[anon:') and not name.endswith(']'):
            if int(match['offset'],16) or int(match['inode']) or any(int(v,16) for v in match['device'].split(':')):
                raise ValueError('Multiline name on a file-backed mapping')
            pending=line
        else:result.append(line)
    if pending is not None or not result:
        raise ValueError('Missing or unreadable process maps are not an empty library set')
    return result


def process_identity(raw):
    if ')' not in raw:raise ValueError('Missing process identity')
    fields=raw[raw.rfind(')')+2:].split()
    if len(fields)<20 or not fields[19].isdecimal():raise ValueError('Malformed process identity')
    return {'birth':fields[19],'state':fields[0]}


def collect_rows(adb,runtime,observations,invalid_maps=None,mapping_reader=None):
    rows=[]
    for pid in adb('pidof pen_browser content_shell weston pen-vis-copy pen-alpha-reader').split():
        if not pid.isdecimal():raise ValueError('Invalid PID')
        try:
            executable=adb('readlink /proc/'+pid+'/exe')
        except subprocess.CalledProcessError as error:
            if error.returncode!=1:raise
            # A released camera/audio utility can exit after pidof. Only a
            # separately confirmed missing process may leave the live census.
            presence=adb('if test -d /proc/'+pid+'; then echo present; '
                'elif test -x /proc -a -d /proc/self; then echo absent; else exit 70; fi')
            if presence!='absent':raise
            observations.append(dict(pid=int(pid),phase='exited_before_identity',proc_directory_absent=True))
            continue
        if not executable:raise ValueError('Unreadable executable for census pid='+pid)
        if not executable.startswith(runtime.rstrip('/')+'/'):continue
        before=process_identity(adb('cat /proc/'+pid+'/stat'))
        if before['state']=='Z':continue
        command=adb("tr '\\000' ' ' < /proc/"+pid+'/cmdline')
        role=classify(command,executable)
        raster_switches=re.findall(r'(?:^|\s)--num-raster-threads(?:=([^\s]*))?(?=\s|$)',command)
        observation={'pid':int(pid),'role':role,'before':before,'phase':'maps'}
        observations.append(observation)
        if mapping_reader is not None:
            paths,metadata=mapping_reader(pid,before['birth'],executable)
            observation['mapping_snapshot']=metadata
            mappings=None
        else:paths=None
        raw=adb('cat /proc/'+pid+'/maps') if mapping_reader is None else ''
        if mapping_reader is None:
            observation.update(map_characters=len(raw),lf_records=len((raw[:-1] if raw.endswith('\n') else raw).split('\n')),
                legacy_splitlines_records=len(raw.splitlines()),filename_separators={hex(ord(c)):raw.count(c)
                    for c in '\v\f\x1c\x1d\x1e\x85\u2028\u2029' if c in raw})
        try:
            if mapping_reader is None:mappings=checked_mappings(raw)
        except ValueError as error:
            if invalid_maps is not None:invalid_maps(pid,raw,observation)
            # Keep bounded structural evidence without recording mapped filenames.
            invalid=[(index,line) for index,line in enumerate((raw[:-1] if raw.endswith('\n') else raw).split('\n'))
                if not re.match(r'^[0-9a-fA-F]+-[0-9a-fA-F]+\s+[rwxps-]{4}\s+',line)]
            observation['invalid_map_records']={'count':len(invalid),'examples':[
                {'index':index,'characters':len(line),'prefix':line[:64].split('/',1)[0]}
                for index,line in invalid[:4]]}
            try:observation['after']=process_identity(adb('cat /proc/'+pid+'/stat'))
            except (ValueError,subprocess.SubprocessError):observation['after_unavailable']=True
            raise ValueError('Unreadable mappings for pid='+pid+' role='+role+' birth='+before['birth']) from error
        if mapping_reader is None:
            observation.update(parsed_records=len(mappings),multiline_anon_records=sum('\n' in row for row in mappings))
        observation['phase']='smaps'
        values={}
        for line in adb('cat /proc/'+pid+'/smaps_rollup').splitlines():
            key,_,value=line.partition(':')
            if key in ('Pss','SwapPss','Private_Clean','Private_Dirty'):values[key]=int(value.split()[0])
        observation['phase']='identity'
        after=process_identity(adb('cat /proc/'+pid+'/stat'));observation['after']=after
        if after['birth']!=before['birth'] or after['state'] in ('Z','X','T','t'):
            raise ValueError('Process identity/liveness changed during sample: pid='+pid+' role='+role+
                ' before_birth='+before['birth']+' after_birth='+after['birth']+' state='+after['state'])
        if set(values)!={'Pss','SwapPss','Private_Clean','Private_Dirty'} or any(v<0 for v in values.values()):
            raise ValueError('Incomplete process memory sample: pid='+pid+' role='+role)
        if paths is None:
            mali=sorted({line.split()[-1] for line in mappings
                if '/gpu/mali/' in line or re.search(r'/libmali[.-]',line)})
            video=sorted({line.split()[-1] for line in mappings if re.search(r'/lib(?:v4l-rkmpp|rockchip_mpp|pen_mpp)\.so',line)})
        else:
            files=[p for p in paths if p.startswith('/') and not p.startswith('/memfd:')]
            mali=sorted({p for p in files if '/gpu/mali/' in p or re.search(r'/libmali[.-]',p)})
            video=sorted({p for p in files if re.search(r'/lib(?:v4l-rkmpp|rockchip_mpp|pen_mpp)\.so',p)})
        rows.append({'pid':int(pid),'birth':before['birth'],'role':role,'mali_maps':mali,
            'raster_threads':int(raster_switches[0]) if len(raster_switches)==1 and raster_switches[0] in tuple('12345678') else None,
            'private_video_maps':video,'memory_kb':values})
        observation['phase']='verified'
    return rows


def write_observation(path,payload):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as stream:json.dump(payload,stream,indent=2);stream.write('\n')


def validate(rows, scope, runtime=None):
    if scope not in ('global', 'scoped', 'cpu', 'cpu-vpu','cpu-vpu-released'):
        raise ValueError('Invalid scope')
    roles = {row['role'] for row in rows}
    required={'browser','renderer','weston'} | (set() if scope=='cpu' else {'gpu'})
    if not required <= roles:
        raise ValueError('No complete live browser/compositor mapping sample')
    for row in rows:
        if scope in ('cpu-vpu','cpu-vpu-released'):
            video=row.get('private_video_maps',[])
            if row['mali_maps'] or any('libv4l-rkmpp.so' in path for path in video):
                raise ValueError('Mali or disputed decoder loaded by CPU/VPU trial: '+row['role'])
            if row['role']!='gpu' and video:
                raise ValueError('MPP escaped its decoder process: '+row['role'])
            if scope=='cpu-vpu-released':
                if not runtime or any(path not in {runtime+'/lib/libpen_mpp.so.1',runtime+'/lib/librockchip_mpp.so.1'} for path in video):
                    raise ValueError('Unapproved library in released CPU/VPU sample')
            elif row['role']=='gpu' and not all(any('/'+name in path for path in video)
                    for name in ('libpen_mpp.so','librockchip_mpp.so')):
                raise ValueError('Direct CPU/VPU decoder libraries missing')
            continue
        if scope=='cpu':
            if row['mali_maps'] or row.get('private_video_maps'):
                raise ValueError('Private GPU/MPP loaded by CPU distribution: '+row['role'])
            continue
        if scope == 'scoped' and row['role'] not in ('gpu', 'weston') and row['mali_maps']:
            raise ValueError('Mali leaked into ' + row['role'])
        if row['role'] in ('gpu', 'weston') and not row['mali_maps']:
            raise ValueError('Requested GPU process is missing Mali mappings')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--serial', required=True)
    parser.add_argument('--runtime', required=True)
    parser.add_argument('--scope', choices=('global', 'scoped', 'cpu', 'cpu-vpu','cpu-vpu-released'), required=True)
    parser.add_argument('--observation-file',type=Path,help='Exclusive private host-side PID/read-phase evidence, also on failure')
    parser.add_argument('--map-probe',help='Explicit owned native map_files reader; never falls back to anonymous text')
    parser.add_argument('--map-probe-sha256',help='Verified diagnostic reader identity')
    args = parser.parse_args()
    if not args.runtime.startswith('/userdisk/') or '..' in args.runtime.split('/'):
        parser.error('Explicit bundle runtime required')
    if args.observation_file and (not args.observation_file.parent.is_dir() or args.observation_file.exists() or args.observation_file.is_symlink()):
        parser.error('Observation file must be new in an existing directory')

    def adb(command):
        return subprocess.check_output(['adb', '-s', args.serial, 'shell', command],
                                       stdin=subprocess.DEVNULL,
                                       text=True, encoding='utf-8', errors='surrogateescape',
                                       timeout=15).replace('\r', '').strip()

    if adb('uname -m') != 'aarch64':
        raise SystemExit('Refusing non-ARM64 device')
    observation={'kind':'owned_gpu_scope_observation','scope':args.scope,'completed':False,'processes':[]}
    mapping_reader=None
    if args.map_probe or args.map_probe_sha256:
        from native_map_snapshot import snapshot_paths
        from remote_shell import checked_shell
        if not (args.map_probe and re.fullmatch(r'/userdisk/pen-[A-Za-z0-9_.-]+/proc-maps',args.map_probe) and
                args.map_probe_sha256 and re.fullmatch('[0-9a-f]{64}',args.map_probe_sha256)):
            parser.error('Explicit owned probe and SHA256 are required together')
        def checked(command):
            return checked_shell(command,lambda wrapped:subprocess.check_output(['adb','-s',args.serial,'shell',wrapped],
                stdin=subprocess.DEVNULL,text=True,timeout=15).replace('\r','')).strip()
        mapping_reader=lambda pid,birth,exe:snapshot_paths(checked,args.map_probe,pid,birth,exe)
        observation['mapping_reader']=dict(kind='native-map-files-v1',sha256=args.map_probe_sha256)
    def preserve_invalid_maps(pid,raw,item):
        if not args.observation_file:return
        path=args.observation_file.with_name(args.observation_file.stem+'-pid'+pid+'.maps')
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as stream:stream.write(raw.encode('utf-8','surrogateescape'))
        item['invalid_maps_file']=path.name
    try:
        if mapping_reader is not None:
            assert checked('sha256sum '+shlex.quote(args.map_probe)).split()[0]==args.map_probe_sha256
        rows=collect_rows(adb,args.runtime.rstrip('/'),observation['processes'],preserve_invalid_maps,mapping_reader)
        validate(rows,args.scope,args.runtime.rstrip('/'))
        observation['completed']=True
    except (ValueError,AssertionError,subprocess.SubprocessError) as error:
        observation['error_type']=type(error).__name__
        raise
    finally:
        if args.observation_file:write_observation(args.observation_file,observation)
    print(json.dumps({'scope': args.scope, 'processes': rows,
                     'limits': ['Mappings prove loader scope, not GPU composition or decode.',
                                'Shared mapping sizes must not be summed as private savings.']}, indent=2))

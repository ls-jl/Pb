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
"""Fixed g29 browser experiment; never an alternate normal vendor allowlist."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess

import mali_inputs as helpers

PROJECT=Path(__file__).resolve().parents[1]
PROFILE='g29p1-gles-browser-experiment-v1'
PIN='licenses/mali/candidates/g29p1-gles/source.json'
RECEIPT='gpu/mali/experiment-build.json'
MARKER='mali-driver-experiment'


def require(value, reason):
    if not value:raise ValueError('Mali experiment: '+reason)


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def encoded(value):return (json.dumps(value,indent=2,sort_keys=True)+'\n').encode()


def sources(project=None):
    project=Path(project or PROJECT)
    names=helpers.SOURCES | {PIN,'chromium/mali_experiment.py','chromium/scripts/build_mali_candidate.py',
                             'chromium/sdk_config.py'}
    return {name:digest(project/name) for name in sorted(names)}


def pin(project=None):
    project=Path(project or PROJECT)
    value=json.loads((project/PIN).read_bytes())
    require(value.get('profile')=='g29p1-gles-experimental' and
            value.get('hardware_accepted') is False and value.get('normal_package_allowed') is False,
            'changed experimental vendor policy')
    return value


def vendor(driver, project=None):
    project=Path(project or PROJECT)
    spec=importlib.util.spec_from_file_location('pen_fixed_mali_candidate',project/'chromium/scripts/build_mali_candidate.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module.vendor(driver,project)


def _file(root,name):
    path=Path(root).absolute()/name
    require(path.resolve(strict=True)==path and path.is_file(),'linked or missing payload: '+name)
    return path


def payload_files(record,project=None):
    project=Path(project or PROJECT);pinned=pin(project)
    return {'gpu/mali/lib/libmali.so.1':pinned['sha256'],
        **record['outputs'],
        **{'share/licenses/mali/'+name:sha for name,sha in pinned['notices'].items()},
        'share/licenses/mali/source.json':digest(project/PIN),
        'share/licenses/mali/WRAPPERS-LICENSE.txt':digest(project/'LICENSE'),
        MARKER:hashlib.sha256((PROFILE+'\n').encode()).hexdigest(),
        RECEIPT:hashlib.sha256(encoded(record)).hexdigest()}


def validate_record(record,project=None):
    """Metadata-only package binding; full payload/tool/header checks are below."""
    project=Path(project or PROJECT);pinned=pin(project)
    require(type(record) is dict and set(record)=={'kind','normal_package_allowed','sources','vendor',
        'compiler','linker','configuration','commands','outputs'},'invalid build receipt')
    require(record['kind']==PROFILE and record['normal_package_allowed'] is False,'ordinary promotion is forbidden')
    require(record['sources']==sources(project),'stale helper sources')
    require(record['vendor']==dict(pin=pinned,source_sha256=digest(project/PIN)),'vendor source/notices mismatch')
    sha=lambda v:type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None
    for name in ('compiler','linker'):
        tool=record[name]
        require(type(tool) is dict and set(tool)=={'path','resolved_path','sha256','version'} and
            all(type(tool[k]) is str and Path(tool[k]).is_absolute() for k in ('path','resolved_path')) and
            sha(tool['sha256']) and type(tool['version']) is str and tool['version'],'invalid tool metadata')
    config=record['configuration']
    require(type(config) is dict and set(config)=={'build_root','gcc_toolchain','sysroot','driver'} and
        all(type(v) is str and Path(v).is_absolute() for v in config.values()),'invalid compiler configuration')
    require(set(record['commands'])==set(helpers.HELPERS) and
        set(record['outputs'])=={helpers._output_path(n) for n in helpers.HELPERS},'incomplete helper inventory')
    for name,source in helpers.HELPERS.items():
        row=record['commands'][name]
        require(type(row) is dict and set(row)=={'compile','link','compile_depfile','link_depfile',
            'compile_inputs','link_inputs'},'invalid command receipt')
        compile_cmd,link=helpers._commands(config,record['compiler'],record['linker'],name,project=project)
        require(row['compile']==compile_cmd and row['link']==link,'changed helper compiler/linker command')
        require(all(type(row[k]) is dict and row[k] for k in ('compile_inputs','link_inputs')) and
                all(type(row[k]) is str for k in ('compile_depfile','link_depfile')),'invalid dependency receipt')
        require(set(row['compile_inputs'])==helpers._dependency_names(row['compile_depfile']) and
            set(row['link_inputs'])|{compile_cmd[-1]}==helpers._dependency_names(row['link_depfile']) and
            row['compile_inputs'].get(str(project/source))==record['sources'][source] and
            all(sha(v) for k in ('compile_inputs','link_inputs') for v in row[k].values()) and
            sha(record['outputs'][helpers._output_path(name)]),'incomplete helper dependencies')
        if name!='libpen-mali-gbm-compat.so':
            require(row['link_inputs'].get(config['driver'])==pinned['sha256'],'unbound vendor link')
    return record


def collect(root,project=None):
    project=Path(project or PROJECT)
    raw=_file(root,RECEIPT).read_bytes();record=json.loads(raw)
    require(raw==encoded(record),'noncanonical build receipt')
    validate_record(record,project)
    require(vendor(Path(record['configuration']['driver']),project)==record['vendor'],'changed driver input')
    for key in ('compiler','linker'):
        require(helpers._tool(record[key]['path'])==record[key],'changed tool input')
    for name,source in helpers.HELPERS.items():
        row=record['commands'][name]
        for key in ('compile_inputs','link_inputs'):
            require(row[key]=={p:digest(p) for p in row[key]},'changed header/link input')
        command=row['compile']
        dependencies=subprocess.check_output([*command[:command.index('-MD')],'-M','-MT','pen-inputs',
            str(project/source)],text=True,env=helpers._environment(),stdin=subprocess.DEVNULL,timeout=30)
        require(helpers._dependencies(dependencies)==row['compile_inputs'],'missing compiler header dependency')
    files=payload_files(record,project)
    for name,expected in files.items():require(digest(_file(root,name))==expected,'changed payload: '+name)
    require({p.name for p in (Path(root)/'gpu/mali/lib').iterdir()}==
        {'libmali.so.1','libEGL.so.1','libGLESv2.so.2','libgbm.so.1','libpen-mali-gbm-compat.so'},
        'mixed vendor libraries')
    require(not (Path(root)/helpers.HELPER_RECEIPT).exists(),'mixed normal and experimental helper receipts')
    return dict(kind=PROFILE,grant='conditional-redistribution',source=pin(project),helper_build=record,
        normal_package_allowed=False,kernel_modules_covered=False,whole_runtime_release_accepted=False,files=files)


def verify_manifest(manifest,project=None):
    report=manifest.get('mali_redistribution');launcher=manifest.get('launcher_inputs',{})
    require(manifest.get('distribution_variant')=='gpu-private' and manifest.get('engine')=='pen_browser' and
        manifest.get('platform',{}).get('available')=='cooperative' and
        manifest.get('mali_driver_experiment')==PROFILE and launcher.get('mali_driver_experiment')==PROFILE,
        'not an explicit cooperative GPU experiment')
    require(manifest.get('release_accepted') is False,'experimental runtime is not release accepted')
    require(type(report) is dict and set(report)=={'kind','grant','source','helper_build','normal_package_allowed',
        'kernel_modules_covered','whole_runtime_release_accepted','files'} and report['kind']==PROFILE and
        report['grant']=='conditional-redistribution' and report['source']==pin(project) and
        all(report[k] is False for k in ('normal_package_allowed','kernel_modules_covered','whole_runtime_release_accepted')),
        'changed authorization or promotion claim')
    require(manifest.get('gpu_stage_inputs')==report and launcher.get('gpu_stage_inputs')==report,
        'stage/launcher/redistribution mismatch')
    record=validate_record(report['helper_build'],project)
    require(report['files']==payload_files(record,project),'changed payload inventory')
    rows=manifest.get('files',[])
    for name,sha in report['files'].items():
        matches=[r for r in rows if r.get('path')==name]
        require(len(matches)==1 and matches[0].get('sha256')==sha and
            type(matches[0].get('bytes')) is int and matches[0]['bytes']>0,'missing final payload: '+name)
    return record


def verify_runtime(root,manifest,*,enabled=False):
    marked=manifest.get('mali_driver_experiment') is not None
    require(type(enabled) is bool and enabled==marked,'runtime experiment admission must be explicit')
    if not marked:
        require(not (Path(root)/MARKER).exists() and not (Path(root)/RECEIPT).exists(),
            'unmarked experimental payload')
        return False
    verify_manifest(manifest)
    require(collect(root)==manifest['mali_redistribution'],'payload differs from bound experiment')
    return True


def verify_launch(manifest,*,enabled,diagnostics,capture,touch,timeout,gpu_mode,startup_override,experiment,data_tag):
    from system_heap_inputs import verify_manifest as verify_heap
    verify_heap(manifest)
    marked=manifest.get('mali_driver_experiment') is not None
    require(type(enabled) is bool and enabled==marked,'package experiment admission must be explicit')
    if not marked:
        require(experiment!='driver-default','driver-default requires the pinned g29 experiment')
        return False
    require(manifest['mali_driver_experiment']==PROFILE,'unknown driver experiment')
    require(diagnostics is True and capture is True and touch is True and type(timeout) is int and
        15<=timeout<=900 and gpu_mode=='auto' and startup_override=='' and experiment in ('baseline','driver-default') and
        type(data_tag) is str and re.fullmatch('lab-[a-z0-9][a-z0-9-]{0,47}',data_tag),
        'requires isolated bounded GPU diagnostics with a fixed sync preset')
    require(manifest.get('engine')=='pen_browser' and manifest.get('distribution_variant')=='gpu-private' and
        manifest.get('platform',{}).get('available')=='cooperative' and
        manifest.get('gpu_kernel_policy') in ('existing-device-only','stock-owned-development-v1') and
        manifest.get('gpu_owner_protocol')=='native-v1','invalid native owner configuration')
    require(not any(manifest.get(k) for k in ('diagnostic_gpu_owner','browser_pm_diagnostic','wayland_sync_file',
        'rga_output','visibility_transfer','visibility_reader','visibility_gpu','tile_raster_trial','gbm_allocation_trace',
        'repaint_window_trial_ms','wayland_frame_clock')),'keep driver A/B separate from other experiments')
    return True


def build(driver,output,compiler='clang-18',linker='ld.lld-18'):
    from sdk_config import SDKConfig
    config=SDKConfig();output=Path(output).absolute();driver=Path(driver).absolute()
    original=vendor(driver)
    require(not output.exists() and not output.is_symlink(),'use a fresh output directory')
    record=dict(kind=PROFILE,normal_package_allowed=False,sources=sources(),vendor=original,
        compiler=helpers._tool(compiler),linker=helpers._tool(linker),configuration=dict(build_root=str(output),
        gcc_toolchain=str(config.gcc),sysroot=str(config.sysroot),driver=str(driver)),commands={},outputs={})
    output.mkdir(parents=True);(output/'inputs').mkdir()
    for name in helpers.HELPERS:
        cc,ld=helpers._commands(record['configuration'],record['compiler'],record['linker'],name)
        subprocess.run(cc,check=True,env=helpers._environment(),timeout=60)
        subprocess.run(ld,check=True,env=helpers._environment(),timeout=60)
        compile_text=(output/'inputs'/(name+'.compile.d')).read_text()
        link_text=(output/'inputs'/(name+'.link.d')).read_text()
        linked=helpers._dependencies(link_text);del linked[cc[-1]]
        record['commands'][name]=dict(compile=cc,link=ld,compile_depfile=compile_text,link_depfile=link_text,
            compile_inputs=helpers._dependencies(compile_text),link_inputs=linked)
        destination=output/helpers._output_path(name);destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(output/name,destination);destination.chmod(0o755 if name=='pen-gpu-probe' else 0o644)
        record['outputs'][helpers._output_path(name)]=digest(destination)
    shutil.copyfile(driver,output/'gpu/mali/lib/libmali.so.1')
    for name in original['pin']['notices']:
        destination=output/'share/licenses/mali'/name;destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(PROJECT/'licenses/mali'/name,destination)
    shutil.copyfile(PROJECT/PIN,output/'share/licenses/mali/source.json')
    shutil.copyfile(PROJECT/'LICENSE',output/'share/licenses/mali/WRAPPERS-LICENSE.txt')
    (output/MARKER).write_text(PROFILE+'\n')
    require(sources()==record['sources'] and vendor(driver)==original,'inputs changed during build')
    (output/RECEIPT).write_bytes(encoded(record))
    subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(output)],check=True,timeout=60)
    report=collect(output)
    print(json.dumps(dict(stage=str(output),kind=report['kind'],normal_package_allowed=False),indent=2))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    options=parser.parse_args();build(options.driver,options.output)

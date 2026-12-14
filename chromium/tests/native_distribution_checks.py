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
"""Actual installed capabilities and process maps, not a GPU preference claim."""
import json
import posixpath
from pathlib import Path
import shlex
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime_policy import features
from encoder_inputs import runtime_encoder_library

def valid_plugin_directory(actual,work):
    return posixpath.normpath(actual)==posixpath.normpath(work+'/disabled-video-plugins')

def check_clean_vpu(shell,runtime,work,evidence):
    q=shlex.quote
    manifest=json.loads(shell('cat '+q(runtime+'/runtime-manifest.json')))
    assert manifest['distribution_variant']=='cpu-clean' and manifest['mpp_backend']=='direct'
    encoder=manifest.get('mpp_encoder_inputs');hevc=manifest.get('mpp_hevc',False)
    encoder_library=runtime_encoder_library(manifest)
    capture=manifest.get('capture_policy','deny')
    assert capture in ('deny','system-ask')
    assert encoder is None or isinstance(encoder,dict) and encoder
    assert type(hevc) is bool
    assert manifest['runtime_features']==features('cpu-clean','direct',bool(encoder),hevc,capture=='system-ask')
    assert manifest['mpp_cpu_output'] is True
    assert shell('test -e '+q(runtime+'/gpu')+' && echo leaked || echo absent').strip()=='absent'
    assert shell('cat '+q(runtime+'/runtime-capabilities')).strip()=='cpu-clean'
    assert shell('cat '+q(runtime+'/mpp-backend')).strip()=='direct'
    assert shell('cat '+q(runtime+'/mpp-cpu-output')).strip()=='shm'
    actual=shell('find '+q(runtime)+' -type f').splitlines()
    for marker,library,enabled,value in (('mpp-encoder','lib/'+encoder_library if encoder_library else None,bool(encoder),'h264'),
            ('mpp-hevc',None,hevc,'main8'),('capture-policy',None,capture=='system-ask','system-ask-v1')):
        assert (runtime+'/'+marker in actual)==enabled,'Installed optional capability marker mismatch'
        if library:assert (runtime+'/'+library in actual)==enabled,'Installed optional codec library mismatch'
        if enabled:assert shell('cat '+q(runtime+'/'+marker)).strip()==value
    assert not any('/gpu/' in name or name.endswith('.ko') or
        posixpath.basename(name).startswith(('libmali','libv4l-rkmpp.so')) or
        posixpath.basename(name) in ('gpu-session.sh','gpu-runtime.sh','gpu-launcher.sh','pen-gpu-probe','run.sh') for name in actual)
    log=shell('cat '+q(work+'/chromium.log'))
    assert 'Pen distribution: variant=cpu-clean hardware_video=direct-mpp-candidate' in log
    assert shell('cat '+q(work+'/gpu-profile')).strip() in ('cpu-off','cpu-unavailable')
    scope=evidence['media_gpu_scope']
    owner=next(row for row in scope['processes'] if row['role']=='browser')
    plugin=shell("tr '\\000' '\\n' < /proc/"+str(owner['pid'])+"/environ | sed -n 's/^LIBV4L2_PLUGIN_DIR=//p'").strip()
    assert valid_plugin_directory(plugin,work)
    assert shell('stat -c %a '+q(plugin)).strip()=='700'
    assert shell('find '+q(plugin)+' -mindepth 1 -maxdepth 1 | wc -l').strip()=='0'
    evidence['clean_vpu_distribution']={'variant':'cpu-clean','installed_gpu_payload':False,
        'native_supervisor':True,'empty_private_plugin_directory':True,'public_release_accepted':False}

def check_clean_cpu(endpoint,shell,serial,runtime,work,evidence):
    from cdp_client import Client,get_json
    q=shlex.quote
    assert shell('cat '+q(runtime+'/runtime-capabilities')).strip()=='cpu-clean'
    assert shell('test -e '+q(runtime+'/gpu')+' && echo leaked || echo absent').strip()=='absent'
    assert 'Pen distribution: variant=cpu-clean hardware_video=software-only' in shell('cat '+q(work+'/chromium.log'))
    assert shell('cat '+q(work+'/gpu-profile')).strip() in ('cpu-off','cpu-unavailable')
    browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
    try:gpu=browser.call('SystemInfo.getInfo')['gpu']
    finally:browser.close()
    assert gpu['featureStatus']['gpu_compositing']=='disabled_software',gpu['featureStatus']
    scope=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
        '--serial',serial,'--runtime',runtime,'--scope','cpu'],stdin=subprocess.DEVNULL,text=True,timeout=45))
    owner=next(row for row in scope['processes'] if row['role']=='browser')
    plugin_dir=shell("tr '\\000' '\\n' < /proc/"+str(owner['pid'])+"/environ | sed -n 's/^LIBV4L2_PLUGIN_DIR=//p'").strip()
    assert valid_plugin_directory(plugin_dir,work),plugin_dir
    assert shell('stat -c %a '+q(plugin_dir)).strip()=='700'
    assert shell('find '+q(plugin_dir)+' -mindepth 1 -maxdepth 1 | wc -l').strip()=='0'
    properties={}
    for event in evidence['media_checks']['media_events']:
        for item in event.get('params',{}).get('properties',[]):properties[item['name']]=item['value']
    assert properties.get('kVideoDecoderName')=='FFmpegVideoDecoder',properties
    assert properties.get('kIsPlatformVideoDecoder')=='false',properties
    evidence['clean_cpu_distribution']={'variant':'cpu-clean','scope':scope,'compositor':'disabled_software',
        'local_h264_decoder':properties['kVideoDecoderName'],
        'hardware_decode_accepted':False,'empty_private_plugin_directory':True,
        'system_plugin_fallback':False,'public_release_accepted':False}

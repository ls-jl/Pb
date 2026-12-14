#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Extract authenticated host APT packages privately; never install or run hooks."""
import argparse
import email.parser
import hashlib
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess

PACKAGES=('gstreamer1.0-tools','gstreamer1.0-nice','gir1.2-gstreamer-1.0',
    'gir1.2-gst-plugins-base-1.0','gir1.2-gst-plugins-bad-1.0',
    'gstreamer1.0-plugins-bad','libgstreamer-plugins-bad1.0-0')
PLUGINS=('coreelements','app','audiotestsrc','audioconvert','audioresample',
    'rtp','rtpmanager','opus','nice','dtls','srtp','sctp','webrtc','videoparsersbad')


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def host_environment(root):
    import os
    root=Path(root).resolve(strict=True);prefix=root/'prefix'
    env=dict(os.environ)
    for name in ('LD_PRELOAD','LD_LIBRARY_PATH','GI_TYPELIB_PATH','GST_PLUGIN_PATH','GST_PLUGIN_SYSTEM_PATH','GST_REGISTRY'):
        env.pop(name,None)
    env.update(LD_LIBRARY_PATH=str(prefix/'usr/lib/x86_64-linux-gnu'),
        GI_TYPELIB_PATH=str(prefix/'usr/lib/x86_64-linux-gnu/girepository-1.0')+':'+str(prefix/'usr/lib/girepository-1.0'),
        GST_PLUGIN_PATH=str(root/'plugins'),GST_PLUGIN_SYSTEM_PATH='',GST_REGISTRY=str(root/'registry.bin'))
    return env


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    assert platform.machine()=='x86_64','Host dependencies must not become an ARM runtime'
    source_hash=digest(Path(__file__))
    root=args.output.resolve();root.mkdir(parents=True,exist_ok=False,mode=0o700)
    downloads=root/'downloads';downloads.mkdir();prefix=root/'prefix';prefix.mkdir()
    records=[]
    for name in PACKAGES:
        policy=subprocess.check_output(['apt-cache','policy',name],text=True)
        match=re.search(r'^\s*Candidate: (\S+)$',policy,re.M);assert match and match[1]!='(none)',name
        version=match[1]
        raw=subprocess.check_output(['apt-cache','show',name+'='+version],text=True)
        paragraphs=[email.parser.Parser().parsestr(part) for part in raw.strip().split('\n\n')]
        metadata=next(row for row in paragraphs if row.get('Version')==version and row.get('SHA256'))
        assert metadata['Architecture']=='amd64' and re.fullmatch('[0-9a-f]{64}',metadata['SHA256'])
        previous=set(downloads.glob('*.deb'))
        subprocess.run(['apt-get','download',name+'='+version],cwd=downloads,check=True,stdin=subprocess.DEVNULL,timeout=180)
        files=set(downloads.glob('*.deb'))-previous;assert len(files)==1,files
        package=files.pop();assert digest(package)==metadata['SHA256'],'Authenticated APT hash differs'
        subprocess.run(['dpkg-deb','--extract',str(package),str(prefix)],check=True,timeout=30)
        records.append({'package':name,'version':version,'filename':metadata['Filename'],
            'source':metadata.get('Source',name),'sha256':digest(package)})
    selected=[];(root/'plugins').mkdir()
    for name in PLUGINS:
        relative=Path('usr/lib/x86_64-linux-gnu/gstreamer-1.0')/('libgst'+name+'.so')
        source=prefix/relative
        if not source.is_file():source=Path('/')/relative
        source=source.resolve(strict=True)
        destination=root/'plugins'/source.name
        shutil.copy2(source,destination)
        selected.append({'file':destination.name,'source':str(source),'sha256':digest(source)})
    files=[];links=[]
    for path in sorted(prefix.rglob('*')):
        if path.is_symlink():
            assert path.resolve().is_relative_to(prefix),'Escaping package symlink'
            links.append({'path':path.relative_to(prefix).as_posix(),'target':str(path.readlink())})
        if not path.is_file():continue
        assert path.resolve().is_relative_to(prefix),'Escaping package symlink'
        files.append({'path':path.relative_to(prefix).as_posix(),'sha256':digest(path),
            'link':str(path.readlink()) if path.is_symlink() else None})
    probe='''import gi,json
gi.require_version('Gst','1.0');gi.require_version('GstWebRTC','1.0');gi.require_version('GstSdp','1.0')
from gi.repository import Gst,GstWebRTC,GstSdp
Gst.init(None)
names=['webrtcbin','nicesink','appsrc','h265parse','rtph265pay','audiotestsrc','opusenc','rtpopuspay']
assert all(Gst.ElementFactory.find(name) for name in names),names
print(json.dumps({'version':Gst.version(),'factories':names}))
'''
    observed=json.loads(subprocess.check_output(['/usr/bin/python3','-c',probe],env=host_environment(root),text=True,timeout=30))
    assert digest(Path(__file__))==source_hash,'Host tool recipe changed during preparation'
    record={'kind':'private-host-rtc-tools','generator_sha256':source_hash,
        'packages':records,'files':files,'links':links,'plugins':selected,'probe':observed,
        'system_installed':False,'browser_runtime_payload':False}
    (root/'host-tools.json').write_text(json.dumps(record,indent=2)+'\n')
    print('HOST_RTC_TOOLS='+str(root))


if __name__=='__main__':main()

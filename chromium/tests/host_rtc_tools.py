# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Read-only identity gate for the privately extracted native host tools."""
import json
from pathlib import Path
from prepare_host_rtc import digest,host_environment,PACKAGES,PLUGINS


def verify_host_tools(root):
    root=Path(root).resolve(strict=True);record=json.loads((root/'host-tools.json').read_text())
    assert record['kind']=='private-host-rtc-tools' and record['system_installed'] is False and record['browser_runtime_payload'] is False
    assert record['generator_sha256']==digest(Path(__file__).with_name('prepare_host_rtc.py'))
    assert {row['package'] for row in record['packages']}==set(PACKAGES)
    downloads=list((root/'downloads').glob('*.deb'))
    assert len(downloads)==len(record['packages'])==len(PACKAGES)
    assert {digest(path) for path in downloads}=={row['sha256'] for row in record['packages']}
    prefix=root/'prefix';paths=list(prefix.rglob('*'))
    links=[]
    for path in paths:
        if path.is_symlink():
            assert path.resolve().is_relative_to(prefix),'Escaping host dependency link'
            links.append({'path':path.relative_to(prefix).as_posix(),'target':str(path.readlink())})
    assert sorted(links,key=lambda row:row['path'])==sorted(record['links'],key=lambda row:row['path'])
    assert {path.relative_to(prefix).as_posix() for path in paths if path.is_file()}=={row['path'] for row in record['files']}
    for row in record['files']:
        path=prefix/row['path'];assert path.resolve().is_relative_to(prefix) and digest(path)==row['sha256']
        assert (str(path.readlink()) if path.is_symlink() else None)==row['link']
    assert {row['file'] for row in record['plugins']}=={'libgst'+name+'.so' for name in PLUGINS}
    assert {path.name for path in (root/'plugins').iterdir()}=={row['file'] for row in record['plugins']}
    for row in record['plugins']:
        path=root/'plugins'/row['file'];assert not path.is_symlink() and digest(path)==row['sha256']
        assert digest(Path(row['source']))==row['sha256'],'Installed host plugin changed'
    return record


def environment(root):
    env=host_environment(root)
    for name in tuple(env):
        if (name.startswith('GST_') and name not in ('GST_PLUGIN_PATH','GST_PLUGIN_SYSTEM_PATH','GST_REGISTRY')) or name in ('PYTHONHOME','PYTHONPATH'):
            del env[name]
    return env

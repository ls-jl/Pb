# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Closed diagnostic trial scope and actual archived GPU/owner verification."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gpu_owner_inputs import DIAGNOSTIC_POLICY,SOURCE_MANIFEST,OWNER_BUILD,verify_diagnostic_runtime

PREFIX='assets/browser-runtime/'


def scope(args):
    measured={'x7-landscape':'MEB0400008900794','y02':'MEA2300009007113'}
    assert args.diagnostic_stock_gpu and args.gpu_fault_actions and args.gpu_actions
    assert measured.get(args.device_profile)==args.serial,'Measured Orange/Y02 diagnostic trial only'
    assert args.fixture_directory and args.kernel_fault_tool
    assert not (args.native_stock_gpu or args.stock_gpu_owner or args.retained_gpu_ownership or args.remote_media_host)
    assert not (args.native_stock_power_rounds or args.native_stock_home_rounds)
    allowed={'diagnostic_stock_gpu','gpu_fault_actions','gpu_actions'}
    assert not any(v for k,v in vars(args).items() if type(v) is bool and k not in allowed),'Keep diagnostic GPU faults isolated'
    return 'diagnostic-fault'


def verify_archive(archive,receipt):
    archive=Path(archive)
    assert receipt['appid']=='8001237796221269' and receipt['diagnostic_gpu'] is True
    assert receipt['gpu_mode']=='auto' and receipt['gpu_kernel_policy']==DIAGNOSTIC_POLICY
    assert all(receipt[k] is True for k in ('touch_trial','diagnostics','diagnostic_capture'))
    assert receipt.get('gpu_startup_override')==''
    assert type(receipt['diagnostic_timeout_seconds']) is int and receipt['diagnostic_timeout_seconds']==600
    assert receipt['capture_policy']=='deny' and receipt['distribution_variant']=='gpu-private'
    assert receipt['test_url']=='http://127.0.0.1:49153/rotation-seat.html?gpu=1'
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==receipt['archive_sha256']
    binding=json.loads((archive.parent/'runtime-package-source.json').read_text())
    assert binding['kind']=='runtime_package_source_binding_v1'
    original=binding['source_manifest_text'].encode()
    assert hashlib.sha256(original).hexdigest()==binding['source_manifest_sha256']
    source=json.loads(original);had_identity='content_identity' in source;source.pop('content_identity',None)
    assert binding['removed_host_fields']==(['content_identity'] if had_identity else [])
    with zipfile.ZipFile(archive) as package:
        names=package.namelist()
        assert len(names)==len(set(names)) and len(names)<=10000
        raw=package.read(PREFIX+'runtime-manifest.json')
        assert hashlib.sha256(raw).hexdigest()==receipt['runtime_manifest_sha256']==binding['packaged_manifest_sha256']
        manifest=json.loads(raw)
        assert manifest==source,'Portable export changed more than host cache identity'
        assert manifest['diagnostic_gpu_owner']==receipt['diagnostic_gpu_owner']
        entries={r['path']:r for r in manifest['files']}
        assert len(entries)==len(manifest['files'])
        actual={n[len(PREFIX):] for n in names if n.startswith(PREFIX) and not n.endswith('/')}
        assert actual==set(entries)|{'runtime-manifest.json'},'Unlisted/missing diagnostic runtime payload'
        for name,row in entries.items():
            path=Path(name)
            assert not path.is_absolute() and '..' not in path.parts and path.as_posix()==name
            member=package.getinfo(PREFIX+name)
            assert member.file_size==row['bytes']
            with package.open(member) as stream:
                assert hashlib.file_digest(stream,'sha256').hexdigest()==row['sha256'],name
        assert hashlib.sha256(package.read('libs/libjsapi_browser_12345.so')).hexdigest()==receipt['jsapi_sha256']
        # Extract only bounded GPU evidence, not the whole engine. Verify the
        # exact owner/module/source bytes with the same independent host API.
        selected={'gpu-owner-protocol','gpu-kernel-policy','libexec/pen-gpu-owner',SOURCE_MANIFEST,OWNER_BUILD}
        selected.update(n for n in entries if n.endswith('.ko') or n in ('runtime/gpu-session.sh','runtime/gpu-runtime.sh'))
        with tempfile.TemporaryDirectory(prefix='pen-diag-capsule-',dir='/dev/shm') as temporary:
            root=Path(temporary)
            for name in selected:
                member=package.getinfo(PREFIX+name)
                assert member.file_size<=8*1024**2
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(package.read(member));path.chmod(0o755 if name=='libexec/pen-gpu-owner' else 0o644)
            verify_diagnostic_runtime(root,manifest)
    return dict(archive_sha256=receipt['archive_sha256'],runtime_manifest_sha256=receipt['runtime_manifest_sha256'],
                diagnostic_gpu_owner=manifest['diagnostic_gpu_owner'],all_runtime_payloads_verified=True,
                hardware_admitted=False)

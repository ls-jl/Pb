# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Read-only checks for independently pinned media source checkouts."""
import json
from pathlib import Path
import subprocess
import tarfile


from mpp_license import MPP_DRM_PATCH, MPP_LICENSE_PATCH, verify_mpp


def verify_checkout(name, repository):
    expected = json.loads((Path(__file__).resolve().parent / 'sources.json').read_text())[name]['revision']
    actual = subprocess.check_output(['git', '-C', str(repository), 'rev-parse', 'HEAD'], text=True).strip()
    assert actual == expected, (name, actual, expected)
    assert not subprocess.check_output(['git', '-C', str(repository), 'status', '--porcelain',
        '--untracked-files=no']), 'Dirty media source: ' + str(repository)
    return actual


def stage_mpp(repository, target):
    project = Path(__file__).resolve().parent
    revision = verify_checkout('mpp', repository)
    target.mkdir()
    with subprocess.Popen(['git', '-C', str(repository), 'archive', revision], stdout=subprocess.PIPE) as child:
        with tarfile.open(fileobj=child.stdout, mode='r|') as archive:
            archive.extractall(target, filter='data')
        if child.wait():
            raise ValueError('Unable to extract pinned MPP source')
    verify_mpp(target, original=True)
    subprocess.run(['git', 'apply', str(project / MPP_DRM_PATCH), str(project / MPP_LICENSE_PATCH)],
                   cwd=target, check=True)
    verify_mpp(target)

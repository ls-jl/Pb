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

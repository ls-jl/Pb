"""Read-only validation for the independent official-API encoder candidate."""
import hashlib
import json
from pathlib import Path


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def verify_encoder(directory,project=None):
    directory=Path(directory).resolve(strict=True)
    project=Path(project) if project else Path(__file__).resolve().parent
    manifest=json.loads((directory/'encoder-manifest.json').read_text())
    inputs=manifest['inputs']
    assert inputs['kind']=='native-production-mpp-encoder'
    assert inputs['mpp_revision']==json.loads((project/'sources.json').read_text())['mpp']['revision']
    expected={'encoder/'+name for name in ('CMakeLists.txt','exports.map','pen_mpp_encoder.cc',
        'pen_mpp_encoder.h','pen_mpp_encoder_limits.h','pen_mpp_encoder_annexb.h')}
    expected.update(('build_mpp_encoder.py','encoder_inputs.py','media-toolchain.cmake',
        'tests/mpp_encoder_probe.cc','media/pen_mpp.h'))
    assert set(inputs['source'])==expected,'Incomplete encoder source identity'
    for name,value in inputs['source'].items():
        assert digest(project/name)==value,'Stale encoder input: '+name
    files={'lib/'+name for name in ('libpen_mpp_encoder.so','libpen_mpp_encoder.so.1',
        'libpen_mpp_encoder.so.1.0.0','libpen_mpp.so.1','librockchip_mpp.so.1')}
    files.update(('mpp-encoder-probe','licenses/mpp/Apache-2.0','licenses/mpp/MIT','licenses/project-LICENSE'))
    assert set(manifest['files'])==files,'Unexpected encoder payload'
    assert {p.relative_to(directory).as_posix() for p in directory.rglob('*') if p.is_file()}==files|{'encoder-manifest.json'},'Unlisted encoder payload'
    for name,value in manifest['files'].items():
        path=directory/name
        assert path.resolve().is_relative_to(directory) and digest(path)==value,'Modified encoder payload: '+name
    assert digest(directory.parent/'objects/compile_commands.json')==manifest['compile_commands_sha256']
    return manifest

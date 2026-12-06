"""Source-bound, bounded parent-compositor diagnostic backend."""
DEFINE = '-DPEN_PARENT_SURFACE_TRIAL=1'


def platform_enabled(build):
    if build is None:
        return False
    command = build.get('compile_command', [])
    assert type(command) is list and all(type(arg) is str for arg in command)
    flags = [arg for arg in command if 'PEN_PARENT_SURFACE_TRIAL' in arg]
    assert flags in ([], [DEFINE]), 'Invalid parent compositor define'
    declared = build.get('parent_surface_trial', False)
    assert type(declared) is bool and declared == bool(flags), 'Unbound parent compositor trial'
    return declared


def verify_manifest(manifest):
    enabled = platform_enabled(manifest.get('platform', {}).get('build'))
    if enabled:
        assert manifest.get('engine') == 'pen_browser'
        assert manifest.get('platform', {}).get('available') == 'cooperative'
        assert manifest.get('distribution_variant') == 'gpu-private'
        assert not manifest.get('platform', {}).get('build', {}).get('kms_flip_completion_trial')
        assert not manifest.get('rga_output')
    return enabled


def verify_runtime(root, manifest):
    from pathlib import Path
    marker = Path(root) / 'parent-surface-policy'
    enabled = verify_manifest(manifest)
    assert not marker.is_symlink() and marker.exists() == enabled
    if enabled:
        assert marker.read_bytes() == b'trial-v1\n' and not marker.stat().st_mode & 0o022
    return enabled


def verify_launch(manifest, diagnostics, timeout):
    if verify_manifest(manifest):
        assert diagnostics and type(timeout) is int and 15 <= timeout <= 3600, 'Parent compositor requires bounded diagnostics'

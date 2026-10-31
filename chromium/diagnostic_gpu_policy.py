"""Explicit, bounded launch policy for the separately admitted fault cohort."""
from gpu_owner_inputs import DIAGNOSTIC_POLICY


def verify_launch(manifest, *, enabled, gpu_mode, diagnostics, capture, touch,
                  timeout, import_wpe, startup_override, test_url):
    assert type(enabled) is bool, 'Diagnostic GPU admission must be explicit'
    diagnostic = manifest.get('gpu_kernel_policy') == DIAGNOSTIC_POLICY or 'diagnostic_gpu_owner' in manifest
    if not enabled:
        assert not diagnostic, 'Diagnostic GPU runtime requires explicit --diagnostic-gpu'
        return False
    assert manifest.get('gpu_kernel_policy') == DIAGNOSTIC_POLICY and \
        type(manifest.get('diagnostic_gpu_owner')) is dict, 'Missing separately bound diagnostic GPU cohort'
    assert manifest.get('engine') == 'pen_browser' and manifest.get('distribution_variant') == 'gpu-private' and \
        manifest.get('platform', {}).get('available') == 'cooperative' and \
        manifest.get('gpu_owner_protocol') == 'native-v1', 'Diagnostic GPU needs the cooperative native owner'
    assert manifest.get('capture_policy') == 'deny', 'Keep GPU faults separate from local media capture'
    assert diagnostics is True and capture is True and touch is True, 'Diagnostic GPU needs explicit diagnostics, capture and touch'
    assert type(timeout) is int and 15 <= timeout <= 600, 'Diagnostic GPU requires a 15..600 second deadline'
    assert gpu_mode == 'auto' and startup_override == '', 'Keep the actual GPU startup policy'
    assert import_wpe is False, 'Diagnostic GPU must not import WPE user data'
    assert test_url == 'http://127.0.0.1:49153/rotation-seat.html?gpu=1', 'Diagnostic GPU needs its owned loopback fixture'
    return True

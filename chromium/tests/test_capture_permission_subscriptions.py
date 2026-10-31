"""Actual permission grant/revocation and observer routing, with mocked Content/IPC."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]


def run_fixture(source):
    code=Path(__file__).with_name('capture_permission_subscription_fixture.cc').read_text()
    signatures={
        'REVOKE_ALL':'void CapturePermissions::RevokeAll(',
        'REVOKE_DOCUMENT':'void CapturePermissions::RevokeDocument(',
        'COMPLETE':'void CapturePermissions::Complete(',
        'CURRENT':'content::PermissionResult CapturePermissions::GetPermissionResultForCurrentDocument(',
        'SUBSCRIPTION_RESULT':'content::PermissionResult CapturePermissions::SubscriptionResult(',
        'ADDED':'void CapturePermissions::OnPermissionStatusChangeSubscriptionAdded(',
        'SCHEDULE':'void CapturePermissions::ScheduleNotifications(',
        'REFRESH':'void CapturePermissions::RefreshStatus(',
        'NOTIFY':'void CapturePermissions::NotifySubscriptions(',
    }
    for name,signature in signatures.items():
        # The old delegate inherited no-op hooks and never scheduled observers.
        # Keep that negative control executable without inventing old behavior.
        if signature not in source:
            assert name in ('SUBSCRIPTION_RESULT','ADDED','SCHEDULE','NOTIFY','REFRESH')
            if name=='SUBSCRIPTION_RESULT':body=signature+'const content::PermissionResultSubscription&) {return content::PermissionResult(Status::DENIED);}'
            elif name=='ADDED':body=signature+'content::PermissionController::SubscriptionId) {}'
            else:body=signature+') {}'
        else:body=method(source,signature)
        code=code.replace('PRODUCTION_'+name,body)
    # DocumentUserData is mocked by one grant object on each fake document.
    code=code.replace('grant->lease','grant->grant')
    with tempfile.TemporaryDirectory(prefix='pen-permission-subscriptions-') as directory:
        path=Path(directory)/'test.cc';binary=path.with_suffix('');path.write_text(code)
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'chromium/embedder'),
            str(path),'-o',str(binary)],check=True,timeout=60)
        subprocess.run([str(binary)],check=True,timeout=10,
            env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))


class CaptureSubscriptions(unittest.TestCase):
    def test_actual_grant_revocation_controller_policy_and_observer_reentry(self):
        run_fixture((ROOT/'chromium/embedder/pen_capture_permissions.cc').read_text())


if __name__=='__main__':unittest.main()

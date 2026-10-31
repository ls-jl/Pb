import unittest
from native_settings_checks import audit_settings


class SettingsAuditTest(unittest.TestCase):
    def test_last_data_boundary_and_private_seed(self):
        work='/userdisk/secondary/miniapp/data/mini_app/pkg/8001779591038450/data/browser/chromium'
        commands=[]
        def shell(command):
            commands.append(command)
            if command.startswith('pidof '):return ''
            if 'sqlite3 -readonly' in command:return 'default_font_size|20\nlanguage|en-US\npage_zoom|0.9\nsite_profile|mobile\ntoolbar_auto_hide|0\nui_theme|dark\n'
            if 'SEED_STATUS' in command:return 'SEED_STATUS:0\n'
            if '/pen_state' in command:return ''
            if command.startswith('cat '):return 'auto\n'
            self.fail(command)
        self.assertTrue(audit_settings(work,shell)['gpu_stale_mirror_seeded'])
        writer=next(command for command in commands if '/pen_state' in command)
        self.assertIn('/pkg/8001779591038450/a/assets/browser-runtime/pen_state',writer)
        self.assertIn('LD_LIBRARY_PATH=',writer)
        self.assertNotIn('/miniapp/a/',writer)

    def test_audit_refuses_running_children(self):
        with self.assertRaises(AssertionError):audit_settings('/not-used',lambda _: 'running')


if __name__=='__main__':unittest.main()

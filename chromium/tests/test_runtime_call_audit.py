from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime_call_audit import audit,inspect

class CallAuditTest(unittest.TestCase):
    def test_real_symbol_reference_not_strings_or_module_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/'module.c';binary=root/'module.ko'
            source.write_text('const char* words="mount ptrace reboot system init_module";\n'
                'int init_module(void){return 0;}\nvoid cleanup_module(void){}\n')
            subprocess.run(['cc','-c',str(source),'-o',str(binary)],check=True)
            value=inspect(binary)
            self.assertEqual(value['imported_apis'],[])
            self.assertEqual(value['module_entrypoints'],['cleanup_module','init_module'])
            source.write_text('extern long ptrace(int,...);\nint init_module(void){return ptrace(0);}\n')
            subprocess.run(['cc','-c',str(source),'-o',str(binary)],check=True)
            self.assertEqual(inspect(binary)['imported_apis'],['ptrace'])
            self.assertIsNone(inspect(source))
            (root/'duplicate.ko').symlink_to(binary.name)
            self.assertEqual(len(audit(root)['objects']),1)

if __name__=='__main__':unittest.main()

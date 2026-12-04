"""Compatibility recipe/payload boundaries; ELF boundary mocked here."""
from pathlib import Path
import json,sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import glibc229_libraries as compat
from check_firmware_abi import Interface

class LibrariesTest(unittest.TestCase):
    def make(self,root):
        for name in compat.PAYLOAD:
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(name)
        data=dict(kind='packaged-glibc229-gettid-v1',inputs=compat.inputs(),
            files={name:compat.digest(root/name) for name in compat.PAYLOAD})
        (root/compat.RECEIPT).write_text(json.dumps(data));return data
    def test_exact_payload_and_recipe(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);data=self.make(root)
            with patch.object(compat,'interface',return_value=Interface()), patch.object(compat,'loader_paths',return_value=[]):
                self.assertEqual(data,compat.verify(root))
                compat.verify_runtime(root,dict(glibc229_libraries=data))
                (root/'lib/libnspr4.so').write_text('changed')
                with self.assertRaises(ValueError):compat.verify(root)
                with self.assertRaises(ValueError):compat.verify_runtime(root,dict(glibc229_libraries=data))
    def test_new_libc_requirement_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.make(root)
            with patch.object(compat,'interface',return_value=Interface(required_versions=(('libc.so.6','GLIBC_2.30'),))), patch.object(compat,'loader_paths',return_value=[]):
                with self.assertRaises(ValueError):compat.verify(root)
    def test_build_rpath_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.make(root)
            with patch.object(compat,'interface',return_value=Interface()), patch.object(compat,'loader_paths',return_value=['/build/devel/lib']):
                with self.assertRaises(ValueError):compat.verify(root)
    def test_paths_and_old_recipe_rejected_before_reading(self):
        for value in (dict(kind='other'),dict(kind='packaged-glibc229-gettid-v1',inputs={}),
                dict(kind='packaged-glibc229-gettid-v1',inputs=compat.inputs(),files={'../secret':'0'*64})):
            with self.assertRaises(ValueError):compat.verify_runtime(Path('/nonexistent'),dict(glibc229_libraries=value))
    def test_old_runtime_has_no_implicit_override(self):
        self.assertIsNone(compat.verify_runtime(Path('/nonexistent'),{}))

if __name__=='__main__':unittest.main()

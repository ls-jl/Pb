"""Real compiler header discovery and assembly's actual stale-input verifier."""
import copy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'platform'))
from record_build import compiler_dependencies, verify_backend_dependencies


class PlatformBuildInputs(unittest.TestCase):
    def test_actual_compiler_tracks_transitive_headers_and_all_units(self):
        with tempfile.TemporaryDirectory(prefix='pen dependencies ') as name:
            root = Path(name)
            inner, outer = root / 'inner.h', root / 'outer.h'
            inner.write_text('#define PEN_INPUT 42\n')
            outer.write_text('#include "inner.h"\n')
            first, second = root / 'first.c', root / 'second.c'
            first.write_text('#include "outer.h"\nint first(void) {return PEN_INPUT;}\n')
            second.write_text('#include <stdint.h>\nuint32_t second(void) {return 1;}\n')
            command = ['cc', '-std=c11', '-shared', '-fPIC', '-Wl,--no-undefined',
                       '-I' + name, str(first), str(second), '-o', str(root / 'test.so')]
            subprocess.run(command, check=True, timeout=30)
            actual = compiler_dependencies(command)
            self.assertTrue({str(p) for p in (first, second, inner, outer)} <= actual.keys())
            self.assertTrue(any(path.endswith('/stdint.h') for path in actual))
            build = dict(compile_command=command, backend_dependency_inputs=actual)
            self.assertEqual(verify_backend_dependencies(build), actual)
            unsupported = command.copy()
            unsupported.insert(unsupported.index(str(first)) + 1, '-DPEN_INPUT=7')
            with self.assertRaisesRegex(AssertionError, 'post-source'):
                compiler_dependencies(unsupported)
            for path in (str(inner), str(second)):
                missing = copy.deepcopy(build)
                del missing['backend_dependency_inputs'][path]
                with self.assertRaisesRegex(AssertionError, 'incomplete'):
                    verify_backend_dependencies(missing)
            inner.write_text('#define PEN_INPUT 43\n')
            with self.assertRaisesRegex(AssertionError, 'Stale'):
                verify_backend_dependencies(build)
            inner.write_text('#define PEN_INPUT 42\n')
            first.write_text('#include "outer.h"\n#include <limits.h>\nint first(void) {return PEN_INPUT;}\n')
            with self.assertRaisesRegex(AssertionError, 'Stale'):
                verify_backend_dependencies(build)

    def test_unsupported_source_commands_are_refused(self):
        for command in (['cc', '-shared'], ['cc', 'a.c', 'a.c'],
                        ['cc', '-o', 'out', 'a.c'], ['cc', '@hidden', 'a.c']):
            with self.assertRaises(AssertionError):
                compiler_dependencies(command)


if __name__ == '__main__':
    unittest.main()

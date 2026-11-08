"""ASan/UBSan production TabHelper and an unconditional-SetTabId negative control."""
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_local_keyboard_press import block_end

resource.setrlimit(resource.RLIMIT_CORE,(0,0))
root=Path(__file__).resolve().parents[2]
source=(root/'chromium/embedder/pen_extensions_browser_client.cc').read_text()
start=source.index('class PenExtensionTabHelper final')
helper=source[start:block_end(source,source.index('{',start))]+';'
helper=helper.replace(' private:',' public:')  # Test access only, same method bodies.
fixture=(root/'chromium/tests/extension_frame_identity_test.cc').read_text()
with tempfile.TemporaryDirectory(prefix='pen-frame-identity-') as directory:
    path=Path(directory)
    for mutant in (False,True):
        body=helper.replace('if (found==published_.end() || found->second!=pid)',
                            'if (found==published_.end() || found->second==pid || found->second!=pid)') if mutant else helper
        if mutant:assert body!=helper
        code=path/('mutant.cc' if mutant else 'identity.cc');code.write_text(fixture.replace('PRODUCTION_HELPER',body))
        binary=code.with_suffix('')
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                        '-fsanitize=address,undefined','-fno-pie','-no-pie',str(code),'-o',str(binary)],check=True,timeout=60)
        result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=15,
            env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
        if mutant:assert result.returncode!=0,'Repeated SetTabId crash was not detected'
        else:
            assert result.returncode==0,result.stderr
            print(result.stdout,end='')
    print('Duplicate-identity negative control reproduces the renderer single-assignment assertion.')

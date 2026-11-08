"""Run actual stream body consumer; a legacy256KiB mutation must fail."""
import os
import resource
from pathlib import Path
import subprocess
import tempfile
from test_local_keyboard_press import block_end

root=Path(__file__).resolve().parents[2]
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
source=(root/'chromium/embedder/pen_update_download.cc').read_text()
start=source.index('  void OnDataReceived(')
method=source[start:block_end(source,source.index('{',start))].replace(' override','')
fixture=(root/'chromium/tests/update_body_window_test.cc').read_text()
with tempfile.TemporaryDirectory(prefix='pen-body-window-') as directory:
    path=Path(directory)
    for legacy in (False,True):
        body=method.replace('bytes.size()>4*1024*1024','bytes.size()>256*1024') if legacy else method
        if legacy:assert body!=method
        code=path/('legacy.cc' if legacy else 'body.cc');code.write_text(fixture.replace('PRODUCTION_BODY',body))
        binary=code.with_suffix('')
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                        '-fsanitize=address,undefined','-fno-pie','-no-pie',str(code),'-o',str(binary)],check=True,timeout=60)
        result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=15,
                              env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
        if legacy:assert result.returncode!=0,'Legacy body bound was not detected'
        else:
            assert result.returncode==0,result.stderr
            print(result.stdout,end='')
    print('Legacy256KiB rejection reproduced by executing the production consumer mutation.')

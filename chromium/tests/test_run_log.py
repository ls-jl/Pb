"""Exercise the actual shared log/consent store under ASan and UBSan."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[2]


class RunLogTests(unittest.TestCase):
    def test_resource_extractor_execute_bit_restore_includes_recorder(self):
        source=(ROOT/'jsapi/src/jsapi_browser/JSBrowser.cpp').read_text()
        actual=method(source,'static bool ensureChromiumRuntimeReady(')
        boundary=r'''
#include <cassert>
#include <fstream>
#include <string>
#include <vector>
#include <sys/stat.h>
#include <unistd.h>
std::string joinPath(const std::string& a,const std::string& b){return a+"/"+b;}
bool pathExists(const std::string& p){struct stat s{};return !lstat(p.c_str(),&s);}
bool dirExists(const std::string& p){struct stat s{};return !lstat(p.c_str(),&s)&&S_ISDIR(s.st_mode);}
bool fileExists(const std::string& p){struct stat s{};return !lstat(p.c_str(),&s)&&S_ISREG(s.st_mode);}
std::string readFile(const std::string& p){std::ifstream f(p);return {std::istreambuf_iterator<char>(f),{}};}
namespace pen {
std::string SessionPolicyMarker(){return "reviewed-session-policy";}
bool PrepareVisibilityCopyRuntime(const std::string&,bool,std::string&){return true;}
}
ACTUAL
int main(int n,char**v){
  assert(n==2);std::string root=v[1],error;
  auto put=[&](const char* p,const char* text="fixture"){std::ofstream f(root+"/"+p);f<<text;f.close();assert(!chmod((root+"/"+p).c_str(),0600));};
  for(const char* p:{"browser-supervisor","pen_browser","pen_state","pen-update-verify","pen-orientation-sensor","weston","libexec/browser-spawn","libexec/pen-launch-diag","modules/pen-backend.so","modules/pen-shell.so","runtime-manifest.json","etc/ssl/certs/ca-certificates.crt","lib/ordinary.so"})put(p);
  put("runtime-capabilities","cpu-clean\n");put("session-policy","reviewed-session-policy");
  assert(ensureChromiumRuntimeReady(root,error));
  assert(!access((root+"/libexec/pen-launch-diag").c_str(),X_OK));
  assert(!access((root+"/pen-update-verify").c_str(),X_OK));
  assert(!access((root+"/pen-orientation-sensor").c_str(),X_OK));
  assert(access((root+"/lib/ordinary.so").c_str(),X_OK));
  assert(!unlink((root+"/libexec/pen-launch-diag").c_str()));
  assert(!ensureChromiumRuntimeReady(root,error));
  assert(error.find("pen-launch-diag")!=std::string::npos);
}
'''
        with tempfile.TemporaryDirectory(prefix='pen-log-execute-') as temporary:
            root=Path(temporary);runtime=root/'runtime'
            for name in ('libexec','modules','etc/ssl/certs','lib'):(runtime/name).mkdir(parents=True,exist_ok=True)
            cc=root/'test.cc';binary=root/'test'
            cc.write_text(boundary.replace('ACTUAL',actual))
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-O1','-g',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',cc,'-o',binary],check=True,timeout=45)
            subprocess.run([binary,runtime],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_dead_log_reader_cannot_kill_spawned_browser(self):
        with tempfile.TemporaryDirectory(prefix='pen-log-reader-loss-') as scratch:
            root = Path(scratch)
            child = root/'child.c'
            child.write_text('#include <stdio.h>\nint main(void){fputs("Pen local: application-open\\n",stdout);fflush(stdout);return 0;}\n')
            supervisor = root/'browser-supervisor'
            helper = root/'spawn'
            subprocess.run(['cc', child, '-o', supervisor], check=True)
            subprocess.run(['cc', str(ROOT/'jsapi/tools/browser-spawn.c'), '-o', helper], check=True)
            read, write = os.pipe()
            os.close(read)
            try:
                process = subprocess.Popen([helper, str(os.getpid()), root, 'about:blank'], stdout=write, stderr=write)
                self.assertEqual(process.wait(5), 0)
            finally:
                os.close(write)

    def test_actual_store(self):
        with tempfile.TemporaryDirectory(prefix='pen-run-log-') as temporary:
            directory = Path(temporary)
            work = directory/'work'
            work.mkdir(mode=0o700)
            executable = directory/'test'
            subprocess.run(['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I'+str(ROOT/'chromium/shared'), str(ROOT/'chromium/tests/run_log_test.cc'),
                '-o', str(executable)], check=True, timeout=60)
            subprocess.run([executable, work], check=True, timeout=30, env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()

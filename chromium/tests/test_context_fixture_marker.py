# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Verify the host close-counter hook publishes its marker under its event lock."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_g17_opp_power import function


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture',type=Path,default=Path(__file__).with_name('g17_context_drain_test.c'))
    parser.add_argument('--expect-old-failure',action='store_true');a=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    fixture=a.fixture.resolve()
    text=fixture.read_text()
    bodies='\n'.join(function(text,n) for n in ('static void atomic_dec(', 'static void wait_gate(bool *entered,bool *allow) {'))
    program=r'''
#include <assert.h>
#include <stdbool.h>
#include <pthread.h>
#include <stdatomic.h>
#include <errno.h>
typedef struct { atomic_int value; } atomic_t;
static struct { atomic_t pen_context_closing; } device;
static pthread_mutex_t events=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t event_cv=PTHREAD_COND_INITIALIZER;
static bool pause_close_zero=true,close_zero_entered,allow_close_zero=true;
static void wait_gate(bool *,bool *);
static void timed_wait(void) { assert(false); }
static int observe_dec(atomic_int *value,int decrement) {
 int old=atomic_fetch_sub(value,decrement);
 int result=pthread_mutex_trylock(&events);
 if(!result) assert(!pthread_mutex_unlock(&events));
 assert(result==EBUSY);
 return old;
}
#undef atomic_fetch_sub
#define atomic_fetch_sub(p,n) observe_dec(p,n)
#include "fixture_marker_methods.inc"
int main(void) {
 (void)wait_gate;
 atomic_init(&device.pen_context_closing.value,1);
 atomic_dec(&device.pen_context_closing);
 assert(close_zero_entered&&!atomic_load(&device.pen_context_closing.value));
 return 0;
}
'''
    actors=[Path(__file__),fixture,Path(__file__).with_name('test_g17_opp_power.py')]
    digests={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    with tempfile.TemporaryDirectory(prefix='pen-context-marker-') as tmp:
        root=Path(tmp);(root/'fixture_marker_methods.inc').write_text(bodies);(root/'main.c').write_text(program)
        binary=root/'marker'
        subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
            '-I'+str(root),str(root/'main.c'),'-o',str(binary)],check=True,timeout=30)
        done=subprocess.run([str(binary)],text=True,capture_output=True,timeout=5,
            env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
        if a.expect_old_failure:
            assert done.returncode==-6 and 'result==EBUSY' in done.stderr,done.stderr
        elif done.returncode or done.stderr: raise RuntimeError(done.stderr)
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==v for p,v in digests.items())
    print(json.dumps(dict(inputs_sha256=digests,actual_fixture_methods_sha256=hashlib.sha256(bodies.encode()).hexdigest(),
        old_unlocked_marker_reproduced=a.expect_old_failure,host_fixture_only=True,kernel_code_modified=False),indent=2))


if __name__=='__main__': main()

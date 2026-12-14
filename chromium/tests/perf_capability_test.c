// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include <assert.h>
#include <errno.h>
#include <linux/perf_event.h>
#include <stddef.h>
#include <sys/syscall.h>

static int mode,opens,closes;
static long fake_open(long number,struct perf_event_attr* attr,int pid,int cpu,int group,unsigned long flags)
{
    ++opens;
    assert(number==SYS_perf_event_open&&pid==0&&cpu==-1&&group==-1&&flags==PERF_FLAG_FD_CLOEXEC);
    struct perf_event_attr expected={0};
    expected.size=sizeof(expected);expected.type=PERF_TYPE_SOFTWARE;expected.config=PERF_COUNT_SW_CPU_CLOCK;
    expected.disabled=1;expected.exclude_kernel=1;expected.exclude_hv=1;expected.exclude_guest=1;
    const unsigned char* actual=(const unsigned char*)attr;
    const unsigned char* wanted=(const unsigned char*)&expected;
    for(size_t i=0;i<sizeof(expected);++i)assert(actual[i]==wanted[i]);
    if(mode==ENOSYS||mode==EPERM){errno=mode;return -1;}
    return 42;
}
static int fake_close(int fd)
{
    ++closes;assert(fd==42);
    if(mode==EBADF){errno=EBADF;return -1;}
    return 0;
}
#define PEN_PERF_OPEN fake_open
#define PEN_PERF_CLOSE fake_close
#define main probe_main
#include "pen_perf_capability.c"
#undef main

int main(void)
{
    char* args[]={"probe",NULL};
    assert(probe_main(2,args)==2&&opens==0&&closes==0);
    mode=ENOSYS;assert(probe_main(1,args)==0&&opens==1&&closes==0);
    mode=EPERM;assert(probe_main(1,args)==0&&opens==2&&closes==0);
    mode=0;assert(probe_main(1,args)==0&&opens==3&&closes==1);
    mode=EBADF;assert(probe_main(1,args)==1&&opens==4&&closes==2);
    return 0;
}

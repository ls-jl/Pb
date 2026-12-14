# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise production front-buffer validation and fixed failure telemetry."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'chromium/platform/pen-backend.c').read_text()
actual = '\n'.join(method(source, name) for name in
                   ('static int gpu_prepare_failed(', 'static int frame_from_gbm('))
fixture = r'''
#include <assert.h>
#include <errno.h>
#include <stdarg.h>
#include <stdint.h>
#include <string.h>
#define DRM_FORMAT_MOD_INVALID UINT64_C(0x00ffffffffffffff)
#define DRM_FORMAT_MOD_LINEAR UINT64_C(0)
struct gbm_bo { int unused; };
union gbm_bo_handle { uint32_t u32; };
struct pen_backend { struct { int fd,width,height; uint32_t format; } kms; };
struct pen_output { struct { void* compositor; } base; void* surface; };
struct pen_frame { struct gbm_bo* bo; uint32_t fb,pitch; };
static struct pen_backend b={.kms={7,254,800,0x34325258}};
static struct gbm_bo bo;
static unsigned mode,logs,stage;
static int reported_errno;
static struct pen_backend* backend(void* compositor) { assert(compositor==&b);return &b; }
static void weston_log(const char* format,...)
{
    assert(!strcmp(format,"Pen GPU op=prepare stage=%u errno=%d\n"));
    va_list args;va_start(args,format);stage=va_arg(args,unsigned);reported_errno=va_arg(args,int);
    va_end(args);++logs;errno=EIO;
}
static struct gbm_bo* gbm_surface_lock_front_buffer(void* surface)
{ assert(surface==&bo);return mode==1?NULL:&bo; }
static uint32_t gbm_bo_get_width(struct gbm_bo* p) { assert(p==&bo);return mode==2?255:254; }
static uint32_t gbm_bo_get_height(struct gbm_bo* p) { assert(p==&bo);return 800; }
static uint32_t gbm_bo_get_format(struct gbm_bo* p) { assert(p==&bo);return b.kms.format; }
static int gbm_bo_get_plane_count(struct gbm_bo* p) { assert(p==&bo);return 1; }
static union gbm_bo_handle gbm_bo_get_handle(struct gbm_bo* p) { assert(p==&bo);return (union gbm_bo_handle){11}; }
static uint32_t gbm_bo_get_stride_for_plane(struct gbm_bo* p,int plane) { assert(p==&bo&&!plane);return 1024; }
static uint32_t gbm_bo_get_offset(struct gbm_bo* p,int plane) { assert(p==&bo&&!plane);return 0; }
static uint64_t gbm_bo_get_modifier(struct gbm_bo* p) { assert(p==&bo);return mode==3?9:DRM_FORMAT_MOD_INVALID; }
static int drmModeAddFB2(int fd,uint32_t w,uint32_t h,uint32_t format,const uint32_t* handles,
                        const uint32_t* pitches,const uint32_t* offsets,uint32_t* fb,uint32_t flags)
{
    assert(fd==7&&w==254&&h==800&&format==b.kms.format&&!flags);
    assert(handles[0]==11&&pitches[0]==1024&&!offsets[0]);
    if(mode==4){errno=EINVAL;return -1;}*fb=789;return 0;
}
ACTUAL
int main(void)
{
    struct pen_output output={.base={&b},.surface=&bo};
    const int errors[]={0,0,EPROTO,ENOTSUP,EINVAL};
    for(mode=0;mode<5;++mode){
        struct pen_frame frame={0};logs=0;stage=99;errno=EPERM;
        int result=frame_from_gbm(&output,&frame);
        if(!mode){assert(!result&&!logs&&frame.fb==789&&frame.pitch==1024);}
        else{assert(result==-1&&logs==1&&stage==mode&&reported_errno==errors[mode]&&errno==errors[mode]);}
        assert(frame.bo==(mode==1?NULL:&bo));
    }
}
'''
with tempfile.TemporaryDirectory(prefix='pen-backend-gbm-') as directory:
    root = Path(directory)
    test = root / 'test.c'
    test.write_text(fixture.replace('ACTUAL', actual))
    binary = root / 'test'
    subprocess.run(['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', str(test),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=10,
                   env=dict(os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',
                            UBSAN_OPTIONS='halt_on_error=1'))
print('Actual GBM frame validation: bounded stage telemetry, errno preservation and retained BO passed')

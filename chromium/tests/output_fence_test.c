// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#define _GNU_SOURCE
#include "../platform/pen-output-fence.h"
#include <assert.h>
#include <stdarg.h>
#include <stdlib.h>

static int scenario,base,created,destroyed,exported,flushed;
static int loader_case,lookups,unloads;
static const EGLDisplay display=(EGLDisplay)(uintptr_t)0x1234;
static const EGLContext context=(EGLContext)(uintptr_t)0x5678;
EGLDisplay eglGetCurrentDisplay(void) { return display; }
EGLContext eglGetCurrentContext(void) { return scenario==1?EGL_NO_CONTEXT:context; }
const char* eglQueryString(EGLDisplay d,EGLint name)
{
    assert(d==display&&name==EGL_EXTENSIONS);
    if(scenario==2)return "EGL_KHR_fence_sync EGL_ANDROID_native_fence_sync";
    if(scenario==3)return "EGL_KHR_fence_sync2";
    return "EGL_KHR_fence_sync EGL_ANDROID_native_fence_sync2";
}
EGLint eglGetError(void) { return scenario==4?EGL_BAD_ALLOC:EGL_SUCCESS; }
GLenum glGetError(void) { return scenario==5?GL_INVALID_OPERATION:GL_NO_ERROR; }
void glFlush(void) { ++flushed; }
static EGLSyncKHR create(EGLDisplay d,EGLenum type,const EGLint* attributes)
{
    assert(d==display&&type==EGL_SYNC_NATIVE_FENCE_ANDROID);
    assert(attributes[0]==EGL_SYNC_NATIVE_FENCE_FD_ANDROID&&attributes[1]==EGL_NO_NATIVE_FENCE_FD_ANDROID&&attributes[2]==EGL_NONE);
    ++created;return scenario==7?EGL_NO_SYNC_KHR:(EGLSyncKHR)(uintptr_t)0x9876;
}
static EGLBoolean destroy(EGLDisplay d,EGLSyncKHR sync)
{ assert(d==display&&sync==(EGLSyncKHR)(uintptr_t)0x9876);++destroyed;return scenario==9?EGL_FALSE:EGL_TRUE; }
static EGLint duplicate(EGLDisplay d,EGLSyncKHR sync)
{
    assert(d==display&&sync==(EGLSyncKHR)(uintptr_t)0x9876);
    if(scenario==8)return -1;
    exported=dup(base);assert(exported>=0);return exported;
}
__eglMustCastToProperFunctionPointerType eglGetProcAddress(const char* name)
{
    if(scenario==6)return NULL;
    if(!strcmp(name,"eglCreateSyncKHR"))return (__eglMustCastToProperFunctionPointerType)create;
    if(!strcmp(name,"eglDestroySyncKHR"))return (__eglMustCastToProperFunctionPointerType)destroy;
    assert(!strcmp(name,"eglDupNativeFenceFDANDROID"));
    return (__eglMustCastToProperFunctionPointerType)duplicate;
}
void* __wrap_dlopen(const char* name,int flags)
{
    assert(!strcmp(name,"libmali.so.1")&&(flags&RTLD_NOLOAD)&&(flags&RTLD_NOW));
    return loader_case==1?NULL:(void*)(uintptr_t)42;
}
void* __wrap_dlsym(void* library,const char* name)
{
    assert(library==(void*)(uintptr_t)42);++lookups;
    if(!strcmp(name,"eglGetCurrentDisplay"))return (void*)eglGetCurrentDisplay;
    if(!strcmp(name,"eglGetCurrentContext"))return (void*)eglGetCurrentContext;
    if(!strcmp(name,"eglQueryString"))return (void*)eglQueryString;
    if(!strcmp(name,"eglGetError"))return (void*)eglGetError;
    if(!strcmp(name,"glGetError"))return (void*)glGetError;
    if(!strcmp(name,"glFlush"))return loader_case==2?NULL:(void*)glFlush;
    assert(!strcmp(name,"eglGetProcAddress"));return (void*)eglGetProcAddress;
}
int __wrap_dlclose(void* library)
{ assert(library==(void*)(uintptr_t)42);++unloads;return 0; }
int __wrap_ioctl(int fd,unsigned long request,...)
{
    assert(fd==exported&&request==SYNC_IOC_FILE_INFO);
    va_list arguments;va_start(arguments,request);
    struct sync_file_info* info=va_arg(arguments,struct sync_file_info*);va_end(arguments);
    if(scenario==10){errno=EINVAL;return -1;}
    info->status=scenario==11?-5:scenario==12?2:scenario==13?0:1;
    return 0;
}
int main(void)
{
    base=open("/dev/null",O_RDONLY|O_CLOEXEC);assert(base>=0);
    const struct pen_output_fence_api api={eglGetCurrentDisplay,eglGetCurrentContext,eglQueryString,
        eglGetError,glGetError,glFlush,eglGetProcAddress};
    for(loader_case=0;loader_case<3;++loader_case){
        struct pen_output_fence_api loaded={0};lookups=unloads=0;
        assert(pen_output_fence_api_load(&loaded)==(loader_case==0));
        assert(lookups==(loader_case==1?0:7)&&unloads==(loader_case==1?0:1));
        if(!loader_case)assert(loaded.display==api.display&&loaded.address==api.address);
    }
    assert(pen_output_fence(&api,EGL_NO_DISPLAY,context)==-1);
    assert(pen_output_fence(&api,display,EGL_NO_CONTEXT)==-1);
    const int errors[]={0,ENOTSUP,ENOTSUP,ENOTSUP,ENOTSUP,ENOTSUP,ENOSYS,ENOTSUP,
                        ENOTSUP,EIO,EINVAL,EIO,EPROTO,0};
    for(scenario=0;scenario<14;++scenario){
        created=destroyed=flushed=0;exported=-1;
        assert(pen_output_fence_candidate(&api)==(scenario!=2&&scenario!=3));
        int fd=pen_output_fence(&api,display,context);
        if(scenario==0||scenario==13){
            assert(fd==exported&&(fcntl(fd,F_GETFD)&FD_CLOEXEC));close(fd);
            assert(created==1&&destroyed==1&&flushed==1);
        }else{
            assert(fd==-1&&errno==errors[scenario]);
            if(exported>=0)assert(fcntl(exported,F_GETFD)==-1&&errno==EBADF);
            if(scenario<7)assert(!created&&!destroyed&&!flushed);
            else if(scenario==7)assert(created==1&&!destroyed&&!flushed);
            else assert(created==1&&destroyed==1&&flushed==1);
        }
        assert(fcntl(base,F_GETFD)>=0);
    }
    close(base);
}

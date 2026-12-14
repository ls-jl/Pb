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
/*
 * Execute the actual GL owner/lifecycle implementation with API boundaries.
 * The mock deliberately does not evaluate GLSL or claim GPU pixel coverage.
 */
#include "../platform/pen-alpha-gpu.c"
#include <assert.h>
#include <stdio.h>
#include <sys/mman.h>

static EGLContext context = (EGLContext)1;
static GLenum error, wait_result = GL_TIMEOUT_EXPIRED;
static bool import_failed, compile_failed, no_fence, no_map, bad_unmap, bad_destroy;
static unsigned dispatches, released_images, deleted_fences;
static GLuint output_value;
static GLsync fence = (GLsync)2;
EGLDisplay eglGetCurrentDisplay(void) { return (EGLDisplay)1; }
EGLContext eglGetCurrentContext(void) { return context; }
const char *eglQueryString(EGLDisplay d, EGLint n)
{ (void)d; (void)n; return "EGL_EXT_image_dma_buf_import"; }
static EGLImageKHR image_create(EGLDisplay d, EGLContext c, EGLenum t, EGLClientBuffer b, const EGLint *a)
{ (void)d; (void)c; (void)t; (void)b; (void)a; return import_failed ? EGL_NO_IMAGE_KHR : (EGLImageKHR)3; }
static EGLBoolean image_destroy(EGLDisplay d, EGLImageKHR i)
{ (void)d; assert(i == (EGLImageKHR)3); if(bad_destroy) return EGL_FALSE; ++released_images; return EGL_TRUE; }
static void image_bind(GLenum t, GLeglImageOES i) { (void)t; (void)i; }
__eglMustCastToProperFunctionPointerType eglGetProcAddress(const char *name)
{
    if (!strcmp(name, "eglCreateImageKHR")) return (__eglMustCastToProperFunctionPointerType)image_create;
    if (!strcmp(name, "eglDestroyImageKHR")) return (__eglMustCastToProperFunctionPointerType)image_destroy;
    if (!strcmp(name, "glEGLImageTargetTexture2DOES")) return (__eglMustCastToProperFunctionPointerType)image_bind;
    return NULL;
}
GLenum glGetError(void) { GLenum e = error; error = 0; return e; }
void glGetIntegerv(GLenum n, GLint *p) { *p = n == GL_MAJOR_VERSION ? 3 : 1; }
GLuint glCreateShader(GLenum t) { assert(t == GL_COMPUTE_SHADER); return 1; }
void glShaderSource(GLuint s, GLsizei c, const GLchar *const *t, const GLint *l)
{ (void)s; (void)l; assert(c == 1 && strstr(*t, "texelFetch")); }
void glCompileShader(GLuint s) { (void)s; }
void glGetShaderiv(GLuint s, GLenum n, GLint *p) { (void)s; (void)n; *p = !compile_failed; }
GLuint glCreateProgram(void) { return 1; }
void glAttachShader(GLuint p, GLuint s) { (void)p; (void)s; }
void glLinkProgram(GLuint p) { (void)p; }
void glGetProgramiv(GLuint p, GLenum n, GLint *v) { (void)p; (void)n; *v = 1; }
void glDeleteShader(GLuint s) { (void)s; }
GLint glGetUniformLocation(GLuint p, const GLchar *n) { (void)p; return !strcmp(n, "region") ? 1 : 2; }
void glGenBuffers(GLsizei n, GLuint *p) { assert(n == 1); *p = 1; }
void glDeleteBuffers(GLsizei n, const GLuint *p) { (void)n; (void)p; }
void glDeleteProgram(GLuint p) { (void)p; }
void glGenTextures(GLsizei n, GLuint *p) { assert(n == 1); *p = 1; }
void glDeleteTextures(GLsizei n, const GLuint *p) { (void)n; (void)p; }
void glActiveTexture(GLenum t) { (void)t; }
void glBindTexture(GLenum t, GLuint p) { (void)t; (void)p; }
void glTexParameteri(GLenum t, GLenum n, GLint v) { (void)t; (void)n; (void)v; }
void glBindBuffer(GLenum t, GLuint p) { (void)t; (void)p; }
void glBufferData(GLenum t, GLsizeiptr n, const void *p, GLenum u)
{ (void)t; (void)u; assert(n == 4 && *(const GLuint *)p == 0); output_value = 0; }
void glBindBufferBase(GLenum t, GLuint i, GLuint b) { (void)t; (void)i; (void)b; }
void glUseProgram(GLuint p) { (void)p; }
void glUniform4i(GLint l, GLint a, GLint b, GLint c, GLint d) { (void)l; (void)a; (void)b; (void)c; (void)d; }
void glDispatchCompute(GLuint x, GLuint y, GLuint z) { assert(x && x <= 512 && y && y <= 512 && z == 1); ++dispatches; }
void glMemoryBarrier(GLbitfield b) { assert(b == GL_BUFFER_UPDATE_BARRIER_BIT); }
GLsync glFenceSync(GLenum c, GLbitfield f) { (void)c; (void)f; return no_fence ? NULL : fence; }
void glFlush(void) {}
GLenum glClientWaitSync(GLsync s, GLbitfield f, GLuint64 n)
{ assert(s == fence && !f && !n); return wait_result; }
void glDeleteSync(GLsync s) { assert(s == fence); ++deleted_fences; }
void *glMapBufferRange(GLenum t, GLintptr o, GLsizeiptr n, GLbitfield a)
{ (void)t; assert(!o && n == 4 && a == GL_MAP_READ_BIT); return no_map ? NULL : &output_value; }
GLboolean glUnmapBuffer(GLenum t) { (void)t; return bad_unmap ? GL_FALSE : GL_TRUE; }

static struct pen_alpha_request request(uint64_t seq)
{
    return (struct pen_alpha_request){.magic=PEN_ALPHA_MAGIC,.version=PEN_ALPHA_VERSION,.sequence=seq,
        .format=PEN_COPY_FORMAT,.width=16,.height=16,.pitch=64,.w=16,.h=16};
}
static struct pen_alpha_gpu *create(void)
{ struct pen_alpha_gpu *g=pen_alpha_gpu_create((EGLDisplay)1); assert(g); return g; }
static void finish(struct pen_alpha_gpu *g, uint64_t seq, GLuint value, bool valid)
{
    wait_result=GL_CONDITION_SATISFIED; output_value=value; bool covered=true;
    assert(pen_alpha_gpu_complete(g,seq,&covered)==(valid?PEN_ALPHA_GPU_READY:PEN_ALPHA_GPU_ERROR));
    assert(covered==(valid && value==1)); assert(!g->pending && g->source==-1);
}
int main(void)
{
    int fd=memfd_create("alpha-owned",MFD_CLOEXEC); assert(fd>=0 && !ftruncate(fd,64*1024*1024));
    struct pen_alpha_gpu *g=create(); struct pen_alpha_request r=request(1); bool covered=true;
    assert(pen_alpha_gpu_begin(g,fd,&r)); int held=g->source; assert(held!=fd);
    assert(!pen_alpha_gpu_begin(g,fd,&r)); assert(!pen_alpha_gpu_destroy(g));
    assert(pen_alpha_gpu_complete(g,2,&covered)==PEN_ALPHA_GPU_ERROR && g->pending && !covered);
    assert(pen_alpha_gpu_complete(g,1,&covered)==PEN_ALPHA_GPU_PENDING && !covered);
    assert(fcntl(held,F_GETFD)>=0 && released_images==0 && deleted_fences==0);
    finish(g,1,1,true); assert(fcntl(held,F_GETFD)==-1 && released_images==1 && deleted_fences==1);
    assert(!pen_alpha_gpu_begin(g,fd,&r)); r.sequence=2;
    assert(pen_alpha_gpu_begin(g,fd,&r)); finish(g,2,0,true);
    for (unsigned failure=0;failure<3;++failure) {
        ++r.sequence; assert(pen_alpha_gpu_begin(g,fd,&r));
        no_map=failure==0; bad_unmap=failure==1; finish(g,r.sequence,2,false);
        no_map=bad_unmap=false;
    }
    import_failed=true; ++r.sequence; assert(!pen_alpha_gpu_begin(g,fd,&r) && !g->pending && g->source==-1); import_failed=false;
    r.width=r.height=r.w=r.h=4096; r.pitch=16384; assert(pen_alpha_gpu_begin(g,fd,&r)); finish(g,r.sequence,0,true);
    r=request(r.sequence+1); r.skip_x=1; assert(!pen_alpha_gpu_begin(g,fd,&r));
    r=request(r.sequence+1); context=(EGLContext)2; assert(!pen_alpha_gpu_begin(g,fd,&r) && !pen_alpha_gpu_destroy(g)); context=(EGLContext)1;
    assert(pen_alpha_gpu_destroy(g));
    compile_failed=true; assert(!pen_alpha_gpu_create((EGLDisplay)1)); compile_failed=false;
    for (unsigned failure=0;failure<2;++failure) {
        g=create(); r=request(1); no_fence=failure==0;
        assert(pen_alpha_gpu_begin(g,fd,&r)==!no_fence); no_fence=false;
        if(failure){wait_result=GL_WAIT_FAILED;assert(pen_alpha_gpu_complete(g,1,&covered)==PEN_ALPHA_GPU_ERROR);}
        assert(!pen_alpha_gpu_destroy(g) && fcntl(g->source,F_GETFD)>=0);
        /* Simulated process teardown, never a successful public cleanup path. */
        g->unknown=g->pending=false;if(g->fence){glDeleteSync(g->fence);g->fence=NULL;}assert(pen_alpha_gpu_destroy(g));
    }
    g=create(); r=request(1); assert(pen_alpha_gpu_begin(g,fd,&r));
    wait_result=GL_ALREADY_SIGNALED;bad_destroy=true;
    assert(pen_alpha_gpu_complete(g,1,&covered)==PEN_ALPHA_GPU_ERROR && !covered);
    assert(g->unknown && g->source>=0 && fcntl(g->source,F_GETFD)>=0 && g->image!=(EGLImageKHR)0);
    ++r.sequence; assert(!pen_alpha_gpu_begin(g,fd,&r) && !pen_alpha_gpu_destroy(g));
    /* Boundary fixture now simulates confirmed driver disposal on teardown. */
    bad_destroy=false;g->unknown=false;assert(pen_alpha_gpu_destroy(g));
    close(fd); assert(dispatches==9);
    puts("GPU alpha actual owner tests passed; GLSL/hardware/integration not accepted");
    return 0;
}

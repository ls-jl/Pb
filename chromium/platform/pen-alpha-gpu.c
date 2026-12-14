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
#include "pen-alpha-gpu.h"
#include <EGL/eglext.h>
#include <GLES3/gl31.h>
#include <GLES2/gl2ext.h>
#include <drm_fourcc.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

/* All non-reserved pixels are fetched, including after opaque pixels. Each
 * workgroup reduces to one flag; no sampled pixels or mipmap approximation. */
static const char shader_text[] =
    "#version 310 es\n"
    "precision highp float; precision highp int;\n"
    "layout(local_size_x=8,local_size_y=8) in;\n"
    "layout(binding=0) uniform highp sampler2D source;\n"
    "layout(std430,binding=0) buffer Result { uint covered; };\n"
    "uniform ivec4 region; uniform ivec4 skip;\n"
    "shared uint group_covered;\n"
    "void main() {\n"
    " if(gl_LocalInvocationIndex==0u) group_covered=0u; barrier();\n"
    " ivec2 local=ivec2(gl_GlobalInvocationID.xy);\n"
    " if(all(lessThan(local,region.zw))) {\n"
    "  ivec2 p=region.xy+local;\n"
    "  bool reserved=skip.z>0 && all(greaterThanEqual(p,skip.xy)) && all(lessThan(p,skip.xy+skip.zw));\n"
    "  if(!reserved && texelFetch(source,p,0).a>0.0) atomicOr(group_covered,1u);\n"
    " } barrier();\n"
    " if(gl_LocalInvocationIndex==0u && group_covered!=0u) atomicOr(covered,1u);\n"
    "}\n";

struct pen_alpha_gpu {
    EGLDisplay display;
    EGLContext context;
    PFNEGLCREATEIMAGEKHRPROC create_image;
    PFNEGLDESTROYIMAGEKHRPROC destroy_image;
    PFNGLEGLIMAGETARGETTEXTURE2DOESPROC bind_image;
    GLuint program, buffer, texture;
    GLint region, skip;
    EGLImageKHR image;
    GLsync fence;
    int source;
    uint64_t sequence;
    bool pending, failed, unknown;
};

static bool current(const struct pen_alpha_gpu *gpu)
{
    return gpu && eglGetCurrentDisplay() == gpu->display &&
        eglGetCurrentContext() == gpu->context;
}

static bool extension(const char *list, const char *name)
{
    if (!list) return false;
    size_t length = strlen(name);
    for (const char *p = list; (p = strstr(p, name)); p += length)
        if ((p == list || p[-1] == ' ') && (!p[length] || p[length] == ' ')) return true;
    return false;
}

static bool release_source(struct pen_alpha_gpu *gpu)
{
    if (gpu->texture) glDeleteTextures(1, &gpu->texture);
    gpu->texture = 0;
    if (gpu->image != EGL_NO_IMAGE_KHR && !gpu->destroy_image(gpu->display, gpu->image)) {
        gpu->unknown = true;
        return false;
    }
    if (gpu->source >= 0) close(gpu->source);
    gpu->image = EGL_NO_IMAGE_KHR; gpu->source = -1;
    return true;
}

struct pen_alpha_gpu *pen_alpha_gpu_create(EGLDisplay display)
{
    if (display == EGL_NO_DISPLAY || eglGetCurrentDisplay() != display ||
        eglGetCurrentContext() == EGL_NO_CONTEXT || glGetError() != GL_NO_ERROR) return NULL;
    GLint major = 0, minor = 0;
    glGetIntegerv(GL_MAJOR_VERSION, &major); glGetIntegerv(GL_MINOR_VERSION, &minor);
    if (glGetError() != GL_NO_ERROR || major < 3 || (major == 3 && minor < 1) ||
        !extension(eglQueryString(display, EGL_EXTENSIONS), "EGL_EXT_image_dma_buf_import")) return NULL;
    struct pen_alpha_gpu *gpu = calloc(1, sizeof(*gpu));
    if (!gpu) return NULL;
    gpu->source = -1; gpu->display = display; gpu->context = eglGetCurrentContext();
    gpu->create_image = (PFNEGLCREATEIMAGEKHRPROC)eglGetProcAddress("eglCreateImageKHR");
    gpu->destroy_image = (PFNEGLDESTROYIMAGEKHRPROC)eglGetProcAddress("eglDestroyImageKHR");
    gpu->bind_image = (PFNGLEGLIMAGETARGETTEXTURE2DOESPROC)eglGetProcAddress("glEGLImageTargetTexture2DOES");
    if (!gpu->create_image || !gpu->destroy_image || !gpu->bind_image) { free(gpu); return NULL; }
    GLuint shader = glCreateShader(GL_COMPUTE_SHADER);
    const char *text = shader_text; GLint ok = 0;
    glShaderSource(shader, 1, &text, NULL); glCompileShader(shader);
    glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
    if (ok) {
        gpu->program = glCreateProgram(); glAttachShader(gpu->program, shader);
        glLinkProgram(gpu->program); glGetProgramiv(gpu->program, GL_LINK_STATUS, &ok);
    }
    glDeleteShader(shader);
    if (ok) {
        gpu->region = glGetUniformLocation(gpu->program, "region");
        gpu->skip = glGetUniformLocation(gpu->program, "skip");
        glGenBuffers(1, &gpu->buffer);
        ok = gpu->region >= 0 && gpu->skip >= 0 && gpu->buffer;
    }
    if (!ok || glGetError() != GL_NO_ERROR) { pen_alpha_gpu_destroy(gpu); return NULL; }
    return gpu;
}

bool pen_alpha_gpu_begin(struct pen_alpha_gpu *gpu, int dma_buf, const struct pen_alpha_request *r)
{
    if (!current(gpu) || gpu->pending || gpu->unknown || dma_buf < 0 || !r ||
        !pen_alpha_valid(r) || r->sequence <= gpu->sequence || glGetError() != GL_NO_ERROR) return false;
    gpu->source = fcntl(dma_buf, F_DUPFD_CLOEXEC, 3);
    if (gpu->source < 0) return false;
    struct stat st;
    if (fstat(gpu->source, &st) || st.st_size < (int64_t)pen_alpha_bytes(r)) {
        release_source(gpu); return false;
    }
    const EGLint attrs[] = {EGL_WIDTH, (EGLint)r->width, EGL_HEIGHT, (EGLint)r->height,
        EGL_LINUX_DRM_FOURCC_EXT, DRM_FORMAT_ARGB8888, EGL_DMA_BUF_PLANE0_FD_EXT, gpu->source,
        EGL_DMA_BUF_PLANE0_OFFSET_EXT, (EGLint)r->offset, EGL_DMA_BUF_PLANE0_PITCH_EXT, (EGLint)r->pitch, EGL_NONE};
    gpu->image = gpu->create_image(gpu->display, EGL_NO_CONTEXT, EGL_LINUX_DMA_BUF_EXT, NULL, attrs);
    if (gpu->image == EGL_NO_IMAGE_KHR) { release_source(gpu); return false; }
    glGenTextures(1, &gpu->texture); glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, gpu->texture);
    gpu->bind_image(GL_TEXTURE_2D, gpu->image);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    GLuint zero = 0;
    glBindBuffer(GL_SHADER_STORAGE_BUFFER, gpu->buffer);
    glBufferData(GL_SHADER_STORAGE_BUFFER, sizeof(zero), &zero, GL_STREAM_READ);
    glBindBufferBase(GL_SHADER_STORAGE_BUFFER, 0, gpu->buffer);
    glUseProgram(gpu->program);
    glUniform4i(gpu->region, r->x, r->y, r->w, r->h);
    glUniform4i(gpu->skip, r->skip_x, r->skip_y, r->skip_w, r->skip_h);
    if (glGetError() != GL_NO_ERROR) { release_source(gpu); return false; }
    gpu->sequence = r->sequence; gpu->pending = true;
    glDispatchCompute((r->w + 7u) / 8u, (r->h + 7u) / 8u, 1);
    glMemoryBarrier(GL_BUFFER_UPDATE_BARRIER_BIT);
    gpu->fence = glFenceSync(GL_SYNC_GPU_COMMANDS_COMPLETE, 0);
    gpu->failed = glGetError() != GL_NO_ERROR;
    if (!gpu->fence) { gpu->unknown = true; return false; }
    glFlush();
    return true;
}

enum pen_alpha_gpu_result pen_alpha_gpu_complete(struct pen_alpha_gpu *gpu, uint64_t sequence, bool *covered)
{
    if (covered) *covered = false;
    if (!covered || !current(gpu) || !gpu->pending || gpu->unknown || sequence != gpu->sequence)
        return PEN_ALPHA_GPU_ERROR;
    GLenum wait = glClientWaitSync(gpu->fence, 0, 0);
    if (wait == GL_TIMEOUT_EXPIRED) return PEN_ALPHA_GPU_PENDING;
    if (wait != GL_ALREADY_SIGNALED && wait != GL_CONDITION_SATISFIED) { gpu->unknown = true; return PEN_ALPHA_GPU_ERROR; }
    glDeleteSync(gpu->fence); gpu->fence = NULL; gpu->pending = false;
    bool ok = !gpu->failed;
    GLuint value = 2;
    if (ok) {
        glBindBuffer(GL_SHADER_STORAGE_BUFFER, gpu->buffer);
        const GLuint *mapped = glMapBufferRange(GL_SHADER_STORAGE_BUFFER, 0, sizeof(value), GL_MAP_READ_BIT);
        if (mapped) { value = *mapped; ok = glUnmapBuffer(GL_SHADER_STORAGE_BUFFER) == GL_TRUE; }
        else ok = false;
    }
    bool released = release_source(gpu);
    ok = ok && released && value <= 1 && glGetError() == GL_NO_ERROR;
    if (!ok) return PEN_ALPHA_GPU_ERROR;
    *covered = value != 0;
    return PEN_ALPHA_GPU_READY;
}

bool pen_alpha_gpu_destroy(struct pen_alpha_gpu *gpu)
{
    if (!gpu) return true;
    if (!current(gpu) || gpu->pending || gpu->unknown) return false;
    if (!release_source(gpu)) return false;
    if (gpu->buffer) glDeleteBuffers(1, &gpu->buffer);
    if (gpu->program) glDeleteProgram(gpu->program);
    free(gpu); return true;
}

bool pen_alpha_gpu_idle(const struct pen_alpha_gpu *gpu)
{ return gpu && !gpu->pending && !gpu->unknown; }

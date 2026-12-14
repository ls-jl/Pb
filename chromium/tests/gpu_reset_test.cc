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
// Owned offscreen context/reset test; no KMS commits or borrowed system drivers.
#include "gpu_bound_identity.h"
#include "gpu_reset_sequence.h"
#ifdef PEN_GPU_FAULT_DIAGNOSTIC
#include "gpu_fault_sequence.h"
#include <poll.h>
#include <time.h>
#endif
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <dirent.h>
#include <climits>
#include <cstring>
#include <gbm.h>
#include <linux/magic.h>
#include <mali_kbase_ioctl.h>
#include <sys/ioctl.h>
#include <sys/vfs.h>

namespace {
struct ResetGpu final : pen::diagnostic::ResetOperations,BoundGpuIdentity
#ifdef PEN_GPU_FAULT_DIAGNOSTIC
    ,pen::diagnostic::FaultOperations
#endif
{
  explicit ResetGpu(char** argv):BoundGpuIdentity(argv) {}
  int drm=-1,counter=-1;
  gbm_device* gbm=nullptr;
  EGLDisplay display=EGL_NO_DISPLAY;
  EGLContext context=EGL_NO_CONTEXT;
  EGLSurface surface=EGL_NO_SURFACE;
  GLuint program=0,vbo=0;GLint paint=-1;
  std::array<std::array<uint8_t,4>,4> pixels{};
  unsigned contexts_created=0,programs_created=0;
#ifdef PEN_GPU_FAULT_DIAGNOSTIC
  int fault_errno=0;long long deadline=0;
  long long Now() {
    timespec stamp{};return clock_gettime(CLOCK_MONOTONIC,&stamp)?-1:stamp.tv_sec*1000000000LL+stamp.tv_nsec;
  }
  int DebugFile(const char* path,int flags) {
    if(!matches())return -1;
    int fd=open(path,flags|O_CLOEXEC|O_NOFOLLOW);
    struct stat st;struct statfs fs;
    if(fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && !(st.st_mode&0022) && st.st_uid==0 &&
        !fstatfs(fd,&fs) && fs.f_type==DEBUGFS_MAGIC && matches())return fd;
    if(fd>=0)close(fd);
    return -1;
  }
  bool ReadValue(const char* path,int& value) {
    int fd=DebugFile(path,O_RDONLY);if(fd<0)return false;
    char bytes[8];ssize_t count=::read(fd,bytes,sizeof(bytes));
    const bool closed=!close(fd);
    if(!closed || count!=2 || bytes[1]!='\n' || bytes[0]<'0' || bytes[0]>'3')return false;
    value=bytes[0]-'0';return true;
  }
  bool ReadFault(int& arm,int& status) override {
    return ReadValue("/sys/kernel/debug/mali0/reset_fault",arm) &&
        ReadValue("/sys/kernel/debug/mali0/reset_status",status);
  }
  bool InjectFault() override {
    int fd=DebugFile("/sys/kernel/debug/mali0/reset_fault",O_WRONLY);if(fd<0)return false;
    errno=0;const ssize_t count=::write(fd,"1\n",2);fault_errno=errno;
    const bool closed=!close(fd);const auto now=Now();
    if(now<0)return false;
    deadline=now+10000000000LL;
    return closed && count==-1 && fault_errno==EIO;
  }
  bool WaitTick() override {
    const auto now=Now();if(now<0 || now>=deadline)return false;
    const int waited=poll(nullptr,0,20);return waited==0 || (waited<0 && errno==EINTR);
  }
#endif
  bool Admit() override {return matches();}
  GLuint shader(GLenum type,const char* code) {
    const auto object=glCreateShader(type);GLint ok=0;
    glShaderSource(object,1,&code,nullptr);glCompileShader(object);
    glGetShaderiv(object,GL_COMPILE_STATUS,&ok);
    if(!ok) {glDeleteShader(object);return 0;}
    return object;
  }
  bool Setup() {
    drm=open("/dev/dri/card0",O_RDWR|O_CLOEXEC|O_NOFOLLOW);
    if(drm<0 || !(gbm=gbm_create_device(drm)))return false;
    auto get=reinterpret_cast<PFNEGLGETPLATFORMDISPLAYEXTPROC>(eglGetProcAddress("eglGetPlatformDisplayEXT"));
    display=get?get(EGL_PLATFORM_GBM_KHR,gbm,nullptr):eglGetDisplay(reinterpret_cast<EGLNativeDisplayType>(gbm));
    EGLint major=0,minor=0;
    if(display==EGL_NO_DISPLAY || !eglInitialize(display,&major,&minor) || !eglBindAPI(EGL_OPENGL_ES_API))return false;
    const EGLint attributes[]={EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES2_BIT,
        EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_ALPHA_SIZE,8,EGL_NONE};
    EGLConfig config{};EGLint count=0;
    if(!eglChooseConfig(display,attributes,&config,1,&count) || count!=1)return false;
    const EGLint ctx[]={EGL_CONTEXT_CLIENT_VERSION,2,EGL_NONE},size[]={EGL_WIDTH,8,EGL_HEIGHT,8,EGL_NONE};
    context=eglCreateContext(display,config,EGL_NO_CONTEXT,ctx);
    if(context==EGL_NO_CONTEXT)return false;
    ++contexts_created;
    surface=eglCreatePbufferSurface(display,config,size);
    if(surface==EGL_NO_SURFACE || !eglMakeCurrent(display,surface,surface,context))return false;
    const auto renderer=reinterpret_cast<const char*>(glGetString(GL_RENDERER));
    if(!renderer || !strstr(renderer,"Mali-G52"))return false;
    std::printf("RESET_GPU renderer=%s egl=%d.%d\n",renderer,major,minor);std::fflush(stdout);
    const auto vertex=shader(GL_VERTEX_SHADER,"attribute vec2 position; void main(){gl_Position=vec4(position,0.,1.);}");
    const auto fragment=shader(GL_FRAGMENT_SHADER,"precision mediump float; uniform vec4 paint; void main(){gl_FragColor=paint;}");
    if(!vertex || !fragment)return false;
    program=glCreateProgram();if(!program)return false;
    ++programs_created;
    glAttachShader(program,vertex);glAttachShader(program,fragment);glBindAttribLocation(program,0,"position");
    glLinkProgram(program);GLint linked=0;glGetProgramiv(program,GL_LINK_STATUS,&linked);
    glDeleteShader(vertex);glDeleteShader(fragment);
    if(!linked)return false;
    paint=glGetUniformLocation(program,"paint");if(paint<0)return false;
    const GLfloat vertices[]={-1,-1,3,-1,-1,3};
    glGenBuffers(1,&vbo);glBindBuffer(GL_ARRAY_BUFFER,vbo);
    glBufferData(GL_ARRAY_BUFFER,sizeof(vertices),vertices,GL_STATIC_DRAW);
    glUseProgram(program);glEnableVertexAttribArray(0);
    glVertexAttribPointer(0,2,GL_FLOAT,GL_FALSE,0,nullptr);glViewport(0,0,8,8);
    return glGetError()==GL_NO_ERROR && FindCounter();
  }
  bool FindCounter() {
    struct stat mali;if(stat("/dev/mali0",&mali))return false;
    DIR* fds=opendir("/proc/self/fd");if(!fds)return false;
    while(auto* entry=readdir(fds)) {
      char* end=nullptr;const long fd=std::strtol(entry->d_name,&end,10);
      if(!end || *end || fd<=2 || fd>INT_MAX)continue;
      struct stat st;if(fstat(static_cast<int>(fd),&st) || !S_ISCHR(st.st_mode) || st.st_rdev!=mali.st_rdev)continue;
      kbase_ioctl_disjoint_query query{};
      if(!ioctl(static_cast<int>(fd),KBASE_IOCTL_DISJOINT_QUERY,&query)) {
        counter=fcntl(static_cast<int>(fd),F_DUPFD_CLOEXEC,3);break;
      }
    }
    closedir(fds);return counter>=0;
  }
  bool Counter(uint32_t& value) override {
    kbase_ioctl_disjoint_query query{};
    if(counter<0 || ioctl(counter,KBASE_IOCTL_DISJOINT_QUERY,&query))return false;
    value=query.counter;return true;
  }
  bool Draw(unsigned sequence) override {
    if(sequence>3 || eglGetCurrentContext()!=context)return false;
    uint8_t expected[4];pen::diagnostic::ResetColor(sequence,expected);
    glUniform4f(paint,expected[0]/255.f,expected[1]/255.f,expected[2]/255.f,1);
    glDrawArrays(GL_TRIANGLES,0,3);glFinish();
    glReadPixels(4,4,1,1,GL_RGBA,GL_UNSIGNED_BYTE,pixels[sequence].data());
    return glGetError()==GL_NO_ERROR && pen::diagnostic::ResetPixels(sequence,pixels[sequence].data());
  }
  bool ResetAndWait() override {
    if(!matches())return false;
    int fd=open("/sys/kernel/debug/mali0/reset",O_WRONLY|O_CLOEXEC|O_NOFOLLOW);
    if(fd<0)return false;
    struct stat st;struct statfs fs;
    const bool admitted=!fstat(fd,&st) && S_ISREG(st.st_mode) && !(st.st_mode&0022) && st.st_uid==0 &&
        !fstatfs(fd,&fs) && fs.f_type==DEBUGFS_MAGIC && matches();
    bool returned=false;
    // One synchronous reset request. A short/error return is never retried.
    if(admitted)returned=::write(fd,"1\n",2)==2;
    if(close(fd))returned=false;
    return returned;
  }
  bool Close() {
    glDeleteBuffers(1,&vbo);glDeleteProgram(program);
    bool ok=glGetError()==GL_NO_ERROR;
    ok=eglMakeCurrent(display,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT) && ok;
    ok=eglDestroySurface(display,surface) && ok;ok=eglDestroyContext(display,context) && ok;
    ok=eglTerminate(display) && ok;gbm_device_destroy(gbm);
    if(close(counter))ok=false;
    if(close(drm))ok=false;
    return ok;
  }
};
}
int main(int argc,char** argv) {
  if(argc!=7)return 2;
  ResetGpu gpu(argv);
  if(!gpu.matches())return 2;
#ifdef PEN_GPU_FAULT_DIAGNOSTIC
  pen::diagnostic::FaultResult result;
#else
  pen::diagnostic::ResetResult result;
#endif
  if(gpu.Setup()) {
    int control=open((gpu.root+"/work/gpu-reset-control").c_str(),O_RDWR|O_CLOEXEC|O_NOFOLLOW);
    struct stat st;
    if(control<0 || fstat(control,&st) || !S_ISFIFO(st.st_mode) || (st.st_mode&0777)!=0600)_exit(2);
    const auto identity=std::to_string(getpid())+"\n"+birth(std::to_string(getpid()))+"\n"+gpu.boot+"\n"+gpu.inode+"\n"+gpu.trial+"\n";
    if(!publish(gpu.root+"/work/gpu-reset-ready",identity+"ready\n"))_exit(3);
    char command[3];ssize_t count;
    do {count=::read(control,command,sizeof(command));}while(count<0 && errno==EINTR);
    close(control);
    if(!publish(gpu.root+"/work/gpu-reset-ready",identity+"running\n"))_exit(3);
    if(count==3 && std::string(command,count)=="go\n") {
#ifdef PEN_GPU_FAULT_DIAGNOSTIC
      result=pen::diagnostic::RunFaultSequence(gpu);
#else
      result=pen::diagnostic::RunResetSequence(gpu);
#endif
    }
  }
#ifdef PEN_GPU_FAULT_DIAGNOSTIC
  // Never send GL commands after the injected failure. Actual kernel close
  // and native reverse-removal ACKs must independently complete on the host.
  std::ostringstream json;
  json<<"{\"initial\":"<<(result.initial?"true":"false")<<",\"injected\":"<<(result.injected?"true":"false")
      <<",\"retired\":"<<(result.retired?"true":"false")<<",\"arm\":"<<result.arm<<",\"status\":"<<result.status
      <<",\"write_errno\":"<<gpu.fault_errno<<",\"contexts_created\":"<<gpu.contexts_created
      <<",\"programs_created\":"<<gpu.programs_created<<",\"kernel_close_requested\":true}\n";
  const bool saved=publish(gpu.root+"/work/gpu-reset-result.json",json.str());
  std::fflush(stdout);_exit(result.success() && saved?0:1);
#else
  // On errors do not issue more GL commands. _exit invokes real kernel close;
  // a blocked close or retained module is not declared released by this tool.
  const bool closed=result.success() && gpu.Close();
  std::ostringstream json;
  json<<"{\"completed\":"<<result.completed<<",\"initial\":"<<(result.initial?"true":"false")
      <<",\"reset_error\":"<<(result.reset_error?"true":"false")<<",\"closed\":"<<(closed?"true":"false")
      <<",\"contexts_created\":"<<gpu.contexts_created<<",\"programs_created\":"<<gpu.programs_created<<",\"rounds\":[";
  for(unsigned i=0;i<3;++i) {
    const auto& round=result.rounds[i];const auto& pixel=gpu.pixels[i+1];
    if(i)json<<',';
    json<<"{\"before\":"<<round.before<<",\"after\":"<<round.after
        <<",\"returned\":"<<(round.returned?"true":"false")<<",\"drawn\":"<<(round.drawn?"true":"false")
        <<",\"rgba\":["<<unsigned(pixel[0])<<','<<unsigned(pixel[1])<<','<<unsigned(pixel[2])<<','<<unsigned(pixel[3])<<"]}";
  }
  json<<"]}\n";
  const bool saved=publish(gpu.root+"/work/gpu-reset-result.json",json.str());
  std::fflush(stdout);_exit(result.success() && closed && saved?0:1);
#endif
}

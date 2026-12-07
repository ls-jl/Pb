// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Application-owned Wayland subsurface; the stock compositor remains KMS owner.
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "BrowserParentSurface.h"
#include "BrowserParentDrm.h"
#include "BrowserSpawn.h"
#include "../../../chromium/shared/pen-parent-wire.h"
#include "../../../chromium/shared/pen-display-lease.h"
#include "../../../chromium/shared/pen-drm-device.h"
#include "jqutil_v2/jqutil.h"
#include "jsmodules/JSCModuleExtension.h"
#include "JQuickContext.h"
#include "jquick_config.h"
#include "looper/FunctionalTask.h"
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <ctime>
#include <chrono>
#include <cstring>
#include <dlfcn.h>
#include <fstream>
#include <mutex>
#include <memory>
#include <poll.h>
#include <sstream>
#include <thread>
#include <vector>
#include <fcntl.h>
#include <linux/memfd.h>
#include <sys/file.h>
#include <sys/sysmacros.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/un.h>
#include <unistd.h>
using namespace JQUTIL_NS;
namespace {
uint64_t nowNs() {timespec t{};if(clock_gettime(CLOCK_MONOTONIC,&t))return 0;return uint64_t(t.tv_sec)*1000000000+t.tv_nsec;}
uint64_t now() {return nowNs()/1000000;}
struct Interface {const char* name;int version,methods;const void* requests;int events;const void* messages;};
struct Message {const char* name;const char* signature;const Interface** types;};
union Arg {int32_t i;uint32_t u;const char* s;void* o;int32_t h;};
bool readable(const void* p,size_t n) {
 if(!p || uintptr_t(p)>UINTPTR_MAX-n)return false;
 std::ifstream f("/proc/self/maps");std::string s;
 while(std::getline(f,s)){unsigned long a,b;char permissions[5]{};
  if(sscanf(s.c_str(),"%lx-%lx %4s",&a,&b,permissions)==3 && permissions[0]=='r' && uintptr_t(p)>=a && uintptr_t(p)+n<=b)return true;}
 return false;
}
struct Wl {
 void* module=nullptr;
 using Make=void*(*)(void*,uint32_t,Arg*,const Interface*,uint32_t);
 Make make=nullptr;
 void (*send)(void*,uint32_t,Arg*)=nullptr;
 int (*listen)(void*,void(**)(void),void*)=nullptr;
 void (*destroy)(void*)=nullptr,*(*wrapper)(void*)=nullptr;
 void (*wrapperDestroy)(void*)=nullptr,*(*createQueue)(void*)=nullptr;
 void (*setQueue)(void*,void*)=nullptr,(*queueDestroy)(void*)=nullptr;
 int (*fd)(void*)=nullptr,(*pending)(void*,void*)=nullptr,(*prepare)(void*,void*)=nullptr;
 int (*read)(void*)=nullptr,(*flush)(void*)=nullptr;
 void (*cancel)(void*)=nullptr;
 const Interface *display=nullptr,*registry=nullptr,*surface=nullptr,*compositor=nullptr,
   *subcompositor=nullptr,*subsurface=nullptr,*buffer=nullptr,*region=nullptr,*callback=nullptr,
   *shm=nullptr,*shmPool=nullptr;
 Interface presentation{},feedback{};Message presentationMethods[2]{},presentationEvents[1]{},feedbackEvents[3]{};
 const Interface* feedbackTypes[2]{};const Interface* outputTypes[1]{};
 Interface dmabuf{},params{};Message dmaMethods[2]{},dmaEvents[2]{},paramMethods[4]{},paramEvents[2]{};
 const Interface* paramNewTypes[1]{};const Interface* bufferNewTypes[1]{};
 const Interface* immediateTypes[5]{};
 template<class T> bool symbol(T& target,const char* name){target=reinterpret_cast<T>(dlsym(module,name));return target!=nullptr;}
 bool load() {
  module=dlopen("libwayland-client.so.0",RTLD_NOLOAD|RTLD_NOW);if(!module)return false;
  bool ok=true;
#define SYM(member,name) ok=symbol(member,name)&&ok
  SYM(make,"wl_proxy_marshal_array_constructor_versioned");SYM(send,"wl_proxy_marshal_array");
  SYM(listen,"wl_proxy_add_listener");SYM(destroy,"wl_proxy_destroy");
  SYM(wrapper,"wl_proxy_create_wrapper");SYM(wrapperDestroy,"wl_proxy_wrapper_destroy");
  SYM(createQueue,"wl_display_create_queue");SYM(setQueue,"wl_proxy_set_queue");SYM(queueDestroy,"wl_event_queue_destroy");
  SYM(fd,"wl_display_get_fd");SYM(pending,"wl_display_dispatch_queue_pending");SYM(prepare,"wl_display_prepare_read_queue");
  SYM(read,"wl_display_read_events");SYM(flush,"wl_display_flush");SYM(cancel,"wl_display_cancel_read");
#define IFACE(member,name) SYM(member,"wl_" name "_interface")
  IFACE(display,"display");IFACE(registry,"registry");IFACE(surface,"surface");IFACE(compositor,"compositor");
  IFACE(subcompositor,"subcompositor");IFACE(subsurface,"subsurface");
  IFACE(buffer,"buffer");IFACE(region,"region");IFACE(callback,"callback");
  IFACE(shm,"shm");IFACE(shmPool,"shm_pool");
  IFACE(outputTypes[0],"output");
#undef IFACE
#undef SYM
  // Stable presentation-time v1 wire descriptors, matching the pinned XML.
  feedback={"wp_presentation_feedback",1,0,nullptr,3,feedbackEvents};
  feedbackTypes[0]=surface;feedbackTypes[1]=&feedback;
  presentationMethods[0]={"destroy","",nullptr};presentationMethods[1]={"feedback","on",feedbackTypes};
  presentationEvents[0]={"clock_id","u",nullptr};
  feedbackEvents[0]={"sync_output","o",outputTypes};feedbackEvents[1]={"presented","uuuuuuu",nullptr};
  feedbackEvents[2]={"discarded","",nullptr};
  presentation={"wp_presentation",1,2,presentationMethods,1,presentationEvents};
  paramNewTypes[0]=&params;bufferNewTypes[0]=buffer;immediateTypes[0]=buffer;
  dmaMethods[0]={"destroy","",nullptr};dmaMethods[1]={"create_params","n",paramNewTypes};
  dmaEvents[0]={"format","u",nullptr};dmaEvents[1]={"modifier","3uuu",nullptr};
  paramMethods[0]={"destroy","",nullptr};paramMethods[1]={"add","huuuuu",nullptr};
  paramMethods[2]={"create","iiuu",nullptr};paramMethods[3]={"create_immed","2niiuu",immediateTypes};
  paramEvents[0]={"created","n",bufferNewTypes};paramEvents[1]={"failed","",nullptr};
  params={"zwp_linux_buffer_params_v1",3,4,paramMethods,2,paramEvents};
  dmabuf={"zwp_linux_dmabuf_v1",3,2,dmaMethods,2,dmaEvents};
  return ok;
 }
 bool is(void* proxy,const Interface* iface) {const Interface* value=nullptr;if(!readable(proxy,sizeof(value)))return false;memcpy(&value,proxy,sizeof(value));return value==iface;}
 void dispose(void*& p,uint32_t opcode=0){if(p){send(p,opcode,nullptr);destroy(p);p=nullptr;}}
 ~Wl(){if(module)dlclose(module);}
};
bool configureSurfaceRegions(Wl& api,void* compositor,void* surface,int width,int height,bool fillOpaque=true) {
 if(!compositor || !surface || width<1 || height<1 || width>2048 || height>2048)return false;
 Arg args[4]{};
 void* input=api.make(compositor,1,args,api.region,1);
 if(!input)return false;
 void* opaque=api.make(compositor,1,args,api.region,1);
 if(!opaque){api.dispose(input);return false;}
 // XRGB is opaque in transformed surface coordinates. Keep a separate empty
 // input region: failure must never turn the child into a host-input target.
 if(fillOpaque){args[2].i=width;args[3].i=height;api.send(opaque,1,args);}
 args[0].o=opaque;api.send(surface,4,args);
 args[0].o=input;api.send(surface,5,args);
 api.dispose(opaque);api.dispose(input);
 return true;
}
void configureSubsurface(Wl& api,void* sub,void* parent,int x,int y) {
 Arg args[2]{};args[0].i=x;args[1].i=y;api.send(sub,1,args);
 // Trial-only comparison: avoid depending on Falcon's hole alpha on every
 // host repaint. Display leases still detach the child on system takeover.
 args[0].o=parent;api.send(sub,2,args);api.send(sub,5,nullptr);
}
struct CompositionGuard {
 void *surface=nullptr,*sub=nullptr,*pool=nullptr,*buffer=nullptr;
 void reset(Wl& api){api.dispose(sub);api.dispose(surface);api.dispose(buffer);api.dispose(pool,1);}
};
void immutableReleased(void*,void*){}
bool configureCompositionGuard(Wl& api,void* compositor,void* subcompositor,void* shm,
                              void* parent,int fd,int width,int height,int x,int y,
                              CompositionGuard& guard) {
 if(!compositor||!subcompositor||!shm||!parent||fd<0||width<1||height<1||
    width>2048||height>2048||uint64_t(width)*height>2048)return false;
 Arg args[6]{};guard.surface=api.make(compositor,0,args,api.surface,4);
 if(!guard.surface)return false;
 args[1].o=guard.surface;args[2].o=parent;
 guard.sub=api.make(subcompositor,1,args,api.subsurface,1);if(!guard.sub)return false;
 configureSubsurface(api,guard.sub,parent,x,y);
 memset(args,0,sizeof(args));args[1].h=fd;args[2].i=width*height*4;
 guard.pool=api.make(shm,0,args,api.shmPool,1);if(!guard.pool)return false;
 memset(args,0,sizeof(args));args[2].i=width;args[3].i=height;args[4].i=width*4;
 // WL_SHM_FORMAT_ARGB8888, initialized once to fully transparent pixels.
 guard.buffer=api.make(guard.pool,0,args,api.buffer,1);if(!guard.buffer)return false;
 api.dispose(guard.pool,1);
 static void(*listener[])(void)={reinterpret_cast<void(*)(void)>(immutableReleased)};
 if(api.listen(guard.buffer,listener,nullptr)||
    !configureSurfaceRegions(api,compositor,guard.surface,width,height,false))return false;
 memset(args,0,sizeof(args));args[0].o=guard.buffer;api.send(guard.surface,1,args);
 args[0].i=0;args[1].i=0;args[2].i=width;args[3].i=height;
 api.send(guard.surface,2,args);api.send(guard.surface,6,nullptr);return true;
}
struct Probe:public std::enable_shared_from_this<Probe> {
 struct Bindings;struct Feedback;
 Bindings* bindings=nullptr;void* childSurface=nullptr;std::vector<Feedback>* feedbackList=nullptr;
 std::string workdir,runtime,session,path;
 int listener=-1,client=-1,directory=-1,drmFd=-1,nativeRotation=0,expectedWidth=0,expectedHeight=0,gemError=0;
 struct pen_parent_packet hello{};
 struct pen_touch_lease acceptedLease{};uint32_t acceptedGeneration=0;
 uint64_t connection=0,lastSerial=0,lastHideSerial=0,hidingSerial=0;
 bool clientReady=false,shown=false,clientBroken=false,ownerSeen=false,hiding=false,implicitBuffers=false,layoutKnown=false;
 Wl api;void* host=nullptr;void* parent=nullptr;void* window=nullptr;
 int width=0,height=0,x=0,y=0;
 void (*requestRender)(void*)=nullptr;
 std::thread thread;std::atomic<bool> quit{false},needCommit{false},geometryReady{false};
 std::atomic<uint64_t> submitted{0},presented{0},released{0},discarded{0},cacheHits{0},cacheMisses{0},zeroCopyFrames{0};
 std::atomic<uint64_t> leaseChecks{0},leaseRejections{0},futureLeaseRejections{0},expiredLeaseRejections{0},leaseWithdrawals{0},backendHideRequests{0};
 std::mutex mutex,lifecycle;std::string phase="new";std::vector<std::string> phases;
 struct Slot {void *proxy=nullptr,*params=nullptr;bool busy=false;uint32_t handle=0;Probe* owner=nullptr;pen_parent_packet sent{};uint64_t connection=0;};
 Slot slots[PEN_PARENT_SLOTS];
 void status(const char* s){std::lock_guard<std::mutex> lock(mutex);if(phase==s)return;phase=s;
  if(phases.size()==16)phases.erase(phases.begin());
  phases.push_back(phase);
  // Diagnostic implementation identity, not a device or permission pin. A
  // cached native module must not be mistaken for a newly installed candidate.
  std::ostringstream out;out<<"{\"implementation\":\"lease-snapshot-5\",\"session\":\""<<session<<"\",\"phase\":\""<<phase
   <<"\",\"submitted\":"<<submitted<<",\"presented\":"<<presented<<",\"released\":"<<released<<",\"discarded\":"<<discarded
   <<",\"cache_hits\":"<<cacheHits<<",\"cache_misses\":"<<cacheMisses<<",\"gem_errno\":"<<gemError
   <<",\"zero_copy_frames\":"<<zeroCopyFrames
   <<",\"lease_checks\":"<<leaseChecks<<",\"lease_rejections\":"<<leaseRejections
   <<",\"future_lease_rejections\":"<<futureLeaseRejections<<",\"expired_lease_rejections\":"<<expiredLeaseRejections
   <<",\"lease_withdrawals\":"<<leaseWithdrawals<<",\"backend_hide_requests\":"<<backendHideRequests
   <<",\"layout\":\""<<(!layoutKnown?"unknown":implicitBuffers?"implicit":"linear")<<"\",\"stages\":[";
  for(size_t i=0;i<phases.size();++i){if(i)out<<',';out<<'\"'<<phases[i]<<'\"';}out<<"]}";
  browser::process::writeSessionValue(workdir,"parent-display-status",out.str());}
 bool initialize() {
  std::lock_guard<std::mutex> lock(lifecycle);if(quit)return false;
  if(sizeof(void*)!=8 || !api.load()){status("wayland-api-missing");return false;}
  void* f=dlopen("libfalcon.so",RTLD_NOLOAD|RTLD_NOW);if(!f){status("falcon-missing");return false;}
  using Instance=void*(*)();using Getter=void*(*)(void*);
  auto instance=reinterpret_cast<Instance>(dlsym(f,"_ZN7greenui13WindowManager8instanceEv"));
  auto native=reinterpret_cast<Getter>(dlsym(f,"_ZN7greenui13WindowManager15getNativeWindowEv"));
  void* table=dlsym(f,"_ZTVN7greenui14WLNativeWindowE");
  requestRender=reinterpret_cast<void(*)(void*)>(dlsym(f,"_ZN7greenui12NativeWindow13requestRenderEv"));
  if(!instance||!native||!table||!requestRender){dlclose(f);status("native-api-missing");return false;}
  window=native(instance());
  if(!readable(window,280) || *reinterpret_cast<void**>(window)!=static_cast<char*>(table)+16){dlclose(f);status("not-wl-native-window");return false;}
  // This experiment validates this observed ABI before performing any writes.
  // It does not grant an unknown firmware a production compatibility profile.
  auto bytes=static_cast<char*>(window);
  memcpy(&width,bytes+8,4);memcpy(&height,bytes+12,4);
  int surfaceWidth=0,surfaceHeight=0;memcpy(&surfaceWidth,bytes+256,4);memcpy(&surfaceHeight,bytes+260,4);
  memcpy(&x,bytes+264,4);memcpy(&y,bytes+268,4);
  for(size_t at=128;at<=200;at+=8){void* p=nullptr;memcpy(&p,bytes+at,8);
   if(api.is(p,api.display)){if(host){dlclose(f);status("ambiguous-display");return false;}host=p;}
   if(api.is(p,api.surface)){if(parent){dlclose(f);status("ambiguous-parent");return false;}parent=p;}
  }
  dlclose(f);
  if(!host||!parent||width!=expectedWidth||height!=expectedHeight||width<64||height<64||width>2048||height>2048||x<0||y<0||
     width+x>surfaceWidth||height+y>surfaceHeight||uint64_t(width)*height>2097152){status("geometry-or-proxy-mismatch");return false;}
  geometryReady=true;status("initializing");thread=std::thread([this]{run();});return true;
 }
 static void global(void* data,void*,uint32_t id,const char* name,uint32_t version){
  auto* state=static_cast<Bindings*>(data);auto& a=state->self->api;
  const Interface* type=nullptr;void** target=nullptr;uint32_t requested=1;
  if(!strcmp(name,"wl_compositor")){type=a.compositor;target=&state->compositor;requested=4;}
  else if(!strcmp(name,"wl_shm")){type=a.shm;target=&state->shm;}
  else if(!strcmp(name,"wl_subcompositor")){type=a.subcompositor;target=&state->subcompositor;}
  else if(!strcmp(name,"wp_presentation")){type=&a.presentation;target=&state->presentation;}
  else if(!strcmp(name,"zwp_linux_dmabuf_v1")){type=&a.dmabuf;target=&state->dmabuf;requested=3;}
  if(!target||*target||version<requested)return;
  Arg args[4]{};args[0].u=id;args[1].s=name;args[2].u=requested;
  *target=a.make(state->registry,0,args,type,requested);
  if(target==&state->shm && *target){
   static void(*listener[])(void)={reinterpret_cast<void(*)(void)>(shmFormat)};
   a.listen(*target,listener,state);
  }
  if(target==&state->presentation && *target){
   static void(*listener[])(void)={reinterpret_cast<void(*)(void)>(clockId)};
   a.listen(*target,listener,state);
  }
  if(target==&state->dmabuf && *target){
   static void(*listener[])(void)={reinterpret_cast<void(*)(void)>(dmaFormat),reinterpret_cast<void(*)(void)>(dmaModifier)};
   a.listen(*target,listener,state);
  }
 }
 static void shmFormat(void*,void*,uint32_t){}
 static void dmaFormat(void* data,void*,uint32_t format){if(format==PEN_PARENT_XRGB)static_cast<Bindings*>(data)->xrgb=true;}
 static void dmaModifier(void* data,void*,uint32_t format,uint32_t hi,uint32_t lo){
  auto* b=static_cast<Bindings*>(data);if(format!=PEN_PARENT_XRGB)return;
  b->xrgb=true;
  if(!hi&&!lo)b->linear=true;
  if(hi==0x00ffffff && lo==0xffffffff)b->implicit=true;
 }
 static void removed(void*,void*,uint32_t){}
 static void syncDone(void* data,void*,uint32_t){*static_cast<bool*>(data)=true;}
 struct Frame {Probe* owner;pen_parent_packet packet;uint64_t connection;bool done=false;};
 static void syncOutput(void*,void*,void*){}
 static void presentedFrame(void* data,void*,uint32_t hi,uint32_t lo,uint32_t ns,uint32_t,uint32_t,uint32_t,uint32_t flags){
  auto* f=static_cast<Frame*>(data);const uint64_t sec=(uint64_t(hi)<<32)|lo;
  if(flags&8u)++f->owner->zeroCopyFrames; // wp_presentation_feedback.kind.zero_copy
  const uint64_t stamp=sec<=UINT64_MAX/1000000000 && ns<1000000000?sec*1000000000+ns:0;
  finishFeedback(f,stamp);
 }
 static void discardedFrame(void* data,void*){finishFeedback(static_cast<Frame*>(data),0);}
 static void finishFeedback(Frame* f,uint64_t stamp){f->done=true;auto* self=f->owner;
  if(!stamp)++self->discarded;
  if(self->client>=0 && self->connection==f->connection){
   auto reply=f->packet;reply.kind=PEN_PARENT_PRESENTED;reply.presented_ns=stamp;
   reply.visible=stamp!=0;if(pen_parent_send(self->client,&reply,nullptr,0))self->clientBroken=true;++self->presented;}}
 static void release(void* data,void* proxy){auto* slot=static_cast<Slot*>(data);if(slot->proxy!=proxy || !slot->busy)return;
  slot->busy=false;auto* self=slot->owner;
  if(self->client>=0&&slot->connection==self->connection){auto reply=slot->sent;reply.kind=PEN_PARENT_RELEASE;if(pen_parent_send(self->client,&reply,nullptr,0))self->clientBroken=true;}
  if(!slot->handle)self->api.dispose(slot->proxy);
  ++self->released;}
 static void clockId(void* data,void*,uint32_t clock){static_cast<Bindings*>(data)->clock=clock;}
 struct Bindings {Probe* self;void *queue=nullptr,*registry=nullptr,*compositor=nullptr,*subcompositor=nullptr,*presentation=nullptr,*dmabuf=nullptr,*shm=nullptr;
  uint32_t clock=UINT32_MAX;bool xrgb=false,linear=false,implicit=false;};
 bool pump(Bindings& b,int delay=2) {
  if(api.pending(host,b.queue)<0)return false;
  while(api.prepare(host,b.queue)!=0){if(api.pending(host,b.queue)<0)return false;}
  if(api.flush(host)<0 && errno!=EAGAIN){api.cancel(host);return false;}
  pollfd p[3]={{api.fd(host),POLLIN,0},{listener,POLLIN,0},{client,POLLIN,0}};
  int r=poll(p,3,delay);
  if(r>0&&(p[0].revents&POLLIN)){if(api.read(host)<0)return false;}else api.cancel(host);
  return (r>=0 || errno==EINTR) && !(p[0].revents&(POLLERR|POLLHUP|POLLNVAL));
 }
 bool sync(Bindings& b,void* wrapped) {
  Arg args[1]{};void* callback=api.make(wrapped,0,args,api.callback,1);if(!callback)return false;
  bool done=false;static void(*listener[])(void)={reinterpret_cast<void(*)(void)>(syncDone)};
  api.listen(callback,listener,&done);const auto end=now()+2000;
  while(!done && !quit && now()<end)if(!pump(b))break;
  api.destroy(callback);return done;
 }
 std::string readSmall(const char* name) {
  char data[128];int fd=openat(directory,name,O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
  if(fd<0)return {};
  struct stat st{};ssize_t n=-1;
  if(!fstat(fd,&st)&&S_ISREG(st.st_mode)&&st.st_uid==geteuid()&&st.st_size>0&&st.st_size<=127)n=read(fd,data,127);
  close(fd);return n>0?std::string(data,size_t(n)):std::string();
 }
 bool allowed() {
  ++leaseChecks;auto denied=[this]{++leaseRejections;return false;};
  if(readSmall("browser-stop.request")==session)return denied();
  auto value=readSmall("display-generation");
  const auto generation=pen_display_generation(value.c_str(),session.c_str());
  struct pen_display_lease lease{};
  if(!generation || !pen_display_read(directory,&lease))return denied();
  const uint64_t ns=nowNs();
  if(!ns || generation!=hello.generation)return denied();
  if(acceptedGeneration!=generation){memset(&acceptedLease,0,sizeof(acceptedLease));acceptedGeneration=generation;}
  if(lease.focus.observed_ns>ns)++futureLeaseRejections;
  else if(ns-lease.focus.observed_ns>=PEN_TOUCH_LEASE_NS)++expiredLeaseRejections;
  if(!pen_display_accept(&lease,&acceptedLease,session.c_str(),generation,ns))return denied();
  acceptedLease=lease.focus;return pen_display_granted(&lease)?true:denied();
 }
 bool acceptClient() {
  if(client>=0)return true;
  int fd=accept4(listener,nullptr,nullptr,SOCK_CLOEXEC|SOCK_NONBLOCK);
  if(fd<0)return errno==EAGAIN||errno==EWOULDBLOCK||errno==EINTR;
  ucred cred{};socklen_t length=sizeof(cred);char path[64],image[4096];
  bool ok=!getsockopt(fd,SOL_SOCKET,SO_PEERCRED,&cred,&length)&&cred.uid==geteuid();
  snprintf(path,sizeof(path),"/proc/%d/exe",cred.pid);const auto n=ok?readlink(path,image,sizeof(image)):-1;
  if(n<=0||std::string(image,size_t(n))!=runtime+"/weston"){close(fd);return true;}
  client=fd;++connection;clientReady=false;clientBroken=false;lastSerial=lastHideSerial=hidingSerial=0;hiding=false;status("client-connected");return true;
 }
 bool ownerAlive() {
  int fd=openat(directory,"session.lock",O_RDWR|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
  if(fd<0)return !ownerSeen;
  struct stat st{};bool valid=!fstat(fd,&st)&&S_ISREG(st.st_mode)&&st.st_uid==geteuid()&&(st.st_mode&0777)==0600;
  bool alive=valid && flock(fd,LOCK_EX|LOCK_NB)<0 && (errno==EWOULDBLOCK||errno==EAGAIN);
  if(valid&&!alive)flock(fd,LOCK_UN);
  close(fd);if(alive)ownerSeen=true;return alive||!ownerSeen;
 }
 bool closeGem(uint32_t handle){
  if(!handle)return true;
  int result=pen_parent_drm_close(drmFd,handle);
  if(result){gemError=errno;status("gem-release-failed");return false;}return true;
 }
 bool clearSlots(){bool result=true;for(auto& slot:slots){api.dispose(slot.proxy);api.dispose(slot.params);
  if(!closeGem(slot.handle))result=false;
  slot.handle=0;slot.busy=false;}return result;}
 uint32_t importGem(int fd){
  if(drmFd<0)return 0;
  uint32_t handle=pen_parent_drm_import(drmFd,fd);
  if(!handle)gemError=errno;
  return handle;
 }
 bool configure(Bindings& b,const pen_parent_packet& packet,int* fds,unsigned count) {
  (void)b;
  bool valid=count==0 && packet.kind==PEN_PARENT_HELLO && !packet.serial &&
   packet.width==unsigned(nativeRotation%180?height:width)&&packet.height==unsigned(nativeRotation%180?width:height)&&packet.rotation==unsigned(nativeRotation)&&
   !memcmp(packet.session,session.data(),32)&&
   packet.generation==pen_display_generation(readSmall("display-generation").c_str(),session.c_str());
  for(unsigned i=0;i<count;++i)close(fds[i]);
  if(!valid){clearSlots();return false;}
  hello=packet;auto reply=packet;reply.kind=PEN_PARENT_READY;
  clientReady=pen_parent_send(client,&reply,nullptr,0)==0;status(clientReady?"ready":"hello-reply-failed");return clientReady;
 }
 struct Feedback {void* proxy;std::unique_ptr<Frame> frame;};
 static void imported(void* data,void*,void* buffer){
  auto* slot=static_cast<Slot*>(data);auto* self=slot->owner;self->api.dispose(slot->params);
  slot->proxy=buffer;
  static void(*listener[])(void)={reinterpret_cast<void(*)(void)>(release)};
  if(self->api.listen(buffer,listener,slot) || !self->attach(*slot)){self->clientBroken=true;}
 }
 static void importFailed(void* data,void*){
  auto* slot=static_cast<Slot*>(data);slot->owner->api.dispose(slot->params);
  slot->owner->status("dma-import-failed");slot->owner->clientBroken=true;
 }
 bool attach(Slot& slot) {
  if(client<0 || slot.connection!=connection || hiding || !allowed()) {
   auto reply=slot.sent;reply.kind=PEN_PARENT_PRESENTED;reply.visible=0;reply.presented_ns=0;
   if(client>=0 && slot.connection==connection && pen_parent_send(client,&reply,nullptr,0))return false;
   release(&slot,slot.proxy);return true;
  }
  Arg args[4]{};args[0].o=slot.proxy;api.send(childSurface,1,args);
  args[0].i=0;args[1].i=0;args[2].i=width;args[3].i=height;api.send(childSurface,2,args);
  memset(args,0,sizeof(args));args[0].o=childSurface;
  Feedback f;f.frame.reset(new Frame{this,slot.sent,connection,false});
  f.proxy=api.make(bindings->presentation,1,args,&api.feedback,1);
  static void(*feedbackListener[])(void)={reinterpret_cast<void(*)(void)>(syncOutput),
   reinterpret_cast<void(*)(void)>(presentedFrame),reinterpret_cast<void(*)(void)>(discardedFrame)};
  if(!f.proxy||api.listen(f.proxy,feedbackListener,f.frame.get())){if(f.proxy)api.destroy(f.proxy);return false;}
  feedbackList->push_back(std::move(f));api.send(childSurface,6,nullptr);shown=true;++submitted;return true;
 }
 bool receive(Bindings& b,void* surface,std::vector<Feedback>& feedbacks) {
  pen_parent_packet packet{};int fds[PEN_PARENT_SLOTS];unsigned count=0;
  int n=pen_parent_receive(client,&packet,fds,&count);if(n==0)return true;if(n<0)return false;
  if(!clientReady)return configure(b,packet,fds,count);
  if(!pen_parent_same(&packet,&hello)){for(unsigned i=0;i<count;++i)close(fds[i]);return false;}
  if(packet.kind==PEN_PARENT_HIDE && !count && packet.serial>lastHideSerial){
   ++backendHideRequests;lastHideSerial=hidingSerial=packet.serial;Arg args[3]{};api.send(surface,1,args);api.send(surface,6,nullptr);shown=false;hiding=true;return true;}
  if(packet.kind!=PEN_PARENT_FRAME || count!=1 || packet.serial<=lastSerial || !packet.epoch || slots[packet.slot].busy || feedbacks.size()>=8) {
   for(unsigned i=0;i<count;++i)close(fds[i]);
   return false;}
  const int fd=fds[0];struct stat st{};
  if(packet.source_pitch<packet.width*4 || fstat(fd,&st) || st.st_size<0 ||
     uint64_t(packet.source_pitch)*packet.height+packet.source_offset>uint64_t(st.st_size) ||
     uint64_t(packet.source_pitch)*packet.height+packet.source_offset>32*1024*1024) {close(fd);return false;}
  lastSerial=packet.serial;
  hiding=false;
  if(!allowed()) {close(fd);
   auto reply=packet;reply.kind=PEN_PARENT_PRESENTED;reply.visible=0;reply.presented_ns=0;
   if(pen_parent_send(client,&reply,nullptr,0))return false;
   reply.kind=PEN_PARENT_RELEASE;return pen_parent_send(client,&reply,nullptr,0)==0;
  }
  auto& slot=slots[packet.slot];uint32_t handle=importGem(fd);
  // GEM handles are identity keys in this one owned DRM file, not model pins.
  // Keep the import alive until eviction so a recycled numeric handle cannot
  // alias a different buffer. Repeated PRIME imports do not add handle refs.
  if(handle)for(auto& other:slots)if(&other!=&slot && other.handle==handle){
   if(other.busy || other.params){close(fd);return false;}
   api.dispose(other.proxy);other.handle=0;
  }
  bool reuse=handle && slot.handle==handle && slot.proxy &&
      slot.sent.source_pitch==packet.source_pitch && slot.sent.source_offset==packet.source_offset;
  if(!reuse){
   api.dispose(slot.proxy);api.dispose(slot.params);
   if(slot.handle!=handle && !closeGem(slot.handle)){close(fd);return false;}
   slot.handle=handle;++cacheMisses;
  }else ++cacheHits;
  slot.busy=true;slot.sent=packet;slot.connection=connection;
  if(reuse){close(fd);return attach(slot);}
  slot.owner=this;Arg args[6]{};slot.params=api.make(b.dmabuf,1,args,&api.params,3);
  if(!slot.params){close(fd);return false;}
  static void(*listener[])(void)={reinterpret_cast<void(*)(void)>(imported),reinterpret_cast<void(*)(void)>(importFailed)};
  if(api.listen(slot.params,listener,&slot)){close(fd);return false;}
  args[0].h=fd;args[1].u=0;args[2].u=packet.source_offset;args[3].u=packet.source_pitch;
  args[4].u=implicitBuffers?0x00ffffff:0;args[5].u=implicitBuffers?0xffffffff:0;
  api.send(slot.params,1,args);close(fd);
  args[0].i=packet.width;args[1].i=packet.height;args[2].u=packet.format;args[3].u=0;
  api.send(slot.params,2,args);return true;
 }
 void run() {
  Bindings b{this};void *wrapped=nullptr,*surface=nullptr,*sub=nullptr;
  CompositionGuard guard;
  std::vector<Feedback> feedbacks;
  try {
  feedbacks.reserve(8);
  do {
   b.queue=api.createQueue(host);if(!b.queue){status("queue-failed");break;}
   wrapped=api.wrapper(host);if(!wrapped){status("wrapper-failed");break;}api.setQueue(wrapped,b.queue);
   Arg args[6]{};b.registry=api.make(wrapped,1,args,api.registry,1);
   if(!b.registry){status("registry-failed");break;}
   static void(*registryListener[])(void)={reinterpret_cast<void(*)(void)>(global),reinterpret_cast<void(*)(void)>(removed)};
   api.listen(b.registry,registryListener,&b);
   if(!sync(b,wrapped)||!sync(b,wrapped)||!b.compositor||!b.subcompositor||!b.presentation||!b.dmabuf||!b.shm||!b.xrgb||(!b.linear&&!b.implicit)||b.clock!=CLOCK_MONOTONIC){status("parent-capability-missing");break;}
   implicitBuffers=!b.linear;layoutKnown=true;
   surface=api.make(b.compositor,0,args,api.surface,4);
   if(!surface){status("child-create-failed");break;}
   args[1].o=surface;args[2].o=parent;sub=api.make(b.subcompositor,1,args,api.subsurface,1);
   if(!sub){status("child-create-failed");break;}
   configureSubsurface(api,sub,parent,x,y);
   args[0].i=pen_parent_buffer_transform(nativeRotation);api.send(surface,7,args);
   if(!configureSurfaceRegions(api,b.compositor,surface,width,height)){status("surface-region-failed");break;}
   uint64_t cursorWidth=0,cursorHeight=0;
   if(pen_parent_drm_cursor_limits(drmFd,&cursorWidth,&cursorHeight)||!cursorWidth||!cursorHeight){status("composition-guard-capability-missing");break;}
   int guardWidth=1,guardHeight=1;
   const uint64_t cursorLimit=std::max(cursorWidth,cursorHeight);
   if(cursorLimit<unsigned(width))guardWidth=int(cursorLimit)+1;
   else if(cursorLimit<unsigned(height))guardHeight=int(cursorLimit)+1;
   else {status("composition-guard-cursor-limit");break;}
   // A transparent immutable SHM child cannot use an overlay or cursor plane.
   // Its overlap keeps this DMA-BUF view in Weston renderer composition. No
   // browser pixel readback/copy or system-wide plane setting is involved.
   int guardFd=int(syscall(SYS_memfd_create,"pen-parent-guard",MFD_CLOEXEC));
   const size_t guardBytes=size_t(guardWidth)*guardHeight*4;
   if(guardFd<0||ftruncate(guardFd,guardBytes)){if(guardFd>=0)close(guardFd);status("composition-guard-memory-failed");break;}
   const bool guarded=configureCompositionGuard(api,b.compositor,b.subcompositor,b.shm,surface,
     guardFd,guardWidth,guardHeight,(width-guardWidth)/2,(height-guardHeight)/2,guard);
   close(guardFd);
   if(!guarded){status("composition-guard-create-failed");break;}
   bindings=&b;childSurface=surface;feedbackList=&feedbacks;
   needCommit=true;
   {auto self=shared_from_this();JQuick::sp<JQuick::Handler> h=new JQuick::Handler(JQuick::Looper::getMainLooper());
    h->post(new JQuick::std::FunctionalTask([self]{if(!self->quit&&self->needCommit.exchange(false))self->requestRender(self->window);}));}
   status("listening");uint64_t checked=0;
   while(!quit) {
    if(now()-checked>=50) {
     checked=now();if(readSmall("browser-session")!=session || !ownerAlive())break;
     if(shown&&!allowed()) {++leaseWithdrawals;memset(args,0,sizeof(args));api.send(surface,1,args);api.send(surface,6,nullptr);shown=false;}
    }
    if(!acceptClient()){status("accept-failed");break;}
    if(client>=0&&(clientBroken||!receive(b,surface,feedbacks))) {
     close(client);client=-1;clientReady=false;++connection;
     memset(args,0,sizeof(args));api.send(surface,1,args);api.send(surface,6,nullptr);shown=false;
     uint64_t end=now()+1500;
     while(now()<end && std::any_of(std::begin(slots),std::end(slots),[](const Slot& s){return s.params!=nullptr;}))if(!pump(b,10))break;
     for(auto& f:feedbacks)api.destroy(f.proxy);
     feedbacks.clear();clearSlots();
    }
    if(!pump(b,feedbacks.empty()?10:2)){status("parent-disconnected");break;}
    for(auto it=feedbacks.begin();it!=feedbacks.end();) {
     if(it->frame->done){api.destroy(it->proxy);it=feedbacks.erase(it);}else ++it;
    }
    if(hiding && clientReady && feedbacks.empty() &&
       std::none_of(std::begin(slots),std::end(slots),[](const Slot& s){return s.busy;})) {
     if(!clearSlots() || !sync(b,wrapped))break;
     auto reply=hello;reply.kind=PEN_PARENT_DRAINED;reply.serial=hidingSerial;
     if(pen_parent_send(client,&reply,nullptr,0))clientBroken=true;
     hiding=false;
    }
   }
  }while(false);
  } catch(...) {status("parent-worker-failed");}
  if(surface){Arg args[3]{};api.send(surface,1,args);api.send(surface,6,nullptr);api.flush(host);}
  hiding=true;
  {uint64_t end=now()+1500;while(now()<end&&std::any_of(std::begin(slots),std::end(slots),[](const Slot& s){return s.params!=nullptr;}))if(!pump(b,10))break;}
  for(auto& f:feedbacks)api.destroy(f.proxy);
  clearSlots();
  guard.reset(api);
  api.dispose(sub);api.dispose(surface);api.dispose(b.subcompositor);
  api.dispose(b.dmabuf);
  api.flush(host);
  if(b.compositor)api.destroy(b.compositor);
  if(b.shm)api.destroy(b.shm);
  api.dispose(b.presentation);
  if(b.registry)api.destroy(b.registry);
  if(wrapped)api.wrapperDestroy(wrapped);
  if(b.queue)api.queueDestroy(b.queue);
  if(client>=0){close(client);client=-1;}if(listener>=0){close(listener);listener=-1;}
  if(!path.empty()){unlink((path+"/display.sock").c_str());rmdir(path.c_str());}
  if(drmFd>=0){close(drmFd);drmFd=-1;}
  status("stopped");
 }
 void stop(){quit=true;std::lock_guard<std::mutex> lock(lifecycle);if(thread.joinable())thread.join();
  if(listener>=0){close(listener);listener=-1;}if(client>=0){close(client);client=-1;}
  if(!path.empty()){unlink((path+"/display.sock").c_str());rmdir(path.c_str());}}
 ~Probe(){stop();if(directory>=0)close(directory);if(drmFd>=0)close(drmFd);}
};
std::mutex activeMutex;
std::shared_ptr<Probe> active;
}
namespace browser {namespace parent_surface {
bool start(const std::string& workdir,const std::string& runtime,const std::string& session,const std::string& drmDevice,
           int nativeWidth,int nativeHeight,int rotation,std::string& socket,std::string& error) {
 std::lock_guard<std::mutex> lock(activeMutex);
 if(active){active->stop();active.reset();}
 if(session.size()!=32 || session.find_first_not_of("0123456789abcdef")!=std::string::npos ||
    rotation<0 || rotation>270 || rotation%90){error="invalid parent surface session";return false;}
 auto p=std::make_shared<Probe>();p->workdir=workdir;p->runtime=runtime;p->session=session;
 p->nativeRotation=rotation;p->expectedWidth=nativeWidth;p->expectedHeight=nativeHeight;
 if(pen_drm_device_valid(drmDevice.c_str())) {
  p->drmFd=open(drmDevice.c_str(),O_RDWR|O_CLOEXEC|O_NOFOLLOW);struct stat device{};
  if(p->drmFd<0)p->gemError=errno;
  if(p->drmFd>=0 && (fstat(p->drmFd,&device)||!S_ISCHR(device.st_mode)||major(device.st_rdev)!=226)) {
   close(p->drmFd);p->drmFd=-1;p->gemError=ENODEV;
  }
 }
 p->directory=open(workdir.c_str(),O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);
 struct stat st{};
 if(p->directory<0 || fstat(p->directory,&st) || st.st_uid!=geteuid() || (st.st_mode&0777)!=0700){error="parent surface workdir is not private";return false;}
 p->path="/run/pen-parent-"+session;
 if(mkdir(p->path.c_str(),0700)){error="parent surface directory unavailable";return false;}
 socket=p->path+"/display.sock";
 sockaddr_un address{};address.sun_family=AF_UNIX;
 if(socket.size()>=sizeof(address.sun_path)){rmdir(p->path.c_str());error="parent surface socket path";return false;}
 memcpy(address.sun_path,socket.c_str(),socket.size()+1);
 p->listener=::socket(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK|SOCK_CLOEXEC,0);
 if(p->listener<0 || bind(p->listener,reinterpret_cast<sockaddr*>(&address),sizeof(address)) ||
    chmod(socket.c_str(),0600) || listen(p->listener,1)) {
  if(p->listener>=0)close(p->listener);
  p->listener=-1;unlink(socket.c_str());rmdir(p->path.c_str());
  error="parent surface listener failed";return false;
 }
 active=p;JQuick::sp<JQuick::Handler> handler=new JQuick::Handler(JQuick::Looper::getMainLooper());
 if(!handler->post(new JQuick::std::FunctionalTask([p]{try{if(!p->initialize())p->stop();}catch(...){p->status("parent-initialize-failed");p->stop();}}))) {
  p->stop();active.reset();error="parent surface UI queue unavailable";return false;
 }
 return true;
}
void stop(const std::string& session){std::lock_guard<std::mutex> lock(activeMutex);
 if(active && active->session==session){active->stop();active.reset();}}
} }

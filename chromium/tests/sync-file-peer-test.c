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
 * Real client/server marshaling around the production queue. The stub server
 * models release events, not GPU work, DMA-fence validity or scanout. */
#define _GNU_SOURCE
#include <assert.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/eventfd.h>
#include <sys/socket.h>
#include <unistd.h>
#include <wayland-client.h>
#include <wayland-server.h>
#include "linux-explicit-synchronization-unstable-v1-client-protocol.h"
#include "linux-explicit-synchronization-unstable-v1-server-protocol.h"
#include "ui/ozone/platform/wayland/host/wayland_sync_file.h"

struct world {
  struct wl_display *server, *client;
  struct wl_registry* registry;
  struct wl_compositor* compositor;
  struct zwp_linux_explicit_synchronization_v1* manager;
  struct wl_resource* releases[96];
  unsigned created, acquires;
};
static void destroy_resource(struct wl_client* c, struct wl_resource* r) { (void)c;wl_resource_destroy(r); }
static void commit_surface(struct wl_client* c, struct wl_resource* r) { (void)c;(void)r; }
static const struct wl_surface_interface surface_impl = {.destroy=destroy_resource,.commit=commit_surface};
static void create_surface(struct wl_client* c,struct wl_resource* r,uint32_t id) {
  struct wl_resource* surface=wl_resource_create(c,&wl_surface_interface,1,id);assert(surface);
  wl_resource_set_implementation(surface,&surface_impl,wl_resource_get_user_data(r),NULL);
}
static const struct wl_compositor_interface compositor_impl={.create_surface=create_surface};
static void bind_compositor(struct wl_client* c,void* data,uint32_t version,uint32_t id) {
  (void)version;struct wl_resource* r=wl_resource_create(c,&wl_compositor_interface,1,id);assert(r);
  wl_resource_set_implementation(r,&compositor_impl,data,NULL);
}
static void acquire(struct wl_client* c,struct wl_resource* r,int32_t fd) {
  (void)c;assert(fcntl(fd,F_GETFD)>=0);++((struct world*)wl_resource_get_user_data(r))->acquires;close(fd);
}
static void release_destroyed(struct wl_resource* r) {
  struct world* w=wl_resource_get_user_data(r);
  for(unsigned i=0;i<w->created;++i)if(w->releases[i]==r)w->releases[i]=NULL;
}
static void get_release(struct wl_client* c,struct wl_resource* r,uint32_t id) {
  struct world* w=wl_resource_get_user_data(r);assert(w->created<96);
  struct wl_resource* release=wl_resource_create(c,&zwp_linux_buffer_release_v1_interface,1,id);assert(release);
  w->releases[w->created++]=release;
  wl_resource_set_implementation(release,NULL,w,release_destroyed);
}
static const struct zwp_linux_surface_synchronization_v1_interface sync_impl={
  .destroy=destroy_resource,.set_acquire_fence=acquire,.get_release=get_release};
static void get_sync(struct wl_client* c,struct wl_resource* r,uint32_t id,struct wl_resource* surface) {
  assert(surface);struct wl_resource* sync=wl_resource_create(c,&zwp_linux_surface_synchronization_v1_interface,2,id);assert(sync);
  wl_resource_set_implementation(sync,&sync_impl,wl_resource_get_user_data(r),NULL);
}
static const struct zwp_linux_explicit_synchronization_v1_interface manager_impl={
  .destroy=destroy_resource,.get_synchronization=get_sync};
static void bind_manager(struct wl_client* c,void* data,uint32_t version,uint32_t id) {
  struct wl_resource* r=wl_resource_create(c,&zwp_linux_explicit_synchronization_v1_interface,version,id);assert(r);
  wl_resource_set_implementation(r,&manager_impl,data,NULL);
}
static void global(void* data,struct wl_registry* registry,uint32_t name,const char* interface,uint32_t version) {
  struct world* w=data;
  if(!strcmp(interface,"wl_compositor"))w->compositor=wl_registry_bind(registry,name,&wl_compositor_interface,1);
  if(!strcmp(interface,"zwp_linux_explicit_synchronization_v1")) {
    assert(version==2);w->manager=wl_registry_bind(registry,name,&zwp_linux_explicit_synchronization_v1_interface,2);
  }
}
static void removed(void* d,struct wl_registry* r,uint32_t n) { (void)d;(void)r;(void)n; }
static bool pump(struct world* w) {
  for(int i=0;i<12;++i) {
    if(wl_display_flush(w->client)<0 && errno!=EAGAIN)return false;
    assert(wl_event_loop_dispatch(wl_display_get_event_loop(w->server),0)>=0);
    wl_display_flush_clients(w->server);
    struct pollfd p={.fd=wl_display_get_fd(w->client),.events=POLLIN};
    if(poll(&p,1,0)>0) { if(wl_display_dispatch(w->client)<0)return false; }
    else if(wl_display_dispatch_pending(w->client)<0)return false;
  }
  return true;
}
static unsigned fds(void) {
  DIR* d=opendir("/proc/self/fd");assert(d);unsigned n=0;struct dirent* e;
  while((e=readdir(d)))if(e->d_name[0]!='.')++n;
  closedir(d);return n;
}
static void emit(struct world* w,unsigned index,bool fenced) {
  struct wl_resource* r=w->releases[index];assert(r);
  if(fenced) {
    int fd=eventfd(7,EFD_CLOEXEC);assert(fd>=0);
    zwp_linux_buffer_release_v1_send_fenced_release(r,fd);close(fd);
  } else zwp_linux_buffer_release_v1_send_immediate_release(r);
  wl_resource_destroy(r);
}
struct result {
  unsigned released,cancelled;
  bool fenced,destroy;
  struct wayland_sync_file_surface** owner;
};
static void released(void* data,int fd) {
  struct result* r=data;assert(!r->released && !r->cancelled);++r->released;
  if(fd>=0) {
    uint64_t value=0;assert(fcntl(fd,F_GETFD)&FD_CLOEXEC);assert(read(fd,&value,sizeof(value))==sizeof(value) && value==7);
    close(fd);r->fenced=true;
  }
  if(r->destroy) {wayland_sync_file_destroy(*r->owner);*r->owner=NULL;}
}
static void cancelled(void* data) { struct result* r=data;assert(!r->released && !r->cancelled);++r->cancelled; }
static const struct wayland_sync_file_callbacks callbacks={released,cancelled};
int main(int argc,char** argv) {
  assert(argc==2);unsigned before=fds();struct world w={0};
  w.server=wl_display_create();assert(w.server);
  assert(wl_global_create(w.server,&wl_compositor_interface,1,&w,bind_compositor));
  assert(wl_global_create(w.server,&zwp_linux_explicit_synchronization_v1_interface,2,&w,bind_manager));
  int pair[2];assert(!socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,pair));
  assert(wl_client_create(w.server,pair[0]));w.client=wl_display_connect_to_fd(pair[1]);assert(w.client);
  w.registry=wl_display_get_registry(w.client);
  static const struct wl_registry_listener registry_listener={global,removed};
  assert(!wl_registry_add_listener(w.registry,&registry_listener,&w));assert(pump(&w));assert(w.manager && w.compositor);
  struct wl_surface* surface=wl_compositor_create_surface(w.compositor);assert(surface);
  struct wayland_sync_file_surface* owner=wayland_sync_file_create(w.manager,surface);assert(owner);
  struct result results[34]={0};int borrowed=eventfd(1,EFD_CLOEXEC);assert(borrowed>=0);
  if(!strcmp(argv[1],"invalid")) {
    assert(!wayland_sync_file_create(NULL,surface));assert(!wayland_sync_file_prepare(owner,-2,&callbacks,&results[0]));
    assert(!wayland_sync_file_prepare(owner,borrowed,NULL,&results[0]));assert(!wayland_sync_file_pending(owner));
  } else {
    unsigned count=!strcmp(argv[1],"limit")?32:3;
    for(unsigned i=0;i<count;++i) {
      assert(wayland_sync_file_prepare(owner,borrowed,&callbacks,&results[i]));
      assert(!wayland_sync_file_prepare(owner,borrowed,&callbacks,&results[33]));
      assert(fcntl(borrowed,F_GETFD)>=0);
      wl_surface_commit(surface);wayland_sync_file_committed(owner);assert(pump(&w));
      assert(!results[i].released && !results[i].cancelled);
    }
    assert(w.created==count && w.acquires==count && wayland_sync_file_pending(owner)==count);
    if(!strcmp(argv[1],"ordered")) {
      emit(&w,1,true);assert(pump(&w));assert(results[1].released && results[1].fenced);
      emit(&w,0,false);emit(&w,2,true);assert(pump(&w));assert(!wayland_sync_file_pending(owner));
      assert(results[0].released && !results[0].fenced && results[2].released && results[2].fenced);
    } else if(!strcmp(argv[1],"reentrant")) {
      results[1].destroy=true;results[1].owner=&owner;
      emit(&w,1,true);assert(pump(&w));assert(!owner);
      assert(results[1].released && results[0].cancelled && results[2].cancelled);
    } else if(!strcmp(argv[1],"cancel")) {
      emit(&w,0,true); /* Queued event after its local proxy is cancelled. */
      wayland_sync_file_destroy(owner);owner=NULL;assert(pump(&w));
      for(unsigned i=0;i<count;++i)assert(results[i].cancelled && !results[i].released);
    } else if(!strcmp(argv[1],"limit")) {
      assert(!wayland_sync_file_prepare(owner,borrowed,&callbacks,&results[33]) && errno==EBUSY);
      assert(!results[33].released && !results[33].cancelled);
    } else if(!strcmp(argv[1],"disconnect")) {
      wl_display_destroy_clients(w.server);assert(!pump(&w));
    } else assert(0);
  }
  assert(fcntl(borrowed,F_GETFD)>=0);close(borrowed);
  wayland_sync_file_destroy(owner);
  wl_surface_destroy(surface);zwp_linux_explicit_synchronization_v1_destroy(w.manager);
  wl_compositor_destroy(w.compositor);wl_registry_destroy(w.registry);
  wl_display_disconnect(w.client);wl_display_destroy_clients(w.server);wl_display_destroy(w.server);
  assert(fds()==before);
  printf("sync-file %s: exact releases, cancellation and FD balance passed\n",argv[1]);return 0;
}

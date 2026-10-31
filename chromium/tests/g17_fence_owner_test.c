/* SPDX-License-Identifier: GPL-2.0-only */
/* Kernel services are explicit host boundaries; driver methods are extracted. */
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define MALI_USE_CSF 0
#define CONFIG_OF 1
#define GFP_KERNEL 0
#define __exit
#define READ_ONCE(x) (x)
#define BUILD_BUG_ON(x) _Static_assert(!(x), #x)
#define container_of(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
#define DEFINE_SPINLOCK(n) int n
#define KBASE_EXPORT_TEST_API(x)
#define WARN_ON(x) assert(!(x))
#define unlikely(x) (x)
#define pr_err(...) assert(0)
#define scnprintf snprintf
#define atomic_inc_return(p) (++*(p))
enum { MODULE_STATE_LIVE, MODULE_STATE_COMING, MODULE_STATE_GOING };
static struct module { int state; } module = { MODULE_STATE_LIVE };
static typeof(module) *current_module = &module;
#define THIS_MODULE current_module
static atomic_int module_refs, allocations, callbacks_finished, exited, barrier_entered;
static bool fail_get, fail_alloc, fail_sync, fail_fd;
static pthread_mutex_t rcu_lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t rcu_cond = PTHREAD_COND_INITIALIZER;
static bool callback_started, allow_callback, callback_put, allow_return;
struct rcu_head { struct rcu_head *next; void (*func)(struct rcu_head *); };
static struct rcu_head *pending;
static bool try_module_get(void *m) {
  (void)m;
  if (fail_get || module.state == MODULE_STATE_GOING) return false;
  ++module_refs;
  return true;
}
static void module_put(void *m) {
  (void)m;
  assert(module_refs > 0);
  --module_refs;
  pthread_mutex_lock(&rcu_lock);
  if (callback_started) {
    callback_put = true;
    pthread_cond_broadcast(&rcu_cond);
    while (!allow_return) pthread_cond_wait(&rcu_cond, &rcu_lock);
  }
  pthread_mutex_unlock(&rcu_lock);
}
static void *kzalloc(size_t n, int flags) {
  (void)flags;
  if (fail_alloc) return NULL;
  void *p = calloc(1,n);
  assert(p); ++allocations;
  return p;
}
static void kfree(void *p) { assert(p); --allocations; free(p); }
struct dma_fence;
struct dma_fence_ops {
  void (*wait)(void);
  const char *(*get_driver_name)(struct dma_fence *);
  const char *(*get_timeline_name)(struct dma_fence *);
  bool (*enable_signaling)(struct dma_fence *);
  void (*fence_value_str)(struct dma_fence *,char *,int);
  void (*release)(struct dma_fence *);
};
struct dma_fence { const struct dma_fence_ops *ops; unsigned long long seqno; int refs; };
struct kbase_jd_atom { struct { struct dma_fence *fence; int seqno; unsigned long context; } dma_fence; };
static const char *kbase_drv_name="mali", *kbase_timeline_name="timeline";
static void dma_fence_default_wait(void) { }
static void dma_fence_init(struct dma_fence *f, const struct dma_fence_ops *ops, int *lock,
                          unsigned long context, int seqno) {
  (void)lock; (void)context; f->ops=ops; f->seqno=seqno; f->refs=1;
}
static void dma_fence_get(struct dma_fence *f) { assert(f->refs>0); ++f->refs; }
static void dma_fence_put(struct dma_fence *f) {
  assert(f->refs>0);
  if (!--f->refs) { if (f->ops->release) f->ops->release(f); else kfree(f); }
}
static void call_rcu(struct rcu_head *h, void (*fn)(struct rcu_head *)) {
  assert(!pending); h->func=fn; pending=h;
}
#include "fence_owner.inc"
#ifndef OLD_FENCE_CONTROL
/* Host adapter for the ASM tail transfer, NOT proof of its ARM64 ABI. */
void pen_mali_fence_release(struct dma_fence *f) {
  struct pen_mali_owned_fence *o=container_of(f,struct pen_mali_owned_fence,fence);
  call_rcu(&o->retire,pen_mali_fence_free_rcu);
}
#endif
#include "fence_ops.inc"
#include "fence_factory.inc"
#include "fence_remove.inc"
struct file { struct dma_fence *fence; int refs; };
struct sync_file { struct file *file; };
static struct sync_file exported;
static struct sync_file *sync_file_create(struct dma_fence *f) {
  if (fail_sync) return NULL;
  exported.file=calloc(1,sizeof(*exported.file)); assert(exported.file);
  exported.file->fence=f; exported.file->refs=1; dma_fence_get(f); return &exported;
}
static int get_unused_fd_flags(int flags) { (void)flags; return fail_fd ? -EMFILE : 4; }
static void fd_install(int fd, struct file *f) { assert(fd==4 && f==exported.file); }
static void fput(struct file *f) {
  if (!--f->refs) { dma_fence_put(f->fence); free(f); exported.file=NULL; }
}
#include "fence_export.inc"
static int kbase_platform_driver;
static void platform_driver_unregister(void *p) { assert(p==&kbase_platform_driver); }
static void rcu_barrier(void) {
  pthread_mutex_lock(&rcu_lock); barrier_entered=1; pthread_cond_broadcast(&rcu_cond);
  while (pending) pthread_cond_wait(&rcu_cond,&rcu_lock);
  pthread_mutex_unlock(&rcu_lock);
}
#include "fence_exit.inc"
static void *run_callback(void *unused) {
  (void)unused;
  pthread_mutex_lock(&rcu_lock);
  while (!allow_callback) pthread_cond_wait(&rcu_cond,&rcu_lock);
  struct rcu_head *h=pending; assert(h); callback_started=true;
  pthread_mutex_unlock(&rcu_lock);
  h->func(h);
  pthread_mutex_lock(&rcu_lock); pending=NULL; ++callbacks_finished;
  pthread_cond_broadcast(&rcu_cond); pthread_mutex_unlock(&rcu_lock);
  return NULL;
}
static void *run_exit(void *unused) {
  (void)unused; kbase_driver_exit(); exited=1;
  pthread_mutex_lock(&rcu_lock); pthread_cond_broadcast(&rcu_cond); pthread_mutex_unlock(&rcu_lock);
  return NULL;
}
static void retire(bool race) {
  assert(module_refs==1 && pending && allocations==1);
  pthread_t cb,exit;
  /* RCU has not run yet, so the module remains pinned even after the last FD. */
  assert(!callbacks_finished);
  assert(!pthread_create(&cb,NULL,run_callback,NULL));
  pthread_mutex_lock(&rcu_lock); allow_callback=true; pthread_cond_broadcast(&rcu_cond);
  while (!callback_put) pthread_cond_wait(&rcu_cond,&rcu_lock);
  assert(!module_refs && !callbacks_finished);
  pthread_mutex_unlock(&rcu_lock);
  if (race) {
    assert(!pthread_create(&exit,NULL,run_exit,NULL));
    pthread_mutex_lock(&rcu_lock);
    while (!barrier_entered && !exited) pthread_cond_wait(&rcu_cond,&rcu_lock);
    assert(barrier_entered && !exited);
    pthread_mutex_unlock(&rcu_lock);
  }
  pthread_mutex_lock(&rcu_lock); allow_return=true; pthread_cond_broadcast(&rcu_cond);
  pthread_mutex_unlock(&rcu_lock);
  assert(!pthread_join(cb,NULL));
  if (race) assert(!pthread_join(exit,NULL));
  assert(callbacks_finished==1 && !pending && !allocations && !module_refs);
}
int main(int argc,char **argv) {
  assert(argc==2 && current_module==&module); const char *test=argv[1]; struct kbase_jd_atom atom={0};
  if (!strcmp(test,"coming") || !strcmp(test,"going") || !strcmp(test,"get-failed") || !strcmp(test,"alloc-failed")) {
    if (!strcmp(test,"coming")) module.state=MODULE_STATE_COMING;
    if (!strcmp(test,"going")) module.state=MODULE_STATE_GOING;
    fail_get=!strcmp(test,"get-failed"); fail_alloc=!strcmp(test,"alloc-failed");
    assert(!kbase_fence_out_new(&atom));
    assert(!atom.dma_fence.fence && !module_refs && !allocations && !pending); return 0;
  }
  fail_sync=!strcmp(test,"sync-failed"); fail_fd=!strcmp(test,"fd-failed");
  int fd=kbase_sync_fence_out_create(&atom,17);
  if (fail_sync || fail_fd) {
    assert(fd==(fail_fd ? -EMFILE : -ENOMEM) && !atom.dma_fence.fence && !exported.file);
  } else {
    assert(fd==4 && atom.dma_fence.fence && exported.file);
    assert(module_refs==1); /* Still required after Mali/stream FD owners leave. */
    assert(!strcmp(exported.file->fence->ops->get_driver_name(exported.file->fence),"mali"));
    bool duplicate=!strcmp(test,"duplicate");
    if (duplicate) ++exported.file->refs;
    if (!strcmp(test,"fd-first")) { fput(exported.file); kbase_fence_out_remove(&atom); }
    else {
      kbase_fence_out_remove(&atom); assert(module_refs==1 && !pending);
      fput(exported.file);
      if (duplicate) { assert(module_refs==1 && !pending); fput(exported.file); }
    }
  }
  /* The allocation is freed by the asynchronous callback, not last put. */
  assert(module_refs==1 && allocations==1 && pending);
  retire(!strcmp(test,"exit-race"));
  return 0;
}

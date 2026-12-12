/* SPDX-License-Identifier: GPL-2.0-only */
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#ifdef PEN_LEGACY_HEAP419
#include "../kernel-experiments/dma-heap/legacy419/pen_dma_heap_uapi.h"
#else
#include <linux/dma-heap.h>
#endif
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include "../kernel-experiments/dma-heap/pen_heap_limits.h"

#define PAGE_SHIFT 12
#define PAGE_SIZE (1UL << PAGE_SHIFT)
#define GFP_KERNEL 0
#define __GFP_DIRECT_RECLAIM 1
#define __GFP_KSWAPD_RECLAIM 2
#define GFP_HIGHUSER (__GFP_DIRECT_RECLAIM | __GFP_KSWAPD_RECLAIM)
#define __GFP_ZERO 8
#define __GFP_NORETRY 16
#define __GFP_NOWARN 4
#define NSEC_PER_MSEC UINT64_C(1000000)
typedef uint64_t u64;
#define VM_SHARED 1
#define VM_DONTEXPAND 2
#define VM_DONTDUMP 4
#define VM_MAP 1
#define PAGE_KERNEL 0
#define __user
#define THIS_MODULE ((void *)0x100)
#define current ((void *)0x200)
#define ERR_PTR(code) ((void *)(intptr_t)(code))
#define PTR_ERR(value) ((long)(intptr_t)(value))
#define IS_ERR(value) ((uintptr_t)(value) > (uintptr_t)-4096)
#define WARN_ON(value) ((value) ? (++warnings, 1) : 0)
typedef atomic_long atomic_long_t;
#define ATOMIC_LONG_INIT(value) ATOMIC_VAR_INIT(value)
static long atomic_long_read(atomic_long_t *v) { return atomic_load(v); }
static long atomic_long_cmpxchg(atomic_long_t *v, long old, long next)
{
	atomic_compare_exchange_strong(v, &old, next);
	return old;
}
static void atomic_long_sub(long n, atomic_long_t *v) { atomic_fetch_sub(v, n); }
static void atomic_long_inc(atomic_long_t *v) { atomic_fetch_add(v, 1); }
struct page { int owned; };
struct mutex { int unused; };
#define DEFINE_MUTEX(name) struct mutex name = {0}
static int recovery_lock_busy, pauses, persistent_page_failure, transient_page_failures;
static int page_fail_period;
static int recovery_warning_logs, recovery_info_logs, oversleep, signal_on_pause;
static u64 fake_ns = 1, page_cost_ns;
static int mutex_trylock(struct mutex *m)
{
	if (recovery_lock_busy || m->unused) return 0;
	m->unused = 1; return 1;
}
static u64 ktime_get_ns(void) { return fake_ns; }
static unsigned long msecs_to_jiffies(unsigned long ms) { return ms; }
static void schedule_timeout_killable(unsigned long ticks)
{
	++pauses;
	fake_ns += (ticks + oversleep) * NSEC_PER_MSEC;
}
static char recovery_log_text[512];
static void recovery_log(const char *format, ...)
{
	va_list args; va_start(args, format);
	int length = vsnprintf(recovery_log_text, sizeof(recovery_log_text), format, args);
	va_end(args); assert(length > 0 && length < (int)sizeof(recovery_log_text));
}
#define pr_warn_ratelimited(...) do { ++recovery_warning_logs; recovery_log(__VA_ARGS__); } while (0)
#define pr_info_ratelimited(...) do { ++recovery_info_logs; recovery_log(__VA_ARGS__); } while (0)
struct list_head { struct list_head *next, *prev; };
static void mutex_init(struct mutex *m) { m->unused = 0; }
static void mutex_lock(struct mutex *m) { assert(m->unused == 0); m->unused = 1; }
static void mutex_unlock(struct mutex *m) { assert(m->unused == 1); m->unused = 0; }
static void INIT_LIST_HEAD(struct list_head *h) { h->next = h->prev = h; }
static bool list_empty(struct list_head *h) { return h->next == h; }
struct file { int unused; };
struct dma_buf_ops { int unused; };
static const struct dma_buf_ops pen_ops = {0};
enum dma_data_direction { DMA_BIDIRECTIONAL, DMA_TO_DEVICE, DMA_FROM_DEVICE, DMA_NONE };
struct dma_buf { void *priv; struct file *file; unsigned long size; };
static int begin_syncs, end_syncs;
static int pen_begin_cpu(struct dma_buf *buf, enum dma_data_direction dir)
{
	assert(buf && dir == DMA_FROM_DEVICE); ++begin_syncs; return 0;
}
static int pen_end_cpu(struct dma_buf *buf, enum dma_data_direction dir)
{
	assert(buf && dir == DMA_TO_DEVICE); ++end_syncs; return 0;
}
struct dma_buf_export_info {
	void *owner;
	const char *exp_name;
	const struct dma_buf_ops *ops;
	unsigned long size;
	unsigned int flags;
	void *priv;
};
#define DEFINE_DMA_BUF_EXPORT_INFO(name) struct dma_buf_export_info name = {.owner = THIS_MODULE}

static int live_allocations, pages, warnings, pins, calls, fail_at;
static int signal_after, page_attempts, from_fault, to_fault, fd_failure;
static int reserved, installed, export_failure, export_owner_verified;
static int remaps, remap_failure, vmap_failure;
static struct dma_buf *installed_buf;
static void pen_release(struct dma_buf *dmabuf);
static void *allocation(size_t n)
{
	if (++calls == fail_at)
		return NULL;
	void *p = calloc(1, n);
	assert(p);
	++live_allocations;
	return p;
}
static void *kzalloc(size_t n, int flags) { (void)flags; return allocation(n); }
static void *kvmalloc_array(size_t count, size_t width, int flags)
{
	(void)flags;
	assert(width && count <= SIZE_MAX / width);
	return allocation(count * width);
}
static void kfree(void *p) { if (p) { --live_allocations; free(p); } }
static void kvfree(void *p) { kfree(p); }
struct vm_area_struct {
	unsigned long vm_start, vm_end, vm_flags, vm_pgoff, vm_page_prot;
};
static unsigned long page_to_pfn(struct page *p) { assert(p->owned); return (uintptr_t)p; }
static int remap_pfn_range(struct vm_area_struct *vma, unsigned long addr,
			 unsigned long pfn, unsigned long len, unsigned long prot)
{
	assert(addr >= vma->vm_start && addr < vma->vm_end && pfn && len == PAGE_SIZE && prot == vma->vm_page_prot);
	return ++remaps == remap_failure ? -ENOMEM : 0;
}
static void *vmap(struct page **pages, unsigned long count, int flags, int protection)
{
	assert(count && pages[0] && flags == VM_MAP && protection == PAGE_KERNEL);
	return vmap_failure ? NULL : allocation(1);
}
static void vunmap(void *address) { kfree(address); }
static struct page *alloc_page(int flags)
{
	assert((flags & __GFP_DIRECT_RECLAIM) && (flags & __GFP_KSWAPD_RECLAIM));
	assert((flags & (__GFP_ZERO | __GFP_NORETRY)) == (__GFP_ZERO | __GFP_NORETRY));
	++page_attempts;
	fake_ns += page_cost_ns;
	if (persistent_page_failure || transient_page_failures || (page_fail_period && !(page_attempts % page_fail_period))) {
		if (transient_page_failures) --transient_page_failures;
		return NULL;
	}
	struct page *p = allocation(sizeof(*p));
	if (p) { p->owned = 1; ++pages; }
	return p;
}
static void __free_page(struct page *p)
{
	assert(p && p->owned);
	p->owned = 0;
	--pages;
	kfree(p);
}
static bool fatal_signal_pending(void *task)
{
	assert(task == current);
	return (signal_after >= 0 && page_attempts == signal_after) || (signal_on_pause && pauses);
}
static void __module_get(void *module) { assert(module == THIS_MODULE); ++pins; }
static struct dma_buf *dma_buf_export(struct dma_buf_export_info *info)
{
	assert(info->owner == THIS_MODULE && info->ops == &pen_ops);
	assert(!strcmp(info->exp_name, "pen-system-heap"));
	export_owner_verified = 1;
	if (export_failure)
		return ERR_PTR(-ENOMEM);
	struct dma_buf *buf = allocation(sizeof(*buf));
	if (!buf)
		return ERR_PTR(-ENOMEM);
	buf->priv = info->priv;
	buf->size = info->size;
	buf->file = (struct file *)buf;
	return buf;
}
static void dma_buf_put(struct dma_buf *buf) { pen_release(buf); kfree(buf); }
static int get_unused_fd_flags(unsigned int flags)
{
	assert(!(flags & ~(O_CLOEXEC | O_ACCMODE)));
	if (fd_failure)
		return -EMFILE;
	assert(!reserved && !installed);
	reserved = 1;
	return 31;
}
static void put_unused_fd(int fd) { assert(fd == 31 && reserved && !installed); reserved = 0; }
static void fd_install(int fd, struct file *file)
{
	assert(fd == 31 && reserved && !installed && !to_fault);
	installed_buf = (struct dma_buf *)file;
	reserved = 0;
	installed = 1;
}
static int copy_from_user(void *to, const void *from, size_t n)
{
	if (from_fault)
		return 1;
	memcpy(to, from, n);
	return 0;
}
static int copy_to_user(void *to, const void *from, size_t n)
{
	if (to_fault)
		return 1;
	memcpy(to, from, n);
	return 0;
}

#include "pen_heap_actual.inc"
#include "../kernel-experiments/dma-heap/pen_heap_alloc.h"

static void reset(void)
{
	assert(!live_allocations && !pages && !reserved && !installed);
	assert(!atomic_load(&charged_bytes));
	warnings = pins = calls = fail_at = page_attempts = 0;
	from_fault = to_fault = fd_failure = export_failure = export_owner_verified = 0;
	remaps = remap_failure = vmap_failure = 0;
	signal_after = -1;
	recovery_lock_busy = pauses = persistent_page_failure = transient_page_failures = 0;
	page_fail_period = 0;
	recovery_warning_logs = recovery_info_logs = oversleep = signal_on_pause = 0;
	fake_ns = 1; page_cost_ns = 0;
	assert(!recovery_lock.unused);
	atomic_store(&recovery_requests, 0); atomic_store(&recovery_retries, 0);
	atomic_store(&recovery_successes, 0); atomic_store(&recovery_failures, 0);
	atomic_store(&recovery_cancelled, 0); atomic_store(&recovery_deadlines, 0);
	atomic_store(&recovery_busy, 0);
	installed_buf = NULL;
}
static struct dma_heap_allocation_data request(void)
{
	return (struct dma_heap_allocation_data){.len = PAGE_SIZE * 3 + 17, .fd_flags = O_RDWR | O_CLOEXEC};
}
static long invoke(struct dma_heap_allocation_data *data, unsigned int cmd)
{
	return pen_ioctl(NULL, cmd, (unsigned long)data);
}
static void close_installed(void)
{
	assert(installed && installed_buf);
	dma_buf_put(installed_buf);
	installed_buf = NULL;
	installed = 0;
}
static void *fill_budget(void *arg)
{
	unsigned long *count = arg;
	while (charge(PAGE_SIZE))
		++*count;
	return NULL;
}
int main(void)
{
	struct dma_heap_allocation_data data;
	reset();
	data = request();
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC + 1) == -ENOTTY && !calls);
	for (unsigned int bad = 0; bad < 7; ++bad) {
		reset(); data = request();
		switch (bad) {
		case 0: data.len = 0; break;
		case 1: data.len = UINT64_MAX; break;
		case 2: data.len = PEN_HEAP_BUFFER_LIMIT + 1; break;
		case 3: data.fd = 1; break;
		case 4: data.heap_flags = 1; break;
		case 5: data.fd_flags = O_TRUNC; break;
		case 6: data.fd_flags = O_ACCMODE; break;
		}
		assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -EINVAL && !calls && !reserved);
	}
	reset(); data = request(); from_fault = 1;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -EFAULT && !calls);
	reset(); data = request(); fd_failure = 1;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -EMFILE && !calls);
	for (int fail = 1; fail <= 7; ++fail) {
		reset(); data = request(); fail_at = fail;
		if (fail >= 3 && fail <= 6) {
			assert(!invoke(&data, DMA_HEAP_IOCTL_ALLOC));
			assert(pauses == 1 && atomic_load(&recovery_successes) == 1);
			assert(pages == 4 && atomic_load(&charged_bytes) == 4 * PAGE_SIZE);
			close_installed();
		} else assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -ENOMEM);
		assert(!pages && !reserved && !installed && !atomic_load(&charged_bytes));
	}
	reset(); data = request(); transient_page_failures = 3;
	assert(!invoke(&data, DMA_HEAP_IOCTL_ALLOC));
	assert(pauses == 3 && fake_ns == 1 + 28 * NSEC_PER_MSEC);
	assert(atomic_load(&recovery_retries) == 3 && atomic_load(&recovery_successes) == 1);
	assert(recovery_info_logs == 1 && !recovery_warning_logs);
	close_installed();
	reset(); data = request(); persistent_page_failure = 1;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -ENOMEM);
	assert(page_attempts == 4 && pauses == 3 && !pages && !reserved);
	assert(atomic_load(&recovery_failures) == 1 && recovery_warning_logs == 1);
	assert(strstr(recovery_log_text, "reason=retry-limit") && strstr(recovery_log_text, "retries=3"));
	reset(); data = request(); page_fail_period = 3;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -ENOMEM);
	assert(page_attempts == 12 && pauses == 3 && !pages && !reserved && !atomic_load(&charged_bytes));
	reset(); data = request(); transient_page_failures = 1; oversleep = 100;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -ENOMEM);
	assert(page_attempts == 1 && pauses == 1 && atomic_load(&recovery_deadlines) == 1);
	reset(); data = request(); transient_page_failures = 1; page_cost_ns = 30 * NSEC_PER_MSEC;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -ENOMEM);
	assert(pauses == 1 && atomic_load(&recovery_deadlines) == 1 && !pages);
	reset(); data = request(); data.len = PAGE_SIZE;
	transient_page_failures = 1; page_cost_ns = 64 * NSEC_PER_MSEC;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -ENOMEM);
	assert(page_attempts == 2 && atomic_load(&recovery_deadlines) == 1 && !pages && !installed);
	reset(); data = request(); persistent_page_failure = 1; recovery_lock_busy = 1;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -ENOMEM);
	assert(page_attempts == 1 && !pauses && atomic_load(&recovery_busy) == 1);
	reset(); data = request(); transient_page_failures = 1; signal_on_pause = 1;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -EINTR);
	assert(page_attempts == 1 && pauses == 1 && atomic_load(&recovery_cancelled) == 1);
	assert(!pages && !reserved && !atomic_load(&charged_bytes));
	for (int after = 0; after <= 4; ++after) {
		reset(); data = request(); signal_after = after;
		assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -EINTR);
	}
	reset(); data = request(); export_failure = 1;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -ENOMEM);
	reset(); data = request(); to_fault = 1;
	assert(invoke(&data, DMA_HEAP_IOCTL_ALLOC) == -EFAULT);
	assert(export_owner_verified && !installed && !reserved && !pages);
	reset(); data = request();
	assert(!invoke(&data, DMA_HEAP_IOCTL_ALLOC) && data.fd == 31);
	assert(pages == 4 && atomic_load(&charged_bytes) == 4 * PAGE_SIZE && export_owner_verified);
	assert(!pen_begin_partial(installed_buf, DMA_FROM_DEVICE, PAGE_SIZE, PAGE_SIZE));
	assert(!pen_end_partial(installed_buf, DMA_TO_DEVICE, PAGE_SIZE, PAGE_SIZE));
	assert(begin_syncs == 1 && end_syncs == 1);
	assert(pen_begin_partial(installed_buf, DMA_FROM_DEVICE, 4 * PAGE_SIZE, 1) == -EINVAL);
	assert(pen_end_partial(installed_buf, DMA_TO_DEVICE, UINT_MAX, UINT_MAX) == -EINVAL);
	assert(!pen_begin_partial(installed_buf, DMA_FROM_DEVICE, 4 * PAGE_SIZE, 0));
	assert(begin_syncs == 1 && end_syncs == 1);
	struct vm_area_struct vma = {.vm_start = 0x10000, .vm_end = 0x12000,
		.vm_flags = VM_SHARED, .vm_pgoff = 1, .vm_page_prot = 17};
	assert(!pen_mmap(installed_buf, &vma) && remaps == 2 && vma.vm_page_prot == 17);
	assert((vma.vm_flags & (VM_DONTEXPAND | VM_DONTDUMP)) == (VM_DONTEXPAND | VM_DONTDUMP));
	vma.vm_pgoff = 4; assert(pen_mmap(installed_buf, &vma) == -EINVAL);
	vma.vm_pgoff = 3; assert(pen_mmap(installed_buf, &vma) == -EINVAL);
	vma.vm_pgoff = 1; vma.vm_flags = 0; assert(pen_mmap(installed_buf, &vma) == -EINVAL);
	vma.vm_flags = VM_SHARED; remaps = 0; remap_failure = 2;
	assert(pen_mmap(installed_buf, &vma) == -ENOMEM && remaps == 2);
	vmap_failure = 1;
#ifdef PEN_LEGACY_HEAP419
	assert(pen_vmap(installed_buf) == NULL);
#else
	assert(pen_vmap(installed_buf) == ERR_PTR(-ENOMEM));
#endif
	vmap_failure = 0;
	void *mapped = pen_vmap(installed_buf); assert(mapped && !IS_ERR(mapped));
	assert(pen_vmap(installed_buf) == mapped);
	struct pen_heap_buffer *buffer = installed_buf->priv;
	assert(buffer->vmaps == 2);
	buffer->vmaps = UINT_MAX;
#ifdef PEN_LEGACY_HEAP419
	assert(pen_vmap(installed_buf) == NULL);
#else
	assert(pen_vmap(installed_buf) == ERR_PTR(-EOVERFLOW));
#endif
	assert(buffer->vmaps == UINT_MAX && buffer->vaddr == mapped);
	buffer->vmaps = 2;
	pen_vunmap(installed_buf, &data);
	assert(warnings == 1 && buffer->vmaps == 2 && buffer->vaddr == mapped);
	pen_vunmap(installed_buf, mapped); assert(buffer->vmaps == 1 && buffer->vaddr == mapped);
	pen_vunmap(installed_buf, mapped); assert(!buffer->vmaps && !buffer->vaddr);
	close_installed();
	reset(); data = request();
	assert(!invoke(&data, DMA_HEAP_IOCTL_ALLOC));
	struct pen_heap_buffer *quarantined = installed_buf->priv;
	quarantined->vmaps = 1;
	close_installed();
	assert(pins == 1 && warnings == 1 && pages == 4);
	quarantined->vmaps = 0;
	free_buffer(quarantined); /* Test-only recovery of an intentionally invalid consumer. */
	reset();
	pthread_t threads[16]; unsigned long counts[16] = {0}, total = 0;
	for (unsigned int i = 0; i < 16; ++i)
		assert(!pthread_create(&threads[i], NULL, fill_budget, &counts[i]));
	for (unsigned int i = 0; i < 16; ++i) {
		assert(!pthread_join(threads[i], NULL)); total += counts[i];
	}
	assert(total * PAGE_SIZE == PEN_HEAP_TOTAL_LIMIT);
	assert(atomic_load(&charged_bytes) == PEN_HEAP_TOTAL_LIMIT);
	assert(!charge(1));
	atomic_long_sub(PEN_HEAP_TOTAL_LIMIT, &charged_bytes);
	reset();
	return 0;
}

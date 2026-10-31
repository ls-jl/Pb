/* SPDX-License-Identifier: GPL-2.0-only */
#include "mali_context_boundary.h"
#include "pen_mali_context.h"
#include "pen_context_methods.inc"
#include "jd_cancel_methods.inc"

static void kbase_destroy_context(struct kbase_context *c)
{
	pen_mali_context_begin_destroy(c);kbase_jd_zap_context(c);
	list_del_init(&c->kctx_list_link);pen_mali_context_term(c);mutex_destroy(&c->jctx.lock);
}
#include "file_delete_methods.inc"

static void init_device(struct kbase_device *d)
{
	memset(d,0,sizeof(*d));mutex_init(&d->kctx_list_lock);mutex_init(&d->hwaccess_lock);
	INIT_LIST_HEAD(&d->kctx_list);atomic_set(&d->hwaccess.backend.reset_gpu,5);
	d->hwaccess.backend.pen_reset_quiesced=true;
}
static void init_context(struct kbase_context *c,struct kbase_device *d)
{
	memset(c,0,sizeof(*c));c->kbdev=d;INIT_LIST_HEAD(&c->kctx_list_link);
	INIT_LIST_HEAD(&c->waiting_soft_jobs);mutex_init(&c->jctx.lock);
	for(unsigned i=0;i<BASE_JD_ATOM_COUNT;++i){INIT_LIST_HEAD(&c->jctx.atoms[i].queue);init_waitqueue_head(&c->jctx.atoms[i].completed);}
	list_add(&c->jctx.atoms[0].queue,&c->waiting_soft_jobs);atomic_init(&c->jobs,9);
	c->pen_fatal_ready=c->pen_fatal_closing=c->pen_fatal_seen=c->pen_cancel_issued=true;
	pen_mali_context_init(c);assert(!c->pen_fatal_ready&&!c->pen_fatal_closing&&!c->pen_fatal_seen&&!c->pen_cancel_issued);
	list_add(&c->kctx_list_link,&d->kctx_list);
}
static void term_context(struct kbase_context *c)
{
	pen_mali_context_begin_destroy(c);list_del_init(&c->kctx_list_link);
	pen_mali_context_term(c);mutex_destroy(&c->jctx.lock);
}
static void *cancel_thread(void *arg)
{struct kbase_context *c=arg;assert(!pen_mali_context_cancel_all(c->kbdev));atomic_store(&c->jobs,0);
	pthread_mutex_lock(&events);pthread_cond_broadcast(&event_cv);pthread_mutex_unlock(&events);return NULL;}
static void *close_thread(void *arg)
{
	struct kbase_context *c=arg;pen_mali_context_begin_destroy(c);atomic_store(&close_returned,true);
	kbase_jd_zap_context(c);assert(c->zaps==1&&c->soft_cancels==1&&c->waits==1);
	mutex_lock(&c->kbdev->kctx_list_lock);list_del_init(&c->kctx_list_link);mutex_unlock(&c->kbdev->kctx_list_lock);
	pen_mali_context_term(c);mutex_destroy(&c->jctx.lock);return NULL;
}
static void race_case(struct kbase_device *d)
{
	struct kbase_context c;init_context(&c,d);pen_mali_context_publish(&c);watched=&c;
	pause_cancel=pause_zero=true;pthread_t cancelling,closing;
	assert(!pthread_create(&cancelling,NULL,cancel_thread,&c));
	pthread_mutex_lock(&events);while(!entered_cancel)timed_wait();pthread_mutex_unlock(&events);
	assert(atomic_read(&c.pen_fatal_refs)==1);assert(!pthread_create(&closing,NULL,close_thread,&c));
	pthread_mutex_lock(&events);while(!entered_wait)timed_wait();
	continue_cancel=true;pthread_cond_broadcast(&event_cv);
	while(!entered_zero)timed_wait();
	/* The waiter can observe zero before wake_up; its signaller join must
	 * still prevent platform/context teardown in this interval.
	 */
	for(unsigned i=0;i<30;++i){timed_wait();}assert(!atomic_load(&close_returned));
	continue_zero=true;pthread_cond_broadcast(&event_cv);pthread_mutex_unlock(&events);
	assert(!pthread_join(cancelling,NULL));assert(!pthread_join(closing,NULL));watched=NULL;
}
int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];struct kbase_device d;init_device(&d);
	if(!strcmp(name,"race")){race_case(&d);goto done;}
	if(!strcmp(name,"file-close")){
		struct kbase_context c;init_context(&c,&d);pen_mali_context_publish(&c);atomic_store(&c.jobs,0);
		struct file file;struct kbase_file *kf=calloc(1,sizeof(*kf));assert(kf);
		file.private_data=kf;kf->filp=&file;kf->kbdev=&d;kf->kctx=&c;atomic_set(&kf->setup_state,1);
		kbase_file_delete(kf);assert(!file.private_data&&debug_teardowns==2&&devices_released==1);goto done;
	}
	struct kbase_context c[4];for(unsigned i=0;i<4;++i)init_context(&c[i],&d);
	pen_mali_context_publish(&c[0]);pen_mali_context_publish(&c[1]);pen_mali_context_publish(&c[3]);
	pen_mali_context_begin_destroy(&c[3]);
	int expected=0;
	if(!strcmp(name,"powered")){d.pm.backend.gpu_powered=true;expected=-EINVAL;}
	if(!strcmp(name,"unproven")){d.hwaccess.backend.pen_reset_quiesced=false;expected=-EINVAL;}
	if(!strcmp(name,"healthy")){atomic_set(&d.hwaccess.backend.reset_gpu,0);expected=-EINVAL;}
	assert(pen_mali_context_cancel_all(&d)==expected);
	for(unsigned i=0;i<4;++i){
		assert(c[i].zaps==(!expected&&i<2?1u:0u));assert(!c[i].waits&&!atomic_read(&c[i].pen_fatal_refs));
		assert(atomic_load(&c[i].jobs)==9);
	}
	if(!expected){
		assert(!pen_mali_context_cancel_all(&d));assert(c[0].zaps==1&&c[1].zaps==1);
		for(unsigned i=0;i<BASE_JD_ATOM_COUNT;++i)assert(atomic_load(&c[0].jctx.atoms[i].completed.wakes)==1);
		pen_mali_context_publish(&c[2]);assert(!pen_mali_context_cancel_all(&d));assert(c[2].zaps==1);
		atomic_store(&c[0].jobs,0);kbase_jd_zap_context(&c[0]);assert(c[0].zaps==1&&c[0].waits==1);
	}
	for(unsigned i=0;i<4;++i)term_context(&c[i]);
done:
	mutex_destroy(&d.kctx_list_lock);mutex_destroy(&d.hwaccess_lock);return 0;
}

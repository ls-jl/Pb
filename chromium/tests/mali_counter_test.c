/* SPDX-License-Identifier: GPL-2.0-only */
#include "mali_counter_boundary.h"
#include "pen_mali_counter_methods.inc"
static int wait_result;

static void *wait_owner(void *p)
{
	wait_result=pen_mali_counter_wait(p);
	assert(!pthread_mutex_lock(&gate));returned=true;assert(!pthread_cond_broadcast(&changed));
	assert(!pthread_mutex_unlock(&gate));return NULL;
}

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];struct kbase_device d={0};d.hwcnt_gpu_ctx=&d;
	pen_mali_counter_init(&d);
	if(!strcmp(name,"no-start")){assert(pen_mali_counter_wait(&d)==-EINVAL);goto finish;}
	if(!strcmp(name,"no-lease")){
		d.hwaccess_lock=1;pen_mali_counter_enable(&d);d.hwaccess_lock=0;
		assert(warnings==1 && !enables);goto finish;
	}
	if(!strcmp(name,"queue-refused")){
		reject_queue=true;assert(pen_mali_counter_start(&d)==-EBUSY);
		assert(d.hwaccess.backend.pen_counter_pending && !d.hwaccess.backend.pen_counter_disabled);
		assert(pen_mali_counter_wait(&d)==-ETIMEDOUT && pen_mali_counter_start(&d)==-EBUSY);
		goto retained;
	}
	bool timeout=!strcmp(name,"timeout") || !strcmp(name,"fatal");
	allow_disable=!timeout;allow_tail=strcmp(name,"signaller-race")!=0;
	assert(!pen_mali_counter_start(&d));
	assert(pen_mali_counter_start(&d)==-EBUSY);
	if(timeout){
		assert(pen_mali_counter_wait(&d)==-ETIMEDOUT);
		assert(d.hwaccess.backend.pen_counter_pending && !d.hwaccess.backend.pen_counter_disabled && !completed);
		assert(!pthread_mutex_lock(&gate));allow_disable=true;assert(!pthread_cond_broadcast(&changed));
		assert(!pthread_mutex_unlock(&gate));
	}
	if(!strcmp(name,"signaller-race")){
		pthread_t owner;assert(!pthread_create(&owner,NULL,wait_owner,&d));
		assert(!pthread_mutex_lock(&gate));
		while(!returned && !flush_entered)assert(!pthread_cond_wait(&changed,&gate));
		assert(!returned && "owner_returned_before_signaller_join");
		allow_tail=true;assert(!pthread_cond_broadcast(&changed));assert(!pthread_mutex_unlock(&gate));
		assert(!pthread_join(owner,NULL));assert(!wait_result);
	}else assert(!pen_mali_counter_wait(&d));
	assert(!d.hwaccess.backend.pen_counter_pending && d.hwaccess.backend.pen_counter_disabled);
	unsigned previous_waits=waits;assert(!pen_mali_counter_wait(&d) && waits==previous_waits);
	if(!strcmp(name,"fatal")){
		d.hwaccess.backend.reset_gpu=KBASE_RESET_GPU_FAILED;d.hwaccess_lock=1;
		pen_mali_counter_enable(&d);d.hwaccess_lock=0;
		assert(warnings==1 && !enables && d.hwaccess.backend.pen_counter_disabled);goto retained;
	}
	d.hwaccess_lock=1;pen_mali_counter_enable(&d);d.hwaccess_lock=0;
	assert(enables==1 && !d.hwaccess.backend.pen_counter_disabled);
	if(!strcmp(name,"repeat")){
		assert(!pen_mali_counter_start(&d));assert(!pen_mali_counter_wait(&d));
		d.hwaccess_lock=1;pen_mali_counter_enable(&d);d.hwaccess_lock=0;assert(enables==2);
	}
finish:
	pen_mali_counter_term(&d);assert(warnings==(!strcmp(name,"no-lease")?1u:0u));goto destroy;
retained:
	/* Term is a lifetime join, not permission to clear a retained disable. */
	unsigned before=warnings;pen_mali_counter_term(&d);assert(warnings==before+1);
destroy:
	assert(!pthread_mutex_destroy(&d.hwaccess.backend.pen_counter_done.lock));
	assert(!pthread_cond_destroy(&d.hwaccess.backend.pen_counter_done.changed));return 0;
}

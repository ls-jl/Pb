/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual helper over a stock-device fixture; no real kernel ABI/registration. */
#include "gpu_platform_boundary.h"
#include "../kernel-compat/pen_gpu_platform.c"

static int fixture_check_unbound(struct platform_device *pdev,const char *token)
{
	int error=pen_gpu_platform_begin_release(pdev,token);
	return error?error:pen_gpu_platform_end_release(pdev,token,false);
}

static void initialize_existing(void)
{
	static const char *names[]={"GPU","MMU","JOB"};
	foreign.dev.name=strdup("ff320000.gpu");
	foreign.dev.references=1; foreign.dev.of_node=&gpu_node; ++gpu_node.references;
	foreign.dev.bus=&platform_bus_type;
	foreign.dev.dma_mask=&foreign.dma;
	foreign.dma=foreign.dev.coherent_dma_mask=DMA_BIT_MASK(32);
	foreign.resources[0]=(struct resource){.start=0xff320000,.end=0xff323fff,.flags=IORESOURCE_MEM};
	for (unsigned i=0;i<3;++i) foreign.resources[i+1]=(struct resource){.start=100+i,.end=100+i,.name=names[i],.flags=IORESOURCE_IRQ};
	foreign.registered=true;
	assert(!pthread_mutex_init(&foreign.dev.mutex,NULL));
}

static void *competing_allow(void *result)
{
	*(int *)result=pen_gpu_platform_allow_driver(owned,trial,"pen-mali-0123456789abcdef");
	return NULL;
}

static void *wrong_task_end(void *result)
{
	*(int *)result=pen_gpu_platform_end_release(owned,trial,true);
	return NULL;
}

static pthread_mutex_t witness_lock=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t witness_ready=PTHREAD_COND_INITIALIZER;
static bool bind_attempted, bind_entered;
static void *competing_bind(void *unused)
{
	(void)unused;
	assert(!pthread_mutex_lock(&witness_lock));
	bind_attempted=true; assert(!pthread_cond_broadcast(&witness_ready));
	assert(!pthread_mutex_unlock(&witness_lock));
	device_lock(&foreign.dev);
	assert(!pthread_mutex_lock(&witness_lock)); bind_entered=true;
	assert(!strcmp(foreign.driver_override,guard_name) && !foreign.dev.driver);
	assert(!pthread_mutex_unlock(&witness_lock));
	device_unlock(&foreign.dev);
	return NULL;
}

int main(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1];
	admit_enabled=true; strcpy(trial,"0123456789abcdef");
	gpu_node.enabled=foreign_device=true;
	initialize_existing();
	if (!strcmp(scenario,"dma-alias-return")) foreign.dev.dma_mask=&foreign.dev.coherent_dma_mask;
	char *original=NULL;
	struct bus_type another_bus={0};
	int expected=0;
	if (!strcmp(scenario,"both-modes")) { admit_disabled=true; expected=-EPERM; }
	else if (!strcmp(scenario,"missing-device")) { foreign_device=false; expected=-ENODEV; }
	else if (!strcmp(scenario,"disabled-node")) { gpu_node.enabled=false; expected=-EEXIST; }
	else if (!strcmp(scenario,"bound")) { foreign.dev.driver=&foreign; expected=-EBUSY; }
	else if (!strcmp(scenario,"wrong-bus")) { foreign.dev.bus=&another_bus; expected=-EINVAL; }
	else if (!strcmp(scenario,"wrong-name")) { free(foreign.dev.name); foreign.dev.name=strdup("foreign"); expected=-EINVAL; }
	else if (!strcmp(scenario,"wrong-memory")) { foreign.resources[0].end++; expected=-EINVAL; }
	else if (!strcmp(scenario,"wrong-irq")) { foreign.resources[2].name="foreign"; expected=-EINVAL; }
	else if (!strcmp(scenario,"wrong-dma")) { foreign.dev.dma_mask=NULL; expected=-EINVAL; }
	else if (!strcmp(scenario,"foreign-override")) { original=strdup("other-driver"); expected=-EBUSY; }
	else if (!strcmp(scenario,"empty-override")) original=strdup("");
	else if (!strcmp(scenario,"allocation-fails")) { override_fails=true; expected=-ENOMEM; }
	else assert(!strcmp(scenario,"normal") || !strcmp(scenario,"repeated") || !strcmp(scenario,"racing-allow") ||
		    !strcmp(scenario,"late-bound") || !strcmp(scenario,"late-override") || !strcmp(scenario,"exit-bound") ||
		    !strcmp(scenario,"wrong-task-end") || !strcmp(scenario,"lease-blocks-bind") ||
		    !strcmp(scenario,"dma-return") || !strcmp(scenario,"dma-direct-return") ||
		    !strcmp(scenario,"dma-backing-changed") || !strcmp(scenario,"dma-alias-return"));
	foreign.driver_override=original;
	unsigned rounds=(!strcmp(scenario,"repeated") || !strcmp(scenario,"dma-return"))?10:1;
	for (unsigned round=0;round<rounds;++round) {
		stopping=false;
		assert(pen_gpu_platform_init()==expected);
		assert(!allocations && !registrations && !registered_device && !unregisters);
		if (expected) {
			assert(!owned && !borrowed && !created && foreign.dev.references==1);
			assert(foreign.driver_override==original); break;
		}
		assert(borrowed && !created && owned==&foreign && admission_status==0 && foreign.dev.references==2);
		assert(!strcmp(foreign.driver_override,guard_name) && !foreign.dev.kobj.uevent_suppress);
		assert(fixture_check_unbound(owned,trial)==-EINVAL);
		assert(pen_gpu_platform_allow_driver(owned,trial,"pen-mali-fedcba9876543210")==-EPERM);
		struct platform_device *client=pen_gpu_platform_get_device(trial);
		assert(client==&foreign && foreign.dev.references==3);
		if (!strcmp(scenario,"racing-allow")) {
			pthread_t threads[2]; int results[2];
			for (unsigned i=0;i<2;++i) assert(!pthread_create(&threads[i],NULL,competing_allow,&results[i]));
			for (unsigned i=0;i<2;++i) assert(!pthread_join(threads[i],NULL));
			assert((!results[0] && results[1]==-EBUSY) || (!results[1] && results[0]==-EBUSY));
		} else assert(!pen_gpu_platform_allow_driver(client,trial,"pen-mali-0123456789abcdef"));
		assert(driver_admitted && module_refs==1 && foreign.dev.references==4);
		/* Real kbase_device_misc_init widens both masks to GPU PA bits. */
		bool dma_case=!strncmp(scenario,"dma-",4);
		if (dma_case) *foreign.dev.dma_mask=foreign.dev.coherent_dma_mask=DMA_BIT_MASK(40);
		assert(!fixture_check_unbound(client,trial));
		assert(fixture_check_unbound(client,"fedcba9876543210")==-ESTALE);
		if (!strcmp(scenario,"wrong-task-end")) {
			assert(!pen_gpu_platform_begin_release(client,trial));
			pthread_t thread; int result;
			assert(!pthread_create(&thread,NULL,wrong_task_end,&result));
			assert(!pthread_join(thread,NULL) && result==-EPERM && pen_release_owner==current);
			assert(pen_gpu_platform_end_release(client,"fedcba9876543210",true)==-ESTALE);
			assert(pen_release_owner==current && !pen_gpu_platform_end_release(client,trial,false));
		}
		bool restored=false;
		if (!strcmp(scenario,"dma-backing-changed")) {
			u64 unknown=DMA_BIT_MASK(40), *original_dma=foreign.dev.dma_mask;
			foreign.dev.dma_mask=&unknown;
			assert(!pen_gpu_platform_begin_release(client,trial));
			assert(pen_gpu_platform_end_release(client,trial,true)==-EUCLEAN);
			assert(pen_gpu_platform_restore_guard(client,trial)==-EUCLEAN);
			assert(driver_admitted && module_refs==1 && foreign.dev.references==4);
			assert(unknown==DMA_BIT_MASK(40) && foreign.dev.coherent_dma_mask==DMA_BIT_MASK(40));
			foreign.dev.dma_mask=original_dma;
		}
		if (!strcmp(scenario,"dma-direct-return")) {
			assert(!pen_gpu_platform_restore_guard(client,trial)); restored=true;
		}
		if (!strcmp(scenario,"lease-blocks-bind")) {
			assert(!pen_gpu_platform_begin_release(client,trial));
			pthread_t thread;
			assert(!pthread_create(&thread,NULL,competing_bind,NULL));
			assert(!pthread_mutex_lock(&witness_lock));
			while (!bind_attempted) assert(!pthread_cond_wait(&witness_ready,&witness_lock));
			assert(!bind_entered); assert(!pthread_mutex_unlock(&witness_lock));
			assert(!pen_gpu_platform_end_release(client,trial,true)); restored=true;
			assert(!pthread_join(thread,NULL) && bind_entered);
		}
		if (!strcmp(scenario,"late-bound") || !strcmp(scenario,"exit-bound")) {
			foreign.dev.driver=&foreign;
			assert(fixture_check_unbound(client,trial)==-EBUSY);
			assert(pen_gpu_platform_restore_guard(client,trial)==-EBUSY);
			if (!strcmp(scenario,"exit-bound")) {
				put_device(&client->dev);
				pen_gpu_platform_exit();
				assert(owned==&foreign && module_refs==1 && foreign.dev.references==3 && errors==1);
				assert(!unregisters && foreign.dev.driver==&foreign); return 0;
			}
			foreign.dev.driver=NULL;
		} else if (!strcmp(scenario,"late-override")) {
			char *allowed=foreign.driver_override; foreign.driver_override="foreign";
			assert(fixture_check_unbound(client,trial)==-EBUSY);
			assert(pen_gpu_platform_restore_guard(client,trial)==-EBUSY);
			foreign.driver_override=allowed;
		}
		if (!restored) {
			assert(!pen_gpu_platform_begin_release(client,trial));
			assert(!pen_gpu_platform_end_release(client,trial,true));
		}
		assert(!driver_admitted && !module_refs && foreign.dev.references==3);
		put_device(&client->dev);
		pen_gpu_platform_exit();
		assert(!owned && !borrowed && !created && foreign.dev.references==1 && foreign.driver_override==original);
		if (dma_case)
			assert(*foreign.dev.dma_mask==DMA_BIT_MASK(32) && foreign.dev.coherent_dma_mask==DMA_BIT_MASK(32));
		assert(foreign.registered && !unregisters && gpu_node.references==2);
	}
	free(original); free(foreign.dev.name); --gpu_node.references;
	assert(gpu_node.references==1 && !allocations && !registrations && !unregisters && !module_refs);
	assert(!pthread_mutex_destroy(&foreign.dev.mutex));
	return 0;
}

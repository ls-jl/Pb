/* SPDX-License-Identifier: GPL-2.0-only */
#define PEN_PM_TEST_MAIN legacy_pm_fixture_main
#include "pen_mali_pm_test.c"
#undef PEN_PM_TEST_MAIN

static unsigned callback_errors;
static int callback_error;
static char callback_message[128];

static void callback_dev_err(struct device *dev,const char *format,int error)
{
	assert(dev==accepted_device);
	check_locked(&accepted_kbdev->platform_context->lock);
	assert(!strcmp(format,"owned GPU power-off failed=%d\n"));
	assert(error && !callback_errors);
	++callback_errors;
	callback_error=error;
	int length=snprintf(callback_message,sizeof(callback_message),format,error);
	assert(length>0 && (size_t)length<sizeof(callback_message));
}

/* Intercept only the extracted callback's diagnostic, not domain/supply logs. */
#undef dev_err
#define dev_err(...) callback_dev_err(__VA_ARGS__)
#include "retired_callback.inc"
#undef dev_err
#define dev_err(...) supply_log(__VA_ARGS__)

static int retired_callback_off(struct kbase_device *kbdev)
{
	struct rk_context *platform=kbdev->platform_context;
	callback_errors=0;
	callback_error=0;
	callback_message[0]='\0';
	mutex_lock(&platform->lock);
	rk_pm_power_off_locked(kbdev,platform);
	mutex_unlock(&platform->lock);
	fputs(callback_message,stdout);
	printf("{\"callback_dev_err_count\":%u,\"callback_error\":%d}\n",
		callback_errors,callback_error);
	fflush(stdout);
	return callback_error;
}

/* Reuse the ownership, release-order, latch and repeat-call assertions. */
#define PEN_PM_RETIRED_CALLBACK_TEST 1
#include "gpu_client_failure_test.c"

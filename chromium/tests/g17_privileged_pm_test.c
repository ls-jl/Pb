/* SPDX-License-Identifier: GPL-2.0-only */
/* Reuse explicit service spies, not a parallel implementation of PM methods. */
#define main close_fixture_main
#include "g17_close_pm_test.c"
#undef main
int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];struct kbase_device d={0};device=&d;
	d.pm.active_count=1;d.pm.backend.gpu_powered=true;
	if(!strcmp(name,"mixed")) {
		d.pm.active_count=0;
		bool logical=kbase_pm_context_active_for_teardown(&d);
		assert(!logical&&d.pm.active_count==1);
		d.error=-EIO;d.hwaccess.backend.reset_gpu=KBASE_RESET_GPU_FAILED;
		d.hwaccess.backend.pen_reset_quiesced=true;d.pm.backend.gpu_powered=false;
		kbase_pm_context_idle_for_teardown(&d,logical);
		assert(!idles&&d.pm.active_count==0&&trace_idle==1&&wakes==1);
		return 0;
	}
	bool proven=!strcmp(name,"fatal")||!strcmp(name,"nested");
	if(strcmp(name,"normal")) {
		d.error=-EIO;d.hwaccess.backend.reset_gpu=KBASE_RESET_GPU_FAILED;
		d.pm.backend.gpu_powered=false;
		d.hwaccess.backend.pen_reset_quiesced=true;
		if(!strcmp(name,"unproven"))d.hwaccess.backend.pen_reset_quiesced=false;
		if(!strcmp(name,"powered"))d.pm.backend.gpu_powered=true;
	}
	if(!strcmp(name,"nested"))d.pm.active_count=2;
	kbase_pm_context_idle(&d);
	assert(!locks&&!d.hwaccess_lock);
	if(!strcmp(name,"nested"))assert(d.pm.active_count==1&&!idles&&!trace_idle&&!wakes);
	else assert(d.pm.active_count==0&&idles==(proven?0u:1u)&&trace_idle==1&&wakes==1);
	return 0;
}

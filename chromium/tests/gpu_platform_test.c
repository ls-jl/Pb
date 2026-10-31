/* SPDX-License-Identifier: GPL-2.0-only */
/* Registration/locking/resource boundaries are fixtures, not native ABI proof. */
#include "gpu_platform_boundary.h"
#include "../kernel-compat/pen_gpu_platform.c"

int main(int argc,char **argv)
{
	assert(argc==2);
	const char *s=argv[1]; int expected=0;
	admit_disabled=true; strcpy(trial,"0123456789abcdef");
	foreign.dev.references=1;
	if (!strcmp(s,"not-admitted")) { admit_disabled=false; expected=-EPERM; }
	else if (!strcmp(s,"bad-token")) { trial[0]='G'; expected=-EPERM; }
	else if (!strcmp(s,"wrong-board")) { wrong_board=true; expected=-ENODEV; }
	else if (!strcmp(s,"missing-node")) { missing_node=true; expected=-ENODEV; }
	else if (!strcmp(s,"incompatible-node")) { incompatible_node=true; expected=-ENODEV; }
	else if (!strcmp(s,"enabled-node")) { gpu_node.enabled=true; expected=-EEXIST; }
	else if (!strcmp(s,"foreign-device")) { foreign_device=true; expected=-EEXIST; }
	else if (!strcmp(s,"allocation-failed")) { alloc_fails=true; expected=-ENOMEM; }
	else if (!strcmp(s,"override-failed")) { override_fails=true; expected=-ENOMEM; }
	else if (!strcmp(s,"bad-memory")) { bad_memory=true; expected=-EINVAL; }
	else if (!strcmp(s,"bad-irq")) { bad_irq=true; expected=-EINVAL; }
	else if (!strcmp(s,"bad-dma")) { bad_dma=true; expected=-EINVAL; }
	else if (!strcmp(s,"add-failed")) { add_fails=true; expected=-EIO; }
	else if (!strcmp(s,"foreign-on-add")) { foreign_on_add=true; expected=-EUCLEAN; }
	else assert(!strcmp(s,"normal") || !strcmp(s,"repeated") || !strcmp(s,"foreign-on-exit") || !strcmp(s,"override-changed") || !strncmp(s,"handoff-",8));
	unsigned rounds=!strcmp(s,"repeated")?10:1;
	for (unsigned round=0;round<rounds;++round) {
		stopping=false;
		assert(pen_gpu_platform_init()==expected);
		assert(!gpu_node.enabled || !strcmp(s,"enabled-node"));
		assert(foreign.dev.references==1);
		if (expected && expected!=-EUCLEAN) {
			assert(!owned && !registered_device && allocations==releases && gpu_node.references==1);
			return 0;
		}
		if (foreign_on_add) {
			assert(registered_device && created && !unregisters && errors==1);
			return 0;
		}
		assert(created && owned==registered_device && admission_status==0);
		assert(PTR_ERR(pen_gpu_platform_get_device("fedcba9876543210"))==-ESTALE);
		struct platform_device *borrow=pen_gpu_platform_get_device(trial);
		assert(borrow==owned && borrow->dev.references==2); put_device(&borrow->dev);
		if (!strncmp(s,"handoff-",8)) {
			struct platform_device *p=owned;
			assert(pen_gpu_platform_allow_driver(p,"fedcba9876543210","mali")==-ESTALE);
			assert(pen_gpu_platform_allow_driver(&foreign,trial,"mali")==-ENODEV);
			assert(pen_gpu_platform_allow_driver(p,trial,"foreign")==-EPERM);
			assert(pen_gpu_platform_allow_driver(p,trial,NULL)==-EPERM);
			assert(pen_gpu_platform_restore_guard(p,trial)==-EINVAL);
			module_going=true;
			assert(pen_gpu_platform_allow_driver(p,trial,"mali")==-ENODEV);
			module_going=false; override_fails=true;
			assert(pen_gpu_platform_allow_driver(p,trial,"mali")==-ENOMEM);
			override_fails=false;
			assert(!module_refs && p->dev.references==1);
			assert(pen_gpu_platform_allow_driver(p,trial,"mali")==0);
			assert(driver_admitted && module_refs==1 && p->dev.references==2);
			assert(!strcmp(p->driver_override,"mali") && p->dev.kobj.uevent_suppress);
			assert(PTR_ERR(pen_gpu_platform_get_device(trial))==-EBUSY);
			assert(pen_gpu_platform_allow_driver(p,trial,"mali")==-EBUSY);
			assert(module_refs==1 && p->dev.references==2);
			assert(pen_gpu_platform_restore_guard(p,"fedcba9876543210")==-ESTALE);
			if (!strcmp(s,"handoff-bound")) {
				p->dev.driver=&foreign;
				assert(pen_gpu_platform_restore_guard(p,trial)==-EBUSY);
				assert(module_refs==1 && p->dev.references==2 && driver_admitted);
				p->dev.driver=NULL;
			} else if (!strcmp(s,"handoff-override")) {
				char *allowed=p->driver_override; p->driver_override="foreign";
				assert(pen_gpu_platform_restore_guard(p,trial)==-EBUSY);
				assert(module_refs==1 && p->dev.references==2 && driver_admitted);
				p->driver_override=allowed;
			} else assert(!strcmp(s,"handoff-normal"));
			assert(pen_gpu_platform_restore_guard(p,trial)==0);
			assert(!driver_admitted && !module_refs && p->dev.references==1);
			assert(!strcmp(p->driver_override,guard_name));
			assert(pen_gpu_platform_restore_guard(p,trial)==-EINVAL);
		}
		if (!strcmp(s,"foreign-on-exit")) {
			owned->dev.driver=&foreign;
			assert(PTR_ERR(pen_gpu_platform_get_device(trial))==-EBUSY);
		} else if (!strcmp(s,"override-changed")) {
			free(owned->driver_override); owned->driver_override=strdup("foreign");
		}
		pen_gpu_platform_exit();
		if (!strcmp(s,"foreign-on-exit") || !strcmp(s,"override-changed")) {
			assert(registered_device && !unregisters && errors==1);
			return 0;
		}
		assert(!created && !owned && !registered_device && allocations==releases && gpu_node.references==1);
		assert(PTR_ERR(pen_gpu_platform_get_device(trial))==-ENODEV);
		pen_gpu_platform_exit();
	}
	assert(registrations==unregisters && unregisters==rounds);
	return 0;
}

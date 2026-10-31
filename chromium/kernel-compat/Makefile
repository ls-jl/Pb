# SPDX-License-Identifier: GPL-2.0-only
obj-m += pen_gpu_power.o
pen_gpu_power-y := pen_gpu_supply.o pen_gpu_proxy.o pen_gpu_domain.o pen_gpu_opps.o pen_gpu_pmu.o
ifeq ($(PEN_GPU_OWNED_DEVFREQ),1)
pen_gpu_power-y += pen_gpu_devfreq.o pen_gpu_devfreq_release.o
ccflags-y += -DPEN_GPU_OWNED_DEVFREQ=1
endif
ifeq ($(PEN_GPU_PMU_PROBE),1)
obj-m += pen_gpu_pmu_observer.o
pen_gpu_pmu_observer-y := pen_gpu_pmu.o pen_gpu_pmu_probe.o
endif
ifeq ($(PEN_GPU_OWNED_THERMAL),1)
pen_gpu_power-y += pen_gpu_thermal.o
endif
ifeq ($(PEN_GPU_READONLY_PROBE),1)
obj-m += pen_gpu_probe.o
endif
ifeq ($(PEN_GPU_PLATFORM_HELPER),1)
obj-m += pen_gpu_platform.o
endif
ifeq ($(PEN_GPU_BOOTSTRAP_PROBE),1)
obj-m += pen_gpu_bootstrap.o
endif

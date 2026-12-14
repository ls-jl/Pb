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
#ifndef PEN_GPU_DOMAIN_BOUNDARY_H
#define PEN_GPU_DOMAIN_BOUNDARY_H
#include <limits.h>
#define PEN_GPU_DOMAIN_BOUNDARY 1
#define regulator_set_voltage boundary_set_voltage
#define regulator_enable boundary_enable
#define regulator_disable boundary_disable
#define regulator_get_voltage boundary_get_voltage
#include "gpu_supply_test_boundary.h"
#include "../../kernel-compat/pen_gpu_pmu.h"
#ifndef EAGAIN
#define EAGAIN 11
#endif
static bool pmu_off=true;
static int pmu_error;
static unsigned pmu_reads;
int pen_gpu_pmu_read(struct device_node *gpu,struct pen_gpu_pmu_status *status)
{
	assert(gpu && status); ++pmu_reads;
	memset(status,0,sizeof(*status));
	if (pmu_error) return pmu_error;
	status->off_and_idle=pmu_off;
	return 0;
}
#undef regulator_set_voltage
#undef regulator_enable
#undef regulator_disable
#undef regulator_get_voltage
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#ifndef smp_store_release
#define smp_store_release(p,v) __atomic_store_n((p),(v),__ATOMIC_RELEASE)
#define smp_load_acquire(p) __atomic_load_n((p),__ATOMIC_ACQUIRE)
#endif
static pthread_mutex_t device_mutex=PTHREAD_MUTEX_INITIALIZER;
static void device_lock(struct device *device)
{ assert(device); assert(!pthread_mutex_lock(&device_mutex)); }
static void device_unlock(struct device *device)
{ assert(device); assert(!pthread_mutex_unlock(&device_mutex)); }
struct operation { char kind; unsigned index; unsigned long value; };
static struct operation operations[8192];
static unsigned operation_count;
static int foreign_min_uv=825000;
static int voltage_read_override=-1;
static void record(char kind,unsigned index,unsigned long value)
{ assert(operation_count<ARRAY_SIZE(operations)); operations[operation_count++]=(struct operation){kind,index,value}; }
static int regulator_set_voltage(struct regulator *reg,int low,int high)
{
	record('V',0,low);
	int result=boundary_set_voltage(reg,low,high);
	if (!result && reg->voltage<foreign_min_uv) reg->voltage=foreign_min_uv;
	return result;
}
static int regulator_enable(struct regulator *reg)
{ record('E',0,0); return boundary_enable(reg); }
static int regulator_disable(struct regulator *reg)
{ record('D',0,0); return boundary_disable(reg); }
static int regulator_get_voltage(struct regulator *reg)
{ int voltage=boundary_get_voltage(reg); return voltage_read_override>=0?voltage_read_override:voltage; }

struct clk { unsigned index, references, active; unsigned long rate; };
static struct clk clocks[4];
static int clock_get_error=-1, clock_prepare_error=-1;
static bool wrong_device, two_rails, bad_clock_names, rate_write_error, bad_readback, prepare_rate_drift;
static unsigned rate_writes;
static const char *clock_names[]={"clk_mali","clk_gpu","clk_gpu_brg","aclk_gpu"};
static bool of_machine_is_compatible(const char *name)
{ assert(!strcmp(name,"rockchip,rk3562")); return !wrong_device; }
static bool of_device_is_compatible(struct device_node *node,const char *name)
{ assert(node && !strcmp(name,"arm,mali-bifrost")); return !wrong_device; }
static bool of_property_read_bool(struct device_node *node,const char *name)
{ assert(node && !strcmp(name,"mem-supply")); return two_rails; }
static int of_property_count_strings(struct device_node *node,const char *name)
{ assert(node && !strcmp(name,"clock-names")); return bad_clock_names?3:4; }
static int of_property_match_string(struct device_node *node,const char *property,const char *value)
{
	assert(node && !strcmp(property,"clock-names"));
	for (unsigned i=0;i<ARRAY_SIZE(clock_names);++i) if (!strcmp(value,clock_names[i])) return i;
	return -EINVAL;
}
static struct clk *of_clk_get(struct device_node *node,int index)
{
	assert(node && index>=0 && index<4);
	if (index==clock_get_error) return ERR_PTR(-ENODEV);
	++clocks[index].references; return &clocks[index];
}
static void clk_put(struct clk *clock)
{ assert(clock && clock->references>7); --clock->references; }
static unsigned long clk_get_rate(struct clk *clock)
{ assert(clock==&clocks[0]); return bad_readback && rate_writes?123:clock->rate; }
static int clk_prepare_enable(struct clk *clock)
{
	record('C',clock->index,0);
	if ((int)clock->index==clock_prepare_error) return -EIO;
	++clock->active;
	if (prepare_rate_drift && clock->index==3) clocks[0].rate=700000000;
	return 0;
}
static void clk_disable_unprepare(struct clk *clock)
{ record('c',clock->index,0); assert(clock->active>2); --clock->active; }
static int clk_set_rate(struct clk *clock,unsigned long rate)
{
	assert(clock==&clocks[0]); ++rate_writes; record('F',0,rate);
	clock->rate=rate; return rate_write_error?-EIO:0;
}
#endif

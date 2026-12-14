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
#ifndef PEN_GPU_OPPS_BOUNDARY_H
#define PEN_GPU_OPPS_BOUNDARY_H
#define PEN_GPU_OPP_BOUNDARY 1
#define of_property_read_bool domain_read_bool
#define of_device_is_compatible domain_compatible
#define of_property_match_string domain_match_string
#include "gpu_domain_boundary.h"
#undef of_property_read_bool
#undef of_device_is_compatible
#undef of_property_match_string
#include <stdio.h>
#include <sys/types.h>
typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;
typedef int32_t s32;
typedef int64_t s64;
#define EOPNOTSUPP 95
#define EEXIST 17
#define ERANGE 34
#define ENOENT 2
#define ESHUTDOWN 108
#define THERMAL_TEMP_INVALID (-274000)
/* Match the real Linux macro; ordinary C field names are not isolated from it. */
#define current get_current()
struct test_property { const char *name; const void *value; unsigned bytes; };
static struct device_node gpu,table_node,children[33];
static bool table_missing, creation_fails, add_fails, count_mismatch, original_mismatch;
static bool borrow_on_remove, borrowed_disabled;
static unsigned adjust_calls, fail_adjust_at, removals, property_puts, table_puts;
static unsigned cell_gets,cell_puts,cell_live;
static const char *cell_get_error,*cell_read_error,*cell_short;
static bool reenter_adjust;
static void opp_adjust_notification(void);
static struct test_property *property(struct device_node *node,const char *name)
{
	if (!node->properties) return NULL;
	for (struct test_property *p=node->properties;p->name;++p) if (!strcmp(p->name,name)) return p;
	return NULL;
}
static bool of_property_read_bool(struct device_node *node,const char *name)
{ return node==&gpu?domain_read_bool(node,name):property(node,name)!=NULL; }
static bool of_device_is_compatible(struct device_node *node,const char *name)
{
	if (node==&gpu) return domain_compatible(node,name);
	assert(node==&table_node && !strcmp(name,"operating-points-v2")); return true;
}
static int of_property_match_string(struct device_node *node,const char *key,const char *value)
{
	if (node==&gpu) return domain_match_string(node,key,value);
	assert(node==&table_node && !strcmp(key,"nvmem-cell-names"));
	return !strcmp(value,"opp-info")?0:!strcmp(value,"mbist-vmin")?1:!strcmp(value,"pvtm")?2:-EINVAL;
}
static int of_property_count_u32_elems(struct device_node *node,const char *name)
{ struct test_property *p=property(node,name); return p && !(p->bytes%4)?(int)p->bytes/4:-EINVAL; }
static int of_property_read_u32_index(struct device_node *node,const char *name,unsigned index,u32 *out)
{
	struct test_property *p=property(node,name);
	if (!p || (index+1)*4>p->bytes) return -EINVAL;
	memcpy(out,(const char *)p->value+index*4,4); return 0;
}
static int of_property_read_u32(struct device_node *n,const char *name,u32 *out)
{ return of_property_read_u32_index(n,name,0,out); }
static int of_property_read_u64(struct device_node *node,const char *name,u64 *out)
{
	struct test_property *p=property(node,name);
	if (!p || p->bytes!=8) return -EINVAL;
	memcpy(out,p->value,8); return 0;
}
static void of_node_put(struct device_node *node) { assert(node && node->references>1); --node->references; }
static struct device_node *of_parse_phandle(struct device_node *node,const char *name,unsigned index)
{
	assert(node==&gpu && !strcmp(name,"operating-points-v2") && !index);
	if (table_missing) return NULL;
	++table_node.references; return &table_node;
}
static struct device_node *of_get_next_available_child(struct device_node *parent,struct device_node *previous)
{
	assert(parent==&table_node);
	struct device_node *next=previous?previous->next:parent->child;
	if (previous) of_node_put(previous);
	while (next && next->disabled) next=next->next;
	if (next) ++next->references;
	return next;
}
#define for_each_available_child_of_node(parent,node) \
	for (node=of_get_next_available_child(parent,NULL);node;node=of_get_next_available_child(parent,node))
static ssize_t strscpy(char *out,const char *in,size_t count)
{
	if (!count) return -7; /* Linux -E2BIG. */
	size_t length=strlen(in),copied=length<count?length:count-1;
	memcpy(out,in,copied); out[copied]=0;
	return length<count?(ssize_t)length:-7;
}

struct nvmem_cell { const char *name; u8 bytes[6]; unsigned length,bits,refs; };
static struct nvmem_cell cells[]={ {"pvtm",{0x2f,3},2,16,0}, {"mbist-vmin",{0x11},1,2,0},
	{"opp-info",{0},6,48,0} };
static void *cell_buffers[32];
static struct nvmem_cell *of_nvmem_cell_get(struct device_node *node,const char *name)
{
	assert(node==&table_node); ++cell_gets;
	if (cell_get_error && !strcmp(cell_get_error,name)) return ERR_PTR(-EIO);
	for (unsigned i=0;i<ARRAY_SIZE(cells);++i) if (!strcmp(cells[i].name,name)) { ++cells[i].refs; return &cells[i]; }
	return ERR_PTR(-ENOENT);
}
static void nvmem_cell_put(struct nvmem_cell *cell) { assert(cell->refs); --cell->refs; ++cell_puts; }
static void *nvmem_cell_read(struct nvmem_cell *cell,size_t *length)
{
	assert(cell->refs);
	if (cell_read_error && !strcmp(cell_read_error,cell->name)) return ERR_PTR(-EIO);
	*length=cell->length;
	if (cell_short && !strcmp(cell_short,cell->name)) --*length;
	u8 *bytes=malloc(*length?*length:1); assert(bytes); memcpy(bytes,cell->bytes,*length);
	if (cell->bits<8 && *length) bytes[0]&=(1u<<cell->bits)-1;
	for (unsigned i=0;i<ARRAY_SIZE(cell_buffers);++i) if (!cell_buffers[i]) {
		cell_buffers[i]=bytes; ++cell_live; return bytes;
	}
	abort();
}
#undef kfree
static void opp_kfree(void *pointer)
{
	for (unsigned i=0;i<ARRAY_SIZE(cell_buffers);++i) if (pointer && cell_buffers[i]==pointer) {
		cell_buffers[i]=NULL; --cell_live; break;
	}
	free(pointer);
}
#define kfree(p) opp_kfree(p)

struct dev_pm_opp { unsigned long hz,uv; unsigned refs; bool available; };
struct opp_table { bool exists,added; unsigned refs,count; char *name; struct dev_pm_opp rows[33]; };
static struct opp_table core;
static unsigned existing_empty;
static int dev_pm_opp_get_opp_count(struct device *dev)
{
	assert(dev && dev->of_node==&gpu);
	if (!core.exists) return existing_empty?0:-ENODEV;
	unsigned count=0;
	for (unsigned i=0;i<core.count;++i) count+=core.rows[i].refs && core.rows[i].available;
	return core.added && count_mismatch?(int)count-1:(int)count;
}
static struct opp_table *dev_pm_opp_get_opp_table(struct device *dev)
{
	assert(dev && dev->of_node==&gpu);
	if (creation_fails) return ERR_PTR(-ENOMEM);
	if (!core.exists) {
		core.exists=true; ++table_node.references; ++clocks[0].references;
	}
	++core.refs; return &core;
}
static struct opp_table *dev_pm_opp_set_prop_name(struct device *dev,const char *name)
{
	struct opp_table *table=dev_pm_opp_get_opp_table(dev);
	if (IS_ERR(table)) return table;
	assert(!table->name && !table->added);
	table->name=strdup(name); assert(table->name); return table;
}
static void dev_pm_opp_put_opp_table(struct opp_table *table)
{
	assert(table==&core && table->exists && table->refs); ++table_puts;
	if (!--table->refs) {
		assert(!table->added && !table->name);
		for (unsigned i=0;i<table->count;++i) assert(!table->rows[i].refs);
		table->exists=false; of_node_put(&table_node); clk_put(&clocks[0]);
	}
}
static void dev_pm_opp_put_prop_name(struct opp_table *table)
{
	assert(table==&core && !table->added && table->name); ++property_puts;
	for (unsigned i=0;i<table->count;++i) assert(!table->rows[i].refs);
	free(table->name); table->name=NULL; dev_pm_opp_put_opp_table(table);
}
static int dev_pm_opp_of_add_table(struct device *dev)
{
	assert(dev && core.exists && !core.added);
	if (add_fails) return -EINVAL;
	unsigned count=0;
	for (struct device_node *node=table_node.child;node;node=node->next) {
		if (node->disabled) continue;
		u64 hz; u32 uv; char name[48];
		assert(!of_property_read_u64(node,"opp-hz",&hz));
		snprintf(name,sizeof(name),"opp-microvolt-%s",core.name?core.name:"");
		if (!property(node,name)) strcpy(name,"opp-microvolt");
		assert(!of_property_read_u32_index(node,name,0,&uv));
		core.rows[count++]=(struct dev_pm_opp){hz,uv,1,true};
	}
	core.count=count; core.added=true; ++core.refs; return 0;
}
static void dev_pm_opp_of_remove_table(struct device *dev)
{
	assert(dev && core.exists && core.added); ++removals;
	if (borrow_on_remove) {
		++core.rows[0].refs;
		if (borrowed_disabled) core.rows[0].available=false;
	}
	for (unsigned i=0;i<core.count;++i) { assert(core.rows[i].refs); --core.rows[i].refs; }
	core.added=false; dev_pm_opp_put_opp_table(&core);
}
static struct dev_pm_opp *dev_pm_opp_find_freq_exact(struct device *dev,unsigned long hz,bool available)
{
	assert(dev);
	if (!core.exists) return ERR_PTR(-ENODEV);
	for (unsigned i=0;i<core.count;++i) if (core.rows[i].hz==hz && core.rows[i].refs && core.rows[i].available==available) {
		++core.rows[i].refs; return &core.rows[i];
	}
	return ERR_PTR(-ERANGE);
}
static void dev_pm_opp_put(struct dev_pm_opp *opp) { assert(opp->refs); --opp->refs; }
static unsigned long dev_pm_opp_get_voltage(struct dev_pm_opp *opp) { return opp->uv+(original_mismatch?1:0); }
static int dev_pm_opp_adjust_voltage(struct device *dev,unsigned long hz,unsigned long uv,
				    unsigned long low,unsigned long high)
{
	assert(dev && core.added && low<=uv && uv<=high); ++adjust_calls;
	if (adjust_calls==fail_adjust_at) return -EIO;
	for (unsigned i=0;i<core.count;++i) if (core.rows[i].hz==hz) {
		bool changed=core.rows[i].uv!=uv; core.rows[i].uv=uv; record('M',i,uv);
		if (changed && reenter_adjust) opp_adjust_notification();
		return 0;
	}
	return -ERANGE;
}
#endif

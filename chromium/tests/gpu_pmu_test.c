/* SPDX-License-Identifier: GPL-2.0-only */
/* Production snapshot code; DT, syscon lookup and individual bus reads are spies. */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#define ERR_PTR(v) ((void *)(intptr_t)(v))
#define PTR_ERR(v) ((long)(intptr_t)(v))
#define IS_ERR(v) ((uintptr_t)(v)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(v) (!(v)||IS_ERR(v))
struct device_node { unsigned id,refs; };
static struct device_node gpu={0,1}, provider={1,1}, pmu={2,1}, root={3,1}, bus={4,1};
struct regmap { unsigned unused; };
static struct regmap map;
static const char *scenario;
static unsigned bus_reads,lookups;
static int read_error_at=-1, changed_at=-1, clear_at=-1;
static bool is(const char *s) { return !strcmp(scenario,s); }
static bool of_machine_is_compatible(const char *s) { assert(!strcmp(s,"rockchip,rk3562")); return !is("machine"); }
static bool of_device_is_compatible(struct device_node *n,const char *s)
{
	if (n==&gpu) { assert(!strcmp(s,"arm,mali-bifrost")); return !is("gpu-compatible"); }
	if (n==&provider) { assert(!strcmp(s,"rockchip,rk3562-power-controller")); return !is("provider-compatible"); }
	assert(n==&pmu);
	if (!strcmp(s,"syscon")) return !is("not-syscon");
	assert(!strcmp(s,"rockchip,rk3562-pmu")); return !is("pmu-compatible");
}
static bool of_device_is_available(struct device_node *n)
{ return !((n==&provider && is("provider-disabled")) || (n==&pmu && is("pmu-disabled"))); }
static int of_property_count_elems_of_size(struct device_node *n,const char *s,int size)
{
	assert(size==4);
	if (n==&gpu) { assert(!strcmp(s,"power-domains")); return is("domain-count")?3:2; }
	assert(n==&pmu && !strcmp(s,"reg")); return is("reg-count")?3:4;
}
static int of_property_read_u32_index(struct device_node *n,const char *s,unsigned index,unsigned *v)
{
	assert(n==&gpu && !strcmp(s,"power-domains") && index==1);
	if (is("domain-missing")) return -ENOENT;
	*v=is("domain-id")?0:8; return 0;
}
static struct device_node *of_parse_phandle(struct device_node *n,const char *s,int index)
{ assert(n==&gpu && !strcmp(s,"power-domains") && !index); if (is("provider-missing")) return NULL; ++provider.refs; return &provider; }
static struct device_node *of_get_parent(struct device_node *n)
{
	struct device_node *p=NULL;
	if (n==&provider && !is("pmu-missing")) p=&pmu;
	else if (n==&pmu && !is("root-missing")) p=&root;
	else if (n==&root && is("translated-bus")) p=&bus;
	if (p) ++p->refs;
	return p;
}
static void of_node_put(struct device_node *n) { if (n) { assert(n->refs>1); --n->refs; } }
static int of_property_read_u32(struct device_node *n,const char *s,unsigned *v)
{
	if (n==&provider) { assert(!strcmp(s,"#power-domain-cells")); *v=is("domain-cells")?2:1; }
	else if (n==&pmu) { assert(!strcmp(s,"reg-io-width")); *v=is("reg-width")?2:4; }
	else {
		assert(n==&root);
		if (!strcmp(s,"#address-cells")) *v=is("address-cells")?1:2;
		else { assert(!strcmp(s,"#size-cells")); *v=is("size-cells")?1:2; }
	}
	return is("property-error")?-EIO:0;
}
static void *of_find_property(struct device_node *n,const char *s,void *len)
{
	assert(n==&pmu && !len);
	if (!strcmp(s,"big-endian")) return is("big-endian")?n:NULL;
	assert(!strcmp(s,"reg-io-width")); return (is("reg-width")||is("explicit-width"))?n:NULL;
}
static int of_property_read_u32_array(struct device_node *n,const char *s,unsigned *v,unsigned count)
{
	assert(n==&pmu && !strcmp(s,"reg") && count==4);
	unsigned values[]={0,0xff258000,0,0x1000}; memcpy(v,values,sizeof(values));
	if (is("reg-address")) v[1]^=0x1000;
	if (is("reg-size")) v[3]=0x100;
	if (is("reg-high-address")) v[0]=1;
	if (is("reg-high-size")) v[2]=1;
	return is("reg-error")?-EIO:0;
}
static struct regmap *syscon_node_to_regmap(struct device_node *n)
{ assert(n==&pmu); ++lookups; return is("map-error")?ERR_PTR(-ENXIO):is("map-null")?NULL:&map; }
static int regmap_read(struct regmap *m,unsigned offset,unsigned *value)
{
	static const unsigned offsets[]={0x230,0x110,0x120,0x128};
	assert(m==&map && offset==offsets[bus_reads%4]);
	unsigned at=bus_reads++;
	if ((int)at==read_error_at) return -EIO;
	*value=at%4?2:1;
	if ((int)(at%4)==clear_at || (int)at==changed_at) *value=0;
	if (is("unrelated-transitions") && at>=4) *value|=0x100;
	return 0;
}
/* No register-write API is declared. The production code cannot write PMU. */
#include "../kernel-compat/pen_gpu_pmu.c"

int main(int argc,char **argv)
{
	assert(argc==2); scenario=argv[1];
	if (!strncmp(scenario,"read-",5)) read_error_at=strtol(scenario+5,NULL,10);
	if (!strncmp(scenario,"change-",7)) changed_at=4+strtol(scenario+7,NULL,10);
	if (!strncmp(scenario,"on-",3)) clear_at=strtol(scenario+3,NULL,10);
	struct pen_gpu_pmu_status status; memset(&status,0xff,sizeof(status));
	int result=pen_gpu_pmu_read(is("null-gpu")?NULL:&gpu,&status);
	if (is("normal") || is("explicit-width") || is("unrelated-transitions") || clear_at==1 || changed_at==5) {
		assert(!result && status.off_and_idle && bus_reads==8);
	} else if (clear_at>=0) {
		assert(!result && !status.off_and_idle && bus_reads==8);
	} else {
		assert(result<0 && !memcmp(&status,&(struct pen_gpu_pmu_status){0},sizeof(status)));
		if (changed_at>=0) assert(result==-EAGAIN && bus_reads==8);
		else if (read_error_at>=0) assert(result==-EIO && bus_reads==(unsigned)read_error_at+1);
		else if (is("map-error")) assert(result==-ENXIO && !bus_reads && lookups==1);
		else if (is("map-null")) assert(result==-ENODEV && !bus_reads && lookups==1);
		else assert(!bus_reads && !lookups);
	}
	assert(gpu.refs==1 && provider.refs==1 && pmu.refs==1 && root.refs==1 && bus.refs==1);
	assert(pen_gpu_pmu_read(&gpu,NULL)==-EINVAL);
	return 0;
}

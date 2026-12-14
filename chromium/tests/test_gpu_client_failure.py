# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual Mali abort + domain/supply/calibration stack; only core/hardware mocked."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile

HERE=Path(__file__).parent
PROJECT=HERE.parents[1]
CASES=('active','prepared','pmu-on','pmu-unstable','pmu-read-error','provider-first',
       'release-vote-error','release-disable-error','external-pm-after-client','invalid-api',
       'direct-client-status','quiesce-rpm-error')
RETIRED_CASES=('cleanup-active','cleanup-prepared','cleanup-closing',
       *('cleanup-guard-'+guard for guard in ('retired','failed','gpu','own-disable','enabled',
           'suspended','powered','pm-ref','wake','error')),
       'cleanup-clock-error','cleanup-rpm-error','cleanup-provider-unknown','cleanup-pmu-on','cleanup-pmu-unstable',
       'cleanup-pmu-error','cleanup-vote-error','cleanup-supply-unknown',
       'cleanup-disable-before','cleanup-disable-after')
RETIRED_GUARDS={
    'retired':'smp_load_acquire(&kbdev->pen_reset_retired)',
    'failed':'atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED',
    'gpu':'!READ_ONCE(kbdev->pm.backend.gpu_powered)',
    'own-disable':'platform->pen_runtime_disabled',
    'enabled':'!pm_runtime_enabled(kbdev->dev)',
    'suspended':'pm_runtime_status_suspended(kbdev->dev)',
    'powered':'!platform->is_powered',
    'pm-ref':'!platform->pm_ref_held',
    'wake':'!platform->pen_wake_held',
    'error':'error < 0',
}
RETIRED_MUTATIONS=('retired-old-control','retired-no-profile',
    *('retired-drop-'+guard for guard in RETIRED_GUARDS),
    'retired-no-acquire','retired-reorder-proof','retired-no-target-lock','retired-no-helper',
    'retired-forgive-eagain','retired-mask-error','retired-clear-error','retired-early-frequency')


def run(control_only=False,retired_only=False):
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    paths=[Path(__file__),HERE/'gpu_client_failure_test.c',HERE/'pen_mali_pm_test.c',HERE/'gpu_opps_test.c',
        *[HERE/'fixtures'/name for name in ('gpu_pm_boundary.h','gpu_opps_boundary.h','gpu_domain_boundary.h','gpu_supply_test_boundary.h')],
        *[PROJECT/'chromium/kernel-compat'/name for name in ('pen_gpu_supply.c','pen_gpu_supply.h','pen_gpu_domain.c',
            'pen_gpu_domain.h','pen_gpu_opps.c','pen_gpu_opps.h','pen_gpu_pmu.h')],
        PROJECT/'chromium/driver-overlays/pen_mali_pm.c',PROJECT/'chromium/driver-overlays/pen_mali_pm.h']
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths};results={}
    with tempfile.TemporaryDirectory(prefix='pen-client-failure-') as tmp:
        root=Path(tmp)
        stage=root/'source'
        for path in paths:
            if path.suffix in ('.c','.h'):
                target=stage/path.relative_to(PROJECT);target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(path.read_bytes())
        for name in ('clk.h','of_clk.h','device.h','err.h','errno.h','kernel.h','list.h','module.h','mutex.h',
                'of.h','slab.h','string.h','regulator/consumer.h','nvmem-consumer.h','pm_opp.h','thermal.h','types.h','devfreq.h'):
            path=root/'linux'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('#include "gpu_opps_boundary.h"\n')
        for name in ('linux/pm_runtime.h','mali_kbase.h','platform/rk/mali_kbase_rk.h'):
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('#include "gpu_pm_boundary.h"\n')
        domain_original=(PROJECT/'chromium/kernel-compat/pen_gpu_domain.c').read_text()
        pm_original=(PROJECT/'chromium/driver-overlays/pen_mali_pm.c').read_text()
        variants=('retired',) if retired_only else ('control',) if control_only else ('control','candidate','poison-client','skip-physical-proof',
            'clear-error-on-off','forgive-provider','ignore-disable-error','return-foreign-clock','unseal-client',
            'ignore-quiesce-rpm-error','ignore-known-client-error','retired',*RETIRED_MUTATIONS)
        for variant in variants:
            domain=domain_original;pm=pm_original;cases=CASES;reason=None
            retired_test=variant.startswith('retired')
            if variant=='control':cases,reason=('active',),'after.state==before.state'
            elif retired_test:
                cases=RETIRED_CASES+CASES
                if variant=='retired-no-profile':cases=('cleanup-profile-disabled',)
                elif variant!='retired':
                    start=pm.index('#ifdef PEN_GPU_STOCK_RESET_REFS',pm.index('int pen_mali_pm_power_off_locked('))
                    end=pm.index('\n#endif',start)+len('\n#endif')
                    original=pm[start:end];altered=original
                    reason='cleanup_off(kbdev)==expected'
                    if variant=='retired-old-control':
                        altered='';cases=('cleanup-active',)
                    elif variant.startswith('retired-drop-'):
                        guard=variant.removeprefix('retired-drop-')
                        token=RETIRED_GUARDS[guard];assert altered.count(token)==1
                        altered=altered.replace(token,'true',1)
                        cases=('cleanup-guard-'+guard,)
                        if guard=='retired':reason='pm_retirement_acquires==1'
                        if guard=='failed':reason='pm_retirement_acquires==1 && pm_reset_reads==1'
                        if guard=='gpu':reason='pm_retirement_acquires==1 && pm_reset_reads==1 && pm_powered_reads==1'
                    elif variant=='retired-no-acquire':
                        token=RETIRED_GUARDS['retired'];assert altered.count(token)==1
                        altered=altered.replace(token,'READ_ONCE(kbdev->pen_reset_retired)',1)
                        cases=('cleanup-active',);reason='pm_retirement_acquires==1'
                    elif variant=='retired-reorder-proof':
                        first=RETIRED_GUARDS['retired'];second=RETIRED_GUARDS['failed']
                        altered=altered.replace(first,'RESET_PROOF_PLACEHOLDER',1).replace(second,first,1).replace('RESET_PROOF_PLACEHOLDER',second,1)
                        cases=('cleanup-active',);reason='pm_retirement_acquires==1'
                    elif variant=='retired-no-target-lock':
                        for token in ('\t\t\tmutex_lock(&platform->pen_target_lock);\n',
                                      '\t\t\tmutex_unlock(&platform->pen_target_lock);\n'):
                            assert altered.count(token)==1;altered=altered.replace(token,'',1)
                        cases=('cleanup-active',);reason='pthread_mutex_trylock(&lock->native)==EBUSY'
                    elif variant=='retired-no-helper':
                        token='error = pen_gpu_domain_power_off(platform->pen_domain);';assert altered.count(token)==1
                        altered=altered.replace(token,'error = 0;',1)
                        cases=('cleanup-active',);reason='pm_cleanup_calls=='
                    elif variant=='retired-forgive-eagain':
                        token='error = pen_gpu_domain_power_off(platform->pen_domain);';assert altered.count(token)==1
                        altered=altered.replace(token,token+'\n\t\t\tif (error == -EAGAIN) error = 0;',1)
                        cases=('cleanup-pmu-on',)
                    elif variant=='retired-mask-error':
                        token='return error;';assert altered.count(token)==1
                        altered=altered.replace(token,'return error ? pen_mali_pm_latch(platform, error) : 0;',1)
                        cases=('cleanup-pmu-error',)
                    elif variant=='retired-clear-error':
                        token='kbdev->current_freqs[0] = 0;';assert altered.count(token)==1
                        altered=altered.replace(token,token+'\n\t\t\tplatform->pen_error = 0;',1)
                        cases=('cleanup-active',);reason='p->pen_error==latched'
                    elif variant=='retired-early-frequency':
                        token='\t\t\tif (!error)\n';assert altered.count(token)==1
                        altered=altered.replace(token,'',1)
                        cases=('cleanup-pmu-on',);reason='kbdev->current_freqs[0]=='
                    else:raise ValueError('Unknown retirement mutation: '+variant)
                    pm=pm[:start]+altered+pm[end:]
            elif variant=='poison-client':
                old='pen_gpu_domain_fail_client(platform->pen_domain, error);';assert pm.count(old)==1
                pm=pm.replace(old,'pen_gpu_domain_abort(platform->pen_domain, error);',1)
                cases,reason=('active',),'after.state==before.state'
            elif variant=='skip-physical-proof':
                old='if (error == -EAGAIN || (!error && !physical.off_and_idle))';assert domain.count(old)==1
                domain=domain.replace(old,'if (false)',1);cases,reason=('pmu-on',),'==stopped'
            elif variant=='clear-error-on-off':
                old='\tdomain->state = PEN_GPU_DOMAIN_OFF;\n\tdomain->applied_hz = 0;';assert domain.count(old)==1
                domain=domain.replace(old,'\tdomain->error = 0;\n'+old,1)
                cases,reason=('active',),'after.state==PEN_GPU_DOMAIN_OFF&&after.error==-EIO'
            elif variant=='forgive-provider':
                old='int pen_gpu_domain_fail_client(struct pen_gpu_domain *domain, int error)'
                at=domain.index(old);tail=domain[at:]
                token='\tmutex_lock(&domain->lock);';assert tail.count(token)>=1
                tail=tail.replace(token,token+'\n\tif (domain->state == PEN_GPU_DOMAIN_UNKNOWN) { domain->state = PEN_GPU_DOMAIN_PREPARED; domain->error = 0; }',1)
                domain=domain[:at]+tail;cases,reason=('provider-first',),'after.state==PEN_GPU_DOMAIN_UNKNOWN&&after.error==-EIO'
            elif variant=='ignore-disable-error':
                old='\tif (error)\n\t\treturn pen_gpu_domain_fail(domain, error, "disable supply");';assert domain.count(old)==1
                domain=domain.replace(old,'',1);cases,reason=('release-disable-error',),'error==-EIO'
            elif variant=='return-foreign-clock':
                old='\twhile (domain->active_clocks)\n\t\tclk_disable_unprepare(domain->clocks[--domain->active_clocks]);';assert domain.count(old)==1
                new='\twhile (domain->active_clocks) {\n\t\t--domain->active_clocks;\n\t\tclk_disable_unprepare(domain->clocks[domain->active_clocks]);\n\t\tclk_disable_unprepare(domain->clocks[domain->active_clocks]);\n\t}'
                domain=domain.replace(old,new,1);cases,reason=('active',),'clock->active>2'
            elif variant=='unseal-client':
                at=domain.index('int pen_gpu_domain_prepare(');end=domain.index('EXPORT_SYMBOL_GPL(pen_gpu_domain_prepare);',at)
                body=domain[at:end];old='if (domain->error)';assert body.count(old)==1
                domain=domain[:at]+body.replace(old,'if (domain->state == PEN_GPU_DOMAIN_UNKNOWN)',1)+domain[end:]
                cases,reason=('active',),'pen_gpu_domain_prepare(d)==-EIO'
            elif variant=='ignore-quiesce-rpm-error':
                at=pm.index('int pen_mali_pm_quiesce(');end=pm.index('\n#endif',at)
                body=pm[at:end];old='\t\t\tpen_gpu_domain_abort(platform->pen_domain, error);';assert body.count(old)==1
                pm=pm[:at]+body.replace(old,'',1)+pm[end:]
                cases,reason=('quiesce-rpm-error',),'after.state==PEN_GPU_DOMAIN_UNKNOWN&&after.error==-EIO'
            elif variant=='ignore-known-client-error':
                old='(status.error < 0 || status.state == PEN_GPU_DOMAIN_UNKNOWN)';assert pm.count(old)==1
                pm=pm.replace(old,'status.state == PEN_GPU_DOMAIN_UNKNOWN',1)
                cases,reason=('direct-client-status',),'pen_mali_pm_error(&kbdev)==-EIO&&platform.pen_error==-EIO'
            (stage/'chromium/kernel-compat/pen_gpu_domain.c').write_text(domain)
            (stage/'chromium/driver-overlays/pen_mali_pm.c').write_text(pm)
            binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
                '-DPEN_GPU_STOCK_FATAL_QUIESCE=1',
                *([] if variant=='control' else ['-DPEN_GPU_STOCK_CLIENT_FAILURE=1']),
                *(['-DPEN_PM_RETIRED_TEST=1','-DPEN_GPU_STOCK_CONTEXT_CANCEL=1'] if retired_test else []),
                *(['-DPEN_GPU_STOCK_RESET_REFS=1'] if retired_test and variant!='retired-no-profile' else []),
                '-I'+str(root),'-I'+str(stage/'chromium/tests/fixtures'),'-I'+str(stage/'chromium/driver-overlays'),
                '-I'+str(stage/'chromium/kernel-compat'),str(stage/'chromium/tests/gpu_client_failure_test.c'),'-o',str(binary)],check=True,timeout=30)
            for case in cases:
                done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if reason:
                    if done.returncode!=-6 or reason not in done.stderr:
                        raise RuntimeError(variant+' did not reproduce intended failure: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),actual_domain_source_sha256=hashlib.sha256(domain.encode()).hexdigest(),
                actual_pm_source_sha256=hashlib.sha256(pm.encode()).hexdigest(),
                expected_assertion=reason)
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=s for p,s in inputs.items()):raise RuntimeError('Client failure inputs changed')
    return dict(results=results,inputs_sha256=inputs,actual_pm_domain_supply_and_policy=True,
        core_rpm_regulator_clocks_and_pmu_mocked=True,hardware_accepted=False,global_reset_leases_returned=False,
        staged_callback_and_reset_retirement_coupling_executed=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--control-only',action='store_true')
    parser.add_argument('--retired-only',action='store_true')
    args=parser.parse_args()
    print(json.dumps(run(args.control_only,args.retired_only),indent=2))

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the full independent idle owner; no kernel/provider/hardware claim."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HERE=Path(__file__).parent
SOURCE=HERE.parent/'mpp-driver-patches/idle-helper'
CONSTRUCTOR_CASES=('machine','stock-device',
       'encoder-disabled','domain-count','domain-id','domain-error','provider-missing',
       'provider-compatible','provider-disabled','domain-cells','pmu-missing','pmu-disabled',
       'pmu-compatible','not-syscon','big-endian','reg-width','scalar-error','reg-address',
       'reg-size','reg-high','reg-error','translated-encoder','translated-pmu','vi-missing',
       'vi-disabled','vepu-missing','vepu-disabled','duplicate-vepu','map-error','map-null',
       'alloc-error','module-error')
CASES=('normal','repeat','explicit-width','sibling-change','duplicate-get',*CONSTRUCTOR_CASES,
       'pm-error','pm-inactive','parent-off','encoder-off',
       'foreign-request','foreign-idle','pre-change',*('pre-read-'+str(n)for n in range(8)),
       'enter-write-before','enter-write-after','enter-timeout','power-lost','ack-only','idle-only','request-stuck','late-confirm',
       'end-read-error','end-write-error','end-timeout')


def run():
    files=[Path(__file__),HERE/'mpp_idle_test.c',SOURCE/'pen_mpp_idle.c',SOURCE/'pen_mpp_idle.h']
    hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in files}
    with tempfile.TemporaryDirectory(prefix='pen-mpp-idle-')as temporary:
        root=Path(temporary)
        for name in ('device.h','err.h','errno.h','kernel.h','ktime.h','mfd/syscon.h','module.h','mutex.h','of.h','pm_runtime.h','regmap.h','slab.h','delay.h','string.h'):
            p=root/'linux'/name;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text('#include_next <linux/errno.h>\n'if name=='errno.h'else '/* Kernel boundary declared before complete production source. */\n')
        # Stage exact owned sources to permit targeted mutations without editing
        # repository files. The fixture includes that whole implementation.
        import shutil
        tests=root/'chromium/tests';tests.mkdir(parents=True)
        shutil.copytree(SOURCE,root/'chromium/mpp-driver-patches/idle-helper')
        shutil.copy2(HERE/'mpp_idle_test.c',tests/'mpp_idle_test.c')
        source=root/'chromium/mpp-driver-patches/idle-helper/pen_mpp_idle.c'
        original=source.read_text();results=[]
        def exercise(label,cases,mutation=None):
            text=original
            if mutation:
                before,after=mutation
                if text.count(before)!=1:raise ValueError('Non-unique idle mutation: '+label)
                text=text.replace(before,after,1)
            source.write_text(text);binary=root/label
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
            '-I'+str(root),str(tests/'mpp_idle_test.c'),'-o',str(binary)],check=True,timeout=30)
            for case in cases:
                p=subprocess.run([str(binary),case,'reject'if case in CONSTRUCTOR_CASES else 'accept'],capture_output=True,text=True,timeout=5,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if mutation:
                    if p.returncode!=42 or not p.stderr.startswith('CONTRACT: ') or 'Sanitizer' in p.stderr:raise RuntimeError(f'Invalid mutation {case}: {p.returncode} {p.stderr}')
                elif p.returncode or p.stderr or p.stdout!='PASS idle owner contract\n':raise RuntimeError(f'{case}: {p.returncode} {p.stderr}')
                results.append(dict(build=label,case=case,returncode=p.returncode,stderr=p.stderr))
        exercise('candidate',CASES)
        mutations=[
            ('owner','if (idle->owner != owner)','if (false && idle->owner != owner)','normal'),
            ('early-put','if (idle->owner || idle->pm_held || idle->state != PEN_MPP_IDLE_READY)',
             'if (false && (idle->owner || idle->pm_held || idle->state != PEN_MPP_IDLE_READY))','normal'),
            ('pm-gate','if (ret <= 0)','if (false && ret <= 0)','pm-inactive'),
            ('posted-owner','idle->owner = owner;','idle->owner = NULL;','enter-write-before'),
            ('failed-return','if (!ret) {\n\t\tidle->owner = NULL;','if (true) {\n\t\tidle->owner = NULL;','end-timeout'),
            ('parent','#define PEN_MPP_POWER_MASK (BIT(3) | BIT(5))','#define PEN_MPP_POWER_MASK BIT(3)','parent-off'),
            ('foreign','if ((after.request | after.ack | after.idle) & PEN_MPP_IDLE_MASK)',
             'if (false && ((after.request | after.ack | after.idle) & PEN_MPP_IDLE_MASK))','foreign-idle'),
            ('acks','if ((s.request & PEN_MPP_IDLE_MASK) == target &&\n\t\t    (s.ack & PEN_MPP_IDLE_MASK) == target && (s.idle & PEN_MPP_IDLE_MASK) == target)',
             'if ((s.request & PEN_MPP_IDLE_MASK) == target)','enter-timeout'),
            ('hiword','(PEN_MPP_IDLE_MASK << 16) | PEN_MPP_IDLE_MASK','PEN_MPP_IDLE_MASK','normal'),
            ('descriptor','\t\t\tof_node_put(found);','\t\t\t/* omitted */','duplicate-vepu'),
            ('module','if (!try_module_get(THIS_MODULE))','if (false && !try_module_get(THIS_MODULE))','normal'),
            ('barrier','(PEN_MPP_IDLE_MASK << 16) | PEN_MPP_IDLE_MASK);\n\tmb();',
             '(PEN_MPP_IDLE_MASK << 16) | PEN_MPP_IDLE_MASK);\n\t/* omitted */','normal'),
            ('deadline','if (s.power & PEN_MPP_POWER_MASK)\n\t\t\treturn -EHOSTDOWN;\n\t\tif (ktime_get_ns() - began >= PEN_MPP_IDLE_TIMEOUT_NS)',
             'if (s.power & PEN_MPP_POWER_MASK)\n\t\t\treturn -EHOSTDOWN;\n\t\tif (false && ktime_get_ns() - began >= PEN_MPP_IDLE_TIMEOUT_NS)','late-confirm'),
        ]
        for label,before,after,case in mutations:exercise('mutation-'+label,[case],(before,after))
    if any(hashlib.sha256(Path(n).read_bytes()).hexdigest()!=v for n,v in hashes.items()):raise RuntimeError('Idle sources changed')
    return dict(kind='actual-independent-mpp-idle-owner',cases=CASES,results=results,inputs_sha256=hashes,
        kernel_providers_refs_locks_and_time_mocked=True,physical_dma_quiescence_tested=False,
        client_lifetime_integration_tested=False,module_load_accepted=False,hardware_accepted=False)


class IdleTests(unittest.TestCase):
    def test_actual_idle_owner(self):run()


if __name__=='__main__':
    if '--receipt'in __import__('sys').argv:print(json.dumps(run(),indent=2))
    else:unittest.main()

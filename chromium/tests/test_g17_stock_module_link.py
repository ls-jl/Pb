# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Stock-target linker rejects invented exports, version tricks and log commands."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1]/'scripts/link_g17_stock_module.py'
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location('stock_module_link', SCRIPT)
LINK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LINK)
CONFIG = '\n'.join(('CONFIG_MODULES=y', 'CONFIG_MODULE_UNLOAD=y', 'CONFIG_MALI_BIFROST=m',
                    'CONFIG_ARM64=y', 'CONFIG_SMP=y', '# CONFIG_MODVERSIONS is not set'))


class StockModuleLinkTests(unittest.TestCase):
    def test_diagnostic_profile_needs_explicit_opt_in_and_complete_receipts(self):
        native=dict(outcome='compiled-relocatable-only',source_unchanged=True,
            controller_patches_unchanged=True,toolchain_unchanged=True,
            inputs=dict(target='g17-reset-fault',compiler_profile='gcc103',unpatched=False,historical_config=False),
            reset_owned_reference_return_and_separate_retirement_wait_compiled=True,
            failure_state_preserved_and_unknown_owners_retained=True,
            devfreq_lifecycle_and_reset_coordinator_compiled=True,
            terminal_reference_return_requires_helper_callback_close=True,
            reset_owned_pm_and_module_references_still_pending=False,
            diagnostic_init_failure_compiled=True,diagnostic_only_not_production_profile=True,
            fault_hardware_accepted=False)
        helper=dict(devfreq_helper_compiled=True,inputs=dict(devfreq_helper=True,platform_helper=True,
            readonly_probe=False,pmu_probe=False,bootstrap_probe=False))
        with self.assertRaises(ValueError):LINK.validate_native_target(native,helper)
        self.assertEqual(LINK.validate_native_target(native,helper,diagnostic=True),'g17-reset-fault')
        with self.assertRaises(ValueError):LINK.reviewed_make_profile('g17-reset-fault')
        owned,flags=LINK.reviewed_make_profile('g17-reset-fault',diagnostic=True)
        regular,base_flags=LINK.reviewed_make_profile('g17-reset-refs')
        self.assertEqual(owned,regular)
        self.assertEqual(flags,base_flags|{'-DPEN_GPU_STOCK_RESET_STATUS=1','-DPEN_GPU_STOCK_RESET_FAULT=1'})
        for key in ('diagnostic_init_failure_compiled','diagnostic_only_not_production_profile'):
            with self.assertRaises(ValueError):LINK.validate_native_target(dict(native,**{key:False}),helper,diagnostic=True)
        with self.assertRaises(ValueError):LINK.validate_native_target(dict(native,fault_hardware_accepted=True),helper,diagnostic=True)
        with self.assertRaises(ValueError):
            LINK.validate_native_target(dict(native,inputs=dict(native['inputs'],target='g17-reset-refs')),helper,diagnostic=True)

    def test_reset_target_requires_its_complete_reference_receipts(self):
        native=dict(outcome='compiled-relocatable-only',source_unchanged=True,
            controller_patches_unchanged=True,toolchain_unchanged=True,
            inputs=dict(target='g17-reset-refs',compiler_profile='gcc103',unpatched=False,historical_config=False),
            reset_owned_reference_return_and_separate_retirement_wait_compiled=True,
            failure_state_preserved_and_unknown_owners_retained=True,
            devfreq_lifecycle_and_reset_coordinator_compiled=True,
            terminal_reference_return_requires_helper_callback_close=True,
            reset_owned_pm_and_module_references_still_pending=False)
        helper=dict(outcome='linked-helper-candidate',thermal_helper_compiled=True,
            devfreq_helper_compiled=True,source_unchanged=True,controller_patches_unchanged=True,
            toolchain_unchanged=True,inputs=dict(devfreq_helper=True,platform_helper=True,
                readonly_probe=False,pmu_probe=False,bootstrap_probe=False))
        self.assertEqual(LINK.validate_native_target(native,helper),'g17-reset-refs')
        for key in ('reset_owned_reference_return_and_separate_retirement_wait_compiled',
                'devfreq_lifecycle_and_reset_coordinator_compiled','terminal_reference_return_requires_helper_callback_close'):
            with self.subTest(key=key),self.assertRaises(ValueError):
                LINK.validate_native_target(dict(native,**{key:False}),helper)
        for changed in (dict(helper,devfreq_helper_compiled=False),
                dict(helper,inputs=dict(helper['inputs'],devfreq_helper=False)),
                dict(helper,inputs=dict(helper['inputs'],readonly_probe=True))):
            with self.assertRaises(ValueError):LINK.validate_native_target(native,changed)
        for target in ('g17-devfreq-lifecycle','g17-managed','g17-context-drain','unknown'):
            with self.subTest(target=target),self.assertRaises(ValueError):
                LINK.validate_native_target(dict(native,inputs=dict(native['inputs'],target=target)),helper)

    def test_reset_flags_are_a_complete_explicit_profile_not_an_open_make_log(self):
        modules,flags=LINK.reviewed_make_profile('g17-reset-refs')
        self.assertEqual(modules,{'PEN_MALI_OWNED_'+n:'1' for n in
            ('PM','RESOURCES','CONTEXT','COUNTER','FENCE','CONTEXT_DRAIN','PRIVILEGED','INSTRUMENTATION','PM_DRAIN')})
        self.assertEqual(flags,{'-DPEN_GPU_STOCK_'+n+'=1' for n in
            ('PLATFORM_HANDOFF','OWNED_BOOTSTRAP','GUARDED_BINDING','OWNED_PM','OWNED_RESOURCES',
             'OWNED_THERMAL','MMIO_GUARD','FATAL_QUIESCE','RING_RETIRE','CONTEXT_CANCEL','CONTEXT_CLOSE',
             'COUNTER_DRAIN','COUNTER_TERMINAL','FENCE_OWNER','CONTEXT_DRAIN','PRIVILEGED_RETIRE',
             'CLIENT_FAILURE','INSTRUMENTATION_STOP','PM_DRAIN','DEVFREQ_OWNER','DEVFREQ_REFS','DEVFREQ_LIFECYCLE','RESET_REFS')})
        for target in ('g17-devfreq-lifecycle','g17-managed','unknown',None):
            with self.assertRaises(ValueError):LINK.reviewed_make_profile(target)

    def test_native_config_cannot_enable_version_crc_or_csf(self):
        LINK.validate_config(CONFIG)
        for text in (CONFIG.replace('# CONFIG_MODVERSIONS is not set', 'CONFIG_MODVERSIONS=y'),
                     CONFIG.replace('CONFIG_MALI_BIFROST=m', 'CONFIG_MALI_BIFROST=y'),
                     CONFIG+'\nCONFIG_MALI_CSF_SUPPORT=y', CONFIG.replace('CONFIG_ARM64=y', 'CONFIG_X86_64=y')):
            with self.assertRaises(ValueError):
                LINK.validate_config(text)

    def test_reference_rows_are_not_rewritten_or_claimed_as_stock(self):
        raw = '0x00000000\talpha\tvmlinux\tEXPORT_SYMBOL_GPL\tDMA_BUF'
        rows = LINK.parse_symvers(raw)
        self.assertEqual(rows['alpha']['row'], raw)
        self.assertEqual(rows['alpha']['namespace'], 'DMA_BUF')
        for text in ('', raw+'\n'+raw, raw.replace('0x00000000', '0x12345678'),
                     raw.replace('EXPORT_SYMBOL_GPL', 'UNKNOWN'), 'malformed'):
            with self.assertRaises(ValueError):
                LINK.parse_symvers(text)

    def test_kernel_and_helper_imports_require_both_real_owners(self):
        kernel = LINK.parse_symvers('0x00000000\talpha\tvmlinux\tEXPORT_SYMBOL_GPL\tDMA_BUF')
        helper = LINK.parse_symvers('0x00000000\tpen_gpu_domain_get\t/owned/pen_gpu_power\tEXPORT_SYMBOL_GPL')
        stock = {'alpha': dict(namespace='DMA_BUF')}
        meta = dict(license=['GPL'], import_ns=['DMA_BUF'])
        text, selected = LINK.select_exports({'alpha', '__this_module', 'pen_gpu_domain_get'}, meta,
                                             stock, kernel, helper, {'pen_gpu_domain_get'})
        self.assertEqual(text, kernel['alpha']['row']+'\n'+helper['pen_gpu_domain_get']['row']+'\n')
        self.assertNotIn('__this_module', selected)
        self.assertEqual(selected['pen_gpu_domain_get']['origin'], 'paired-helper')
        for imports, metadata, actual, reference, peers in (
            ({'invented'}, meta, stock, kernel, helper),
            ({'alpha'}, dict(license=['Proprietary'], import_ns=['DMA_BUF']), stock, kernel, helper),
            ({'alpha'}, dict(license=['GPL']), stock, kernel, helper),
            ({'alpha'}, meta, {}, kernel, helper),
            ({'alpha'}, meta, {'alpha': dict(namespace='OTHER')}, kernel, helper),
            ({'pen_gpu_domain_get'}, meta, stock, kernel, {})):
            with self.subTest(imports=imports), self.assertRaises(ValueError):
                LINK.select_exports(imports, metadata, actual, reference, peers, {'pen_gpu_domain_get'})
        for row in (dict(kernel['alpha'], owner='other-module'),):
            with self.assertRaises(ValueError):
                LINK.select_exports({'alpha'}, meta, stock, {'alpha': row}, helper, set())

    def test_snapshot_detects_content_mode_and_symlink_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); (root/'file').write_bytes(b'first'); (root/'link').symlink_to('file')
            first = LINK.tree_snapshot(root)
            (root/'file').write_bytes(b'other'); self.assertNotEqual(first, LINK.tree_snapshot(root))
            (root/'file').write_bytes(b'first'); (root/'file').chmod(0o700)
            self.assertNotEqual(first, LINK.tree_snapshot(root))
            (root/'file').chmod(first['file']['mode']); (root/'link').unlink(); (root/'link').symlink_to('absent')
            self.assertNotEqual(first, LINK.tree_snapshot(root))

    def test_make_log_only_allows_exact_reviewed_variables(self):
        with tempfile.TemporaryDirectory(prefix='pen-link-make-') as temporary:
            old = Path(temporary)/'old'; old.mkdir(); new = Path(temporary)/'new'
            source = '/pinned/source'; tools = {k:dict(path=v) for k,v in dict(
                make='/usr/bin/make', cc='/usr/bin/cc', CC='/gcc/bin/aarch64-none-linux-gnu-gcc',
                LD='/gcc/bin/ld', AS='/gcc/bin/as', AR='/gcc/bin/ar', NM='/gcc/bin/nm',
                OBJCOPY='/gcc/bin/objcopy', OBJDUMP='/gcc/bin/objdump', STRIP='/gcc/bin/strip').items()}
            flags = '-fmacro-prefix-map='+str(old/'module')+'/= -I'+str(old/'module/include')
            flags += ''.join(' -DPEN_GPU_STOCK_'+n+'=1' for n in ('PLATFORM_HANDOFF', 'OWNED_BOOTSTRAP',
                'GUARDED_BINDING', 'OWNED_PM', 'OWNED_RESOURCES', 'OWNED_THERMAL', 'MMIO_GUARD',
                'FATAL_QUIESCE', 'RING_RETIRE', 'CONTEXT_CANCEL', 'CONTEXT_CLOSE', 'COUNTER_DRAIN'))
            variables = dict(O=str(old/'kernel-out'), ARCH='arm64', CC=tools['CC']['path'], HOSTCC=tools['cc']['path'],
                CROSS_COMPILE='/gcc/bin/aarch64-none-linux-gnu-', KCFLAGS=flags,
                M=str(old/'module/drivers/gpu/arm/bifrost'), CONFIG_MALI_BIFROST='m',
                PEN_MALI_OWNED_PM='1', PEN_MALI_OWNED_RESOURCES='1', PEN_MALI_OWNED_CONTEXT='1', PEN_MALI_OWNED_COUNTER='1')
            variables.update({k:tools[k]['path'] for k in ('LD', 'AS', 'AR', 'NM', 'OBJCOPY', 'OBJDUMP', 'STRIP')})
            valid = ['/usr/bin/make', '-C', source, *[k+'='+v for k,v in variables.items()], '-j6', 'bifrost_kbase.o']
            receipt = dict(source_root=source, inputs=dict(tools=tools, jobs=6,target='g17-counter-ack')); log = old/'compile.log'
            def attempt(command):
                log.write_text(json.dumps(command)+'\n'); receipt['log_sha256']=LINK.sha(log)
                return LINK.make_command(receipt, old, new, 6)
            actual = attempt(valid)
            self.assertIn('M='+str(new/'module'), actual)
            self.assertIn('O='+str(new/'kernel-out'), actual)
            self.assertEqual(actual[-1], 'modules')
            tools['cc']['path']=str(Path('/usr/bin/cc').resolve())
            self.assertIn('HOSTCC='+tools['cc']['path'], attempt(valid))
            for extra in ('SHELL=/unreviewed', 'KCFLAGS=$(shell false)', 'ARCH=x86', '--eval=unreviewed'):
                with self.subTest(extra=extra), self.assertRaises(ValueError):
                    attempt([*valid[:-1], extra, valid[-1]])
            with self.assertRaises(ValueError):
                attempt([s.replace('COUNTER_DRAIN=1', 'COUNTER_DRAIN=0') for s in valid])


if __name__ == '__main__':
    unittest.main()

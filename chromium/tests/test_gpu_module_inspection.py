# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real AArch64 ELF fixtures; run in the existing pyelftools environment."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ENTRY = Path(__file__).resolve().parents[1] / 'scripts/inspect_gpu_module.py'
SPEC = importlib.util.spec_from_file_location('gpu_module_inspection', ENTRY)
READER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(READER)


class ModuleInspectionTests(unittest.TestCase):
    def build(self, root, name, role='stock', result=0, padding=8, target='aarch64-linux-gnu',
              version='5.10.160 SMP mod_unload aarch64', extra_import=None, dependency=None, owner_api=False,
              probe_version='readonly-3', platform_version='guarded-platform-2', bootstrap_api=False,
              pmu_version='pmu-readonly-1'):
        file = root / (name + '.c')
        api_names = (READER.PEER_API | (READER.READONLY_SUPPLY_API if owner_api else set())
                     if role == 'helper' else READER.PLATFORM_API if role == 'platform' else set())
        if role == 'platform' and platform_version in ('guarded-platform-3', 'guarded-platform-4'):
            api_names = READER.PLATFORM_V3_API
        if bootstrap_api: api_names |= READER.BOOTSTRAP_PEER_API
        exports = ''.join('int '+api+'(void) { return 0; }\n'
                          'static const long __ksymtab_'+api+' __attribute__((used,section("__ksymtab_gpl"))) = 0;\n'
                          for api in api_names)
        imports = sorted(READER.PEER_API) if role == 'probe' else sorted(READER.BOOTSTRAP_PEER_API) if role == 'bootstrap' else []
        if role == 'pmu-observer': imports=['regmap_read','syscon_node_to_regmap']
        if extra_import: imports.append(extra_import)
        calls = ''.join(api + '(); ' for api in imports)
        source = (''.join('extern int '+api+'(void);\n' for api in imports) +
                  'int init_module(void) __attribute__((section(".init.text")));\n'
                  f'int init_module(void) {{ {calls}return {result}; }}\nvoid cleanup_module(void) {{ }}\n'
                  f'struct metadata {{ char prefix[{padding}]; char name[56]; void *init, *exit; }};\n'
                  'struct metadata __this_module __attribute__((section(".gnu.linkonce.this_module"))) = '
                  f'{{ .name="{name}", .init=init_module, .exit=cleanup_module }};\n'+exports)
        info = dict(name=name, license='GPL v2', vermagic=version,
                    depends=dependency if dependency is not None else 'pen_gpu_power' if role in ('probe', 'bootstrap') else '')
        if role == 'probe': info['version'] = probe_version
        if role == 'bootstrap': info['version'] = 'bootstrap-1'
        if role == 'pmu-observer': info['version'] = pmu_version
        if role == 'platform':
            info['version'] = platform_version
            source += 'const unsigned pen_gpu_platform_layout[] __attribute__((used)) = {' + ','.join('64' for _ in READER.PLATFORM_LAYOUT_FIELDS) + '};\n'
        for key, value in info.items():
            source += f'static const char info_{key}[] __attribute__((used,section(".modinfo"))) = "{key}={value}";\n'
        file.write_text(source)
        obj = root / (name + '.ko')
        subprocess.run(['clang-18', '--target='+target, '-O2', '-fno-stack-protector',
                        '-c', str(file), '-o', str(obj)], check=True, timeout=20)
        return obj

    def test_pmu_observer_requires_read_only_closure_and_no_peer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);stock=self.build(root,'stock')
            exports={'regmap_read','syscon_node_to_regmap'}
            observer=self.build(root,'pen_gpu_pmu_observer','pmu-observer')
            actual=READER.verify(observer,stock,exports,'pmu-observer')
            self.assertFalse(actual['full_driver_abi_accepted'])
            for change in (dict(extra_import='regmap_write'),dict(extra_import='clk_set_rate'),
                           dict(dependency='pen_gpu_power'),dict(pmu_version='pmu-readonly-0')):
                bad=self.build(root,'pen_gpu_pmu_observer','pmu-observer',**change)
                with self.subTest(change=change),self.assertRaises(ValueError):
                    READER.verify(bad,stock,exports|{'regmap_write','clk_set_rate'},'pmu-observer')

    def test_real_helper_and_stock_scaffold_compare_without_claiming_full_abi(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stock = self.build(root, 'stock')
            helper = self.build(root, 'pen_gpu_power', 'helper')
            report = READER.verify(helper, stock, set(), 'helper')
            self.assertTrue(report['module_scaffold_matches'])
            self.assertFalse(report['full_driver_abi_accepted'])
            self.assertFalse(report['hardware_accepted'])

    def test_changed_layout_vermagic_and_nonempty_constructor_reject(self):
        for change in (dict(padding=16), dict(result=1), dict(version='5.10.160-pen-managed')):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp); stock = self.build(root, 'stock')
                helper = self.build(root, 'pen_gpu_power', 'helper', **change)
                with self.assertRaises(ValueError): READER.verify(helper, stock, set(), 'helper')

    def test_missing_exports_wrong_arch_and_role_do_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); stock = self.build(root, 'stock')
            no_api = self.build(root, 'pen_gpu_power')
            with self.assertRaises(ValueError): READER.verify(no_api, stock, set(), 'helper')
            host = self.build(root, 'host', target='x86_64-linux-gnu')
            with self.assertRaises(ValueError): READER.inspect(host)
            with self.assertRaises(ValueError): READER.verify(stock, stock, set(), 'unknown')

    def test_probe_requires_paired_helper_and_readonly_import_closure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); stock = self.build(root, 'stock')
            helper = self.build(root, 'pen_gpu_power', 'helper')
            probe = self.build(root, 'pen_gpu_probe', 'probe', extra_import='regulator_get_voltage')
            report = READER.verify(probe, stock, {'regulator_get_voltage'}, 'probe', helper)
            self.assertEqual(report['role'], 'probe')
            with self.assertRaises(ValueError): READER.verify(probe, stock, set(), 'probe', helper)
            with self.assertRaises(ValueError): READER.verify(probe, stock, set(), 'probe')
            for change in (dict(extra_import='regulator_enable'), dict(extra_import='clk_enable'),
                           dict(dependency='foreign'), dict(probe_version='readonly-1'),
                           dict(probe_version='readonly-2')):
                bad = self.build(root, 'pen_gpu_probe', 'probe', **change)
                with self.assertRaises(ValueError):
                    READER.verify(bad, stock, {'regulator_enable', 'clk_enable'}, 'probe', helper)

    def test_owner_calls_require_their_peer_exports_and_mutations_stay_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); stock = self.build(root, 'stock')
            helper = self.build(root, 'pen_gpu_power', 'helper')
            probe = self.build(root, 'pen_gpu_probe', 'probe', extra_import='pen_gpu_supply_get')
            with self.assertRaises(ValueError): READER.verify(probe, stock, set(), 'probe', helper)
            helper = self.build(root, 'pen_gpu_power', 'helper', owner_api=True)
            self.assertEqual(READER.verify(probe, stock, set(), 'probe', helper)['role'], 'probe')
            probe = self.build(root, 'pen_gpu_probe', 'probe', extra_import='pen_gpu_supply_enable')
            with self.assertRaises(ValueError):
                READER.verify(probe, stock, {'pen_gpu_supply_enable'}, 'probe', helper)

    def test_platform_metadata_layout_and_mutating_import_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);stock=self.build(root,'stock')
            platform=self.build(root,'pen_gpu_platform','platform')
            actual=READER.verify(platform,stock,set(),'platform')
            self.assertEqual(set(actual['platform_layout']),set(READER.PLATFORM_LAYOUT_FIELDS))
            self.assertFalse(actual['full_driver_abi_accepted'])
            old=self.build(root,'pen_gpu_platform','platform',platform_version='guarded-platform-1')
            with self.assertRaises(ValueError):READER.verify(old,stock,set(),'platform')
            bad=self.build(root,'pen_gpu_platform','platform',extra_import='of_update_property')
            with self.assertRaises(ValueError):READER.verify(bad,stock,{'of_update_property'},'platform')

    def test_current_platform_requires_release_lease_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);stock=self.build(root,'stock')
            platform=self.build(root,'pen_gpu_platform','platform',platform_version='guarded-platform-3')
            self.assertEqual(set(READER.verify(platform,stock,set(),'platform')['exports']),READER.PLATFORM_V3_API)
            current=self.build(root,'pen_gpu_platform','platform',platform_version='guarded-platform-4')
            self.assertEqual(set(READER.verify(current,stock,set(),'platform')['exports']),READER.PLATFORM_V3_API)
            wrong=self.build(root,'pen_gpu_platform','platform',platform_version='guarded-platform-5')
            with self.assertRaises(ValueError):READER.verify(wrong,stock,set(),'platform')

    def test_bootstrap_requires_paired_apis_and_rejects_gpu_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); stock=self.build(root,'stock')
            helper=self.build(root,'pen_gpu_power','helper',bootstrap_api=True)
            client=self.build(root,'pen_gpu_bootstrap','bootstrap')
            self.assertEqual(READER.verify(client,stock,set(),'bootstrap',helper)['role'],'bootstrap')
            bad=self.build(root,'pen_gpu_bootstrap','bootstrap',extra_import='pen_gpu_domain_activate')
            with self.assertRaises(ValueError):READER.verify(bad,stock,{'pen_gpu_domain_activate'},'bootstrap',helper)
            client=self.build(root,'pen_gpu_bootstrap','bootstrap')
            old=self.build(root,'pen_gpu_power','helper')
            with self.assertRaises(ValueError):READER.verify(client,stock,set(),'bootstrap',old)


if __name__ == '__main__':
    unittest.main()

# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the read-only correspondence checker, not ELF/ABI or hardware acceptance."""
import copy
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import verify_source_delivery as delivery
import package_source_delivery as pack


def tar_bytes(files):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode='w:gz') as archive:
        for name, data in files.items():
            item = tarfile.TarInfo(name)
            item.size = len(data)
            archive.addfile(item, io.BytesIO(data))
    return output.getvalue()


class SourceDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.index = copy.deepcopy(delivery.load_index(
            delivery.PROJECT / 'chromium/source-delivery/releases/1.1.3.json'))
        self.index_path = self.root / 'index.json'
        self.stock = self.root / 'stock.tar.gz'
        self.amr = self.root / 'fixture.amr'
        self.sources = {name: ('preferred source fixture: ' + name).encode()
                        for name in delivery.heap.SOURCE_NAMES}
        self.payload = {delivery.RUNTIME + 'gpu/modules/5.10.160/' + name: name.encode()
                        for name in delivery.ALL_MODULES}
        self.index['modules'] = {name: delivery.digest(name.encode()) for name in delivery.ALL_MODULES}
        self.manifest = dict(kind='stock-gpu-matching-source-kit-v2', target='g17-reset-refs',
                             diagnostic_only=False, upstream=self.index['kernel_upstream'],
                             module_hashes={name: self.index['modules'][name] for name in delivery.STOCK_MODULES})
        self.write_stock()
        data = tar_bytes(self.sources)
        self.index['allocator']['sha256'] = delivery.digest(data)
        self.payload[self.index['allocator']['source_path_in_amr']] = data
        self.receipt = dict(kernel_revision=self.index['kernel_upstream']['revision'],
                            binary_sha256=self.index['modules']['pen_system_heap.ko'],
                            kind='pen-cached-system-heap-compile-only', outcome='compiled-not-load-approved',
                            sources={delivery.heap.SOURCE_ROOT + name: delivery.digest(value)
                                     for name, value in self.sources.items()})
        self.license_patch = patch.object(delivery.heap, 'LICENSES', {'COPYING': delivery.digest(b'notice fixture')})
        self.license_patch.start()
        self.addCleanup(self.license_patch.stop)
        self.payload[delivery.RUNTIME + delivery.heap.LICENSE_ROOT + '/COPYING'] = b'notice fixture'
        self.write_receipt()

    def write_stock(self):
        data = json.dumps(self.manifest).encode()
        self.stock.write_bytes(tar_bytes({'SOURCE-MANIFEST.json': data}))
        self.index['stock_source'].update(sha256=delivery.heap.sha(self.stock),
                                         bytes=self.stock.stat().st_size,
                                         source_manifest_sha256=delivery.digest(data))

    def write_receipt(self):
        self.payload[delivery.RUNTIME + delivery.heap.LICENSE_ROOT + '/BUILD-RECEIPT.json'] = json.dumps(self.receipt).encode()
        self.write_amr()

    def write_amr(self):
        with zipfile.ZipFile(self.amr, 'w') as archive:
            for name, data in self.payload.items():
                archive.writestr(name, data)
        self.index['amr_sha256'] = delivery.heap.sha(self.amr)

    def test_index_and_both_artifacts(self):
        delivery.validate_v1(self.index)
        delivery.verify_stock_source(self.stock, self.index)
        delivery.verify_amr(self.amr, self.index)

    def test_v1_does_not_admit_reserialized_or_replaced_evidence(self):
        original = delivery.PROJECT / 'chromium/source-delivery/releases/1.1.3.json'
        for raw in (original.read_bytes() + b'\n', json.dumps(self.index).encode()):
            self.index_path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, 'Immutable 1.1.3'):
                delivery.load_index(self.index_path)

    def test_checked_in_index_preserves_published_bytes(self):
        delivery.load_index(delivery.PROJECT / 'chromium/source-delivery/releases/1.1.3.json')
        # This historical version's bytes must not follow later source-pin changes.
        self.assertEqual(delivery.heap.sha(delivery.PROJECT / 'chromium/source-delivery/releases/1.1.3.json'),
                         '1d5854ba593c738aa068018110814279261111cdb0c6bf8e27f1bf7670da472b')

    def test_new_bytes_cannot_claim_the_pre_extraction_inventory(self):
        published = delivery.load_index(delivery.PROJECT / 'chromium/source-delivery/releases/1.1.3.json')
        self.assertEqual(published['allocator']['sha256'], delivery.HEAP_113_SHA256)
        old_names = {name: self.sources[name] for name in delivery.HEAP_113_NAMES}
        with self.assertRaisesRegex(ValueError, 'Incomplete allocator preferred source'):
            delivery.heap_sources(tar_bytes(old_names))
        for name in ('pen_heap_buffer.h', 'pen_heap_alloc.h'):
            files = self.sources.copy()
            del files[name]
            with self.subTest(missing=name), self.assertRaisesRegex(ValueError, 'Incomplete allocator'):
                delivery.heap_sources(tar_bytes(files))

    def test_optional_current_comparison_uses_live_native_pins(self):
        import gpu_owner_inputs as gpu
        row = copy.deepcopy(self.index)
        row['modules'].update({name: value['sha256'] for name, value in gpu.pins().items()})
        row['stock_source'].update(sha256=gpu.source_pins()['archive_sha256'],
                                   source_manifest_sha256=gpu.source_pins()['manifest_sha256'])
        row['modules']['pen_system_heap.ko'] = delivery.heap.pins()['sha256']
        row['allocator']['sha256'] = delivery.digest(delivery.heap.source_archive())
        delivery.verify_current(row)
        row['modules']['pen_system_heap.ko'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'Current allocator pins'):
            delivery.verify_current(row)

    def test_duplicate_or_malformed_index(self):
        for data in ('[]', '{"schema":1,"schema":2}', json.dumps(dict(self.index, version='v1.2.3'))):
            self.index_path.write_text(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                delivery.load_index(self.index_path)

    def test_incomplete_or_expanded_module_scope(self):
        for name in ('bifrost_kbase.ko', 'extra.ko'):
            row = copy.deepcopy(self.index)
            if name in row['modules']:
                del row['modules'][name]
            else:
                row['modules'][name] = '0' * 64
            self.index_path.write_text(json.dumps(row))
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'kernel module'):
                delivery.load_index(self.index_path)

    def test_wrong_amr_or_source_archive_hash(self):
        self.amr.write_bytes(self.amr.read_bytes() + b'changed')
        with self.assertRaisesRegex(ValueError, 'AMR SHA256'):
            delivery.verify_amr(self.amr, self.index)
        self.stock.write_bytes(self.stock.read_bytes()[:-1] + b'x')
        with self.assertRaisesRegex(ValueError, 'archive SHA256'):
            delivery.verify_stock_source(self.stock, self.index)

    def test_missing_or_extra_amr_module(self):
        for name in ('bifrost_kbase.ko', 'extra.ko'):
            payload = self.payload.copy()
            key = delivery.RUNTIME + 'gpu/modules/5.10.160/' + name
            if key in self.payload:
                del self.payload[key]
            else:
                self.payload[key] = b'extra module'
            self.write_amr()
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'AMR kernel module'):
                delivery.verify_amr(self.amr, self.index)
            self.payload = payload

    def test_module_hash_is_independently_checked(self):
        self.payload[delivery.RUNTIME + 'gpu/modules/5.10.160/pen_gpu_power.ko'] = b'changed module'
        self.write_amr()
        with self.assertRaisesRegex(ValueError, 'Module SHA256'):
            delivery.verify_amr(self.amr, self.index)

    def test_diagnostic_or_wrong_kernel_source_rejected(self):
        for key, value in (('diagnostic_only', True), ('upstream', {}), ('module_hashes', {})):
            original = self.manifest.copy()
            self.manifest[key] = value
            self.write_stock()
            with self.subTest(key=key), self.assertRaises(ValueError):
                delivery.verify_stock_source(self.stock, self.index)
            self.manifest = original

    def test_allocator_receipt_source_and_binary_binding(self):
        for key in ('sources', 'binary_sha256', 'kernel_revision'):
            original = self.receipt.copy()
            self.receipt[key] = {} if key == 'sources' else '0' * 64
            self.write_receipt()
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'receipt'):
                delivery.verify_amr(self.amr, self.index)
            self.receipt = original

    def test_allocator_notice_is_not_optional(self):
        self.payload[delivery.RUNTIME + delivery.heap.LICENSE_ROOT + '/COPYING'] = b'changed notice'
        self.write_amr()
        with self.assertRaisesRegex(ValueError, 'GPL notice'):
            delivery.verify_amr(self.amr, self.index)

    def test_allocator_traversal_missing_or_duplicate_sources(self):
        for names in (dict(self.sources, **{'../escape': b'escape'}), {'Makefile': b'incomplete'}):
            with self.assertRaises(ValueError):
                delivery.heap_sources(tar_bytes(names))
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode='w:gz') as archive:
            for _ in range(2):
                item = tarfile.TarInfo('Makefile')
                archive.addfile(item)
        with self.assertRaisesRegex(ValueError, 'Invalid allocator source member'):
            delivery.heap_sources(output.getvalue())


class ModularSourceTests(unittest.TestCase):
    """Tiny independent AMR/stock/stage fixtures; no device or SDK."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.kit = self.root / 'source-kit'
        self.kit.mkdir()
        self.amr = self.root / 'fixture.amr'
        self.options = SimpleNamespace(amr=self.amr, package_receipt=None, stock_kit=self.kit,
            heap_inputs=self.root / 'heaps.json', output_dir=self.root / 'delivery',
            app_source=None, sbom=None, third_party_source=[], kernel419_source=None)
        self.payload = {}
        self.inputs = {}
        self.stages = {}
        mali = json.loads((delivery.PROJECT / 'licenses/mali/source.json').read_bytes())
        self.runtime = dict(gpu_kernel_policy=delivery.gpu.STOCK_POLICY, gpu_owner_protocol=delivery.gpu.PROTOCOL,
                            launcher_inputs=dict(mali_driver_profile=mali['profile']), helper_inputs={},
                            mali_driver_profile=mali['profile'], mali_redistribution=dict(source=mali),
                            distribution_variant='gpu-private', engine='pen_browser', launcher='native_supervisor',
                            release_accepted=False, platform=dict(available='cooperative'))

    def replace(self, owner, name, value):
        mock = patch.object(owner, name, value)
        mock.start()
        self.addCleanup(mock.stop)

    def stock(self):
        gpu = delivery.gpu
        self.replace(gpu, 'STOCK_SOURCE_FILES', ('chromium/driver-module/Kbuild',))
        modules = {}
        for name in delivery.STOCK_MODULES:
            self.payload[delivery.module_paths(False)[name]] = name.encode()
            modules[name] = dict(sha256=delivery.digest(name.encode()), note_sha256='1' * 64)
        self.replace(gpu, 'pins', lambda: modules)
        files = {'chromium/driver-module/Kbuild': (delivery.PROJECT / 'chromium/driver-module/Kbuild').read_bytes(),
                 'build-inputs/reference.symvers': b'symbols', 'config/original.config': b'510',
                 'reference.git/objects/pack/test.pack': b'test pack', 'notices/COPYING': b'notice'}
        manifest = dict(kind='stock-gpu-matching-source-kit-v2', target='g17-reset-refs', diagnostic_only=False,
                        module_hashes={k: v['sha256'] for k, v in modules.items()},
                        upstream=dict(revision=delivery.heap.KERNEL_REVISION, tree='2' * 40),
                        original_receipts=dict(link='3' * 64, helper='4' * 64),
                        payload={name: dict(kind='file', mode=0o644, sha256=delivery.digest(v), bytes=len(v))
                                 for name, v in files.items()})
        for name, data in files.items():
            path = self.kit / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for path in self.kit.rglob('*'):
            if path.is_dir():
                manifest['payload'][path.relative_to(self.kit).as_posix()] = dict(kind='directory', mode=0o755)
        raw = json.dumps(manifest).encode()
        (self.kit / 'SOURCE-MANIFEST.json').write_bytes(raw)
        self.payload[gpu.SOURCE_MANIFEST] = raw
        stock = self.root / delivery.STOCK_FILE
        with tarfile.open(stock, 'w:gz') as archive:
            for path in self.kit.iterdir():
                archive.add(path, arcname=path.name, filter=self.set_mode)
        pins = dict(manifest_sha256=delivery.digest(raw), archive_sha256=delivery.heap.sha(stock))
        self.replace(gpu, 'source_pins', lambda: pins)
        meta = dict(kind=gpu.STOCK_POLICY, source_delivery=dict(pins, path=gpu.SOURCE_MANIFEST), modules=modules,
                    receipts=manifest['original_receipts'], hardware_fault_paths_accepted=False,
                    public_release_accepted=False)
        self.runtime['stock_gpu_inputs'] = self.runtime['launcher_inputs']['stock_gpu_inputs'] = meta

    @staticmethod
    def set_mode(item):
        item.mode = 0o755 if item.isdir() else 0o644
        return item

    def allocator(self, profile):
        old = profile is delivery.legacy
        label = '419' if old else '510'
        build = self.root / label
        self.stages[label] = str(build)
        (build / 'module').mkdir(parents=True)
        (build / 'kernel-out').mkdir()
        name = Path(profile.MODULE)
        binary = name.name.encode()
        self.payload[profile.MODULE] = binary
        self.payload[profile.MARKER] = profile.MARKER_BYTES if old else b'native-experiment-v1\n'
        (build / 'module' / name.name).write_bytes(binary)
        (build / 'module' / ('.' + name.stem + '.o.cmd')).write_bytes(b'cmd')
        (build / 'kernel-out/.config').write_bytes(label.encode())
        self.replace(profile, 'CONFIG_SHA', delivery.digest(label.encode()))
        self.replace(profile, 'LICENSES', {'COPYING': delivery.digest(b'notice')})
        sources = {profile.SOURCE_ROOT + n: self.inputs[profile.SOURCE_ROOT + n] for n in profile.SOURCE_NAMES}
        compiled = {}
        for n in profile.SOURCE_NAMES:
            if n.endswith(('.h', '.c', 'Makefile')):
                dst = build / ('' if old and n in profile.SHARED_HEADERS else 'module') / Path(n).name
                dst.write_bytes((delivery.PROJECT / (profile.SOURCE_ROOT + n)).read_bytes())
                compiled[str(dst)] = delivery.heap.sha(dst)
        audit = dict(kind='pen-heap-independent-host-audit-v1', module=dict(sha256=delivery.digest(binary),
                     build_note_sha256='6' * 64, imports=['symbol'], exports=[]), export_inspection_sha256='8' * 64,
                     anchor_count=16, imports_verified=1, hardware_tested=False, module_loading_performed=False,
                     loading_allowed=False, public_release_accepted=False, changed_sections=[],
                     baseline_module_sha256=delivery.digest(binary),
                     legacy_abi=dict(matched_resident_layouts=list(range(12)), callback_hashes=list(range(17))),
                     tools={n: self.inputs['chromium/scripts/' + n] for n in delivery.heap.AUDIT_TOOLS})
        (build / 'kernel-abi.json').write_text(json.dumps(audit))
        pin = dict(sha256=delivery.digest(binary), note_sha256='6' * 64,
                   audit_sha256=delivery.heap.sha(build / 'kernel-abi.json'),
                   compatibility='arm64-5.10.160-cached-dmabuf-v1')
        record = dict(outcome='compiled-not-load-approved', loading_allowed=False, missing_exports=[],
                      kernel_abi_audit_sha256=pin['audit_sha256'], module_note_sha256=pin['note_sha256'],
                      command_record_sha256=delivery.digest(b'cmd'), generated_config_sha256=profile.CONFIG_SHA,
                      export_inspection_sha256=audit['export_inspection_sha256'],
                      builder_sha256=self.inputs['chromium/scripts/build_system_heap.py'])
        files = {'COPYING': b'notice', 'SOURCE.tar.gz': profile.source_archive()}
        if old:
            generated = build / 'kernel-out/include/generated'
            generated.mkdir(parents=True)
            for header in ('autoconf.h', 'utsrelease.h'):
                (generated / header).write_bytes(header.encode())
                compiled[str(generated / header)] = delivery.heap.sha(generated / header)
            compiled[str(build / 'kernel-out/.config')] = profile.CONFIG_SHA
            record.update(kind='cherry-legacy419-cached-heap-development', module_sha256=pin['sha256'],
                          common_builder_sha256=record['builder_sha256'], command_record='cmd',
                          builder_sha256=self.inputs['chromium/scripts/build_legacy_heap.py'],
                          source_revision=profile.KERNEL['revision'], source_url=profile.KERNEL['repository'],
                          source_archive_sha256=profile.KERNEL['snapshot_sha256'], source_input_sha256=compiled,
                          preferred_source_inventory=sources, reference_config_sha256=profile.CONFIG_SHA,
                          source_patch_sha256=sources[profile.SOURCE_ROOT + 'legacy419/source-abi.patch'],
                          normal_package_enabled=False, automatic_loading_enabled=False, firmware_written=False,
                          no_kernel_image_built=True, module_metadata_rewritten=False)
            files.update({'reference.config': b'419', 'KERNEL-SOURCE.json': profile.kernel_reference()})
            (build / 'reference.config').write_bytes(b'419')
            (build / 'COPYING').write_bytes(b'notice')
            key = 'gpu_system_heap_legacy419'
        else:
            record.update(kind='pen-cached-system-heap-compile-only', binary_sha256=pin['sha256'],
                          normal_package_allowed=False, sources=sources, kernel_revision=profile.KERNEL_REVISION,
                          original_config_sha256=profile.CONFIG_SHA, reference_symvers_sha256=delivery.digest(b'symbols'))
            key = 'gpu_system_heap_owner'
        files['BUILD-RECEIPT.json'] = json.dumps(record).encode()
        pin['receipt_sha256'] = delivery.digest(files['BUILD-RECEIPT.json'])
        (build / 'receipt.json').write_bytes(files['BUILD-RECEIPT.json'])
        self.replace(profile, 'pins', lambda project=None: pin)
        self.payload.update({profile.LICENSE_ROOT + '/' + n: v for n, v in files.items()})
        self.runtime[key] = self.runtime['launcher_inputs'][key] = profile.descriptor()

    def fixture(self, with_419=True):
        self.stock()
        profiles = [delivery.heap]
        if with_419:
            profiles.append(delivery.legacy)
            self.options.kernel419_source = self.root / delivery.KERNEL419_FILE
            self.options.kernel419_source.write_bytes(tar_bytes({'kernel/Makefile': b'test'}))
            self.replace(delivery.legacy, 'KERNEL', dict(delivery.legacy.KERNEL,
                         snapshot_sha256=delivery.heap.sha(self.options.kernel419_source)))
        names = delivery.control_names(profiles) | set(delivery.gpu.STOCK_SOURCE_FILES) | {'src/app.js'}
        self.inputs = {n: delivery.heap.sha(delivery.PROJECT / n) for n in names}
        for profile in profiles:
            self.allocator(profile)
        for key in ('helper_inputs', 'launcher_inputs'):
            self.runtime[key].update(self.inputs)
        self.options.heap_inputs.write_text(json.dumps(self.stages))
        self.write_amr()

    def write_amr(self):
        self.runtime['files'] = [dict(path=n, bytes=len(v), sha256=delivery.digest(v)) for n, v in self.payload.items()]
        runtime = json.dumps(self.runtime).encode()
        contract = json.dumps(dict(version='chromium-standalone-v3', runtime_manifest_sha256=delivery.digest(runtime),
                                   source_inputs=self.inputs)).encode()
        with zipfile.ZipFile(self.amr, 'w') as archive:
            archive.writestr('manifest.json', json.dumps(dict(appid=delivery.APP_ID, version='1.2.1')))
            archive.writestr(delivery.CONTRACT, contract)
            archive.writestr(delivery.RUNTIME + 'runtime-manifest.json', runtime)
            for n, v in self.payload.items():
                archive.writestr(delivery.RUNTIME + n, v)
        receipt = dict(appid=delivery.APP_ID, archive_sha256=delivery.heap.sha(self.amr), source_inputs=self.inputs,
                       runtime_manifest_sha256=delivery.digest(runtime), launch_contract_sha256=delivery.digest(contract),
                       diagnostics=False, diagnostic_capture=False)
        (self.root / 'package-receipt.json').write_text(json.dumps(receipt))

    def verify(self, index):
        inspected = delivery.inspect_amr(self.amr, check_current=False, expected_sha=index['amr_sha256'])
        delivery.verify_assets(self.options.output_dir, index, inspected)

    def test_four_module_package(self):
        self.fixture(False)
        result = pack.package(self.options)
        index = delivery.load_index(result['index'])
        self.assertEqual(set(result['modules_verified']), delivery.ALL_MODULES)
        self.assertFalse(result['kernel419_snapshot_verified'])
        self.assertFalse(result['app_source_inputs_verified'])
        self.assertNotIn('sbom', index)
        self.assertNotIn('third_party_sources', index)
        self.verify(index)
        with self.assertRaises(FileExistsError):
            pack.package(self.options)

    def test_five_modules_and_optional_assets(self):
        self.fixture()
        self.options.app_source = self.root / 'app.tar.gz'
        self.options.app_source.write_bytes(tar_bytes({'Pb/' + k: (delivery.PROJECT / k).read_bytes()
                                                       for k in self.inputs}))
        self.options.sbom = self.root / 'app.spdx.json'
        check = dict(algorithm='SHA256', checksumValue=delivery.heap.sha(self.amr))
        self.options.sbom.write_text(json.dumps(dict(spdxVersion='SPDX-2.3', packages=[dict(checksums=[check])])))
        extra = self.root / 'other.tar.gz'
        extra.write_bytes(tar_bytes({'source.c': b'fixture'}))
        self.options.third_party_source = [extra]
        result = pack.package(self.options)
        index = delivery.load_index(result['index'])
        self.assertEqual(len(result['modules_verified']), 5)
        self.assertTrue(result['kernel419_snapshot_verified'])
        self.assertTrue(result['app_source_inputs_verified'])
        self.assertTrue(result['sbom_amr_checksum_verified'])
        self.assertFalse(result['third_party_correspondence_verified'])
        self.verify(index)
        for key in ('kernel419_source', 'stock_source', 'module_controls', 'app_source', 'sbom'):
            path = self.options.output_dir / index[key]['file']
            raw = path.read_bytes()
            path.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'SHA256'):
                self.verify(index)
            path.write_bytes(raw)
        (self.options.output_dir / extra.name).unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify(index)

    def test_rehashed_index_does_not_override_evidence(self):
        self.fixture()
        index = delivery.load_index(pack.package(self.options)['index'])
        for key in ('path', 'sha256', 'bytes'):
            wrong = copy.deepcopy(index)
            wrong['modules'][delivery.LEGACY_MODULE][key] = '0' * 64
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'AMR evidence'):
                self.verify(wrong)
        for key in ('kernel419_source', 'module_controls'):
            path = self.options.output_dir / index[key]['file']
            raw = path.read_bytes()
            path.write_bytes(tar_bytes({'Makefile': b'unrelated'}))
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify(dict(index, **{key: pack.describe(path)}))
            path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            self.verify(dict(index, app_source=dict(index['module_controls'], file='../escape')))

    def test_misplaced_and_hidden_modules(self):
        self.fixture()
        for name in ('gpu/modules/5.10.160/pen_system_heap419.ko', 'extra.ko.xz', 'EXTRA.KO', '../escape'):
            self.payload[name] = b'extra module'
            self.write_amr()
            with self.subTest(name=name), self.assertRaises(ValueError):
                delivery.inspect_amr(self.amr, check_current=False)
            del self.payload[name]
        del self.payload[delivery.legacy.MODULE]
        self.write_amr()
        with self.assertRaisesRegex(ValueError, 'Orphan'):
            delivery.inspect_amr(self.amr, check_current=False)

    def test_419_receipt_and_source_checks_survive_rehashed_runtime(self):
        self.fixture()
        meta = self.runtime['gpu_system_heap_legacy419']
        key = delivery.legacy.LICENSE_ROOT + '/BUILD-RECEIPT.json'
        receipt = json.loads(self.payload[key])
        for field in ('module_sha256', 'source_revision', 'source_archive_sha256', 'source_patch_sha256',
                      'common_builder_sha256', 'builder_sha256', 'reference_config_sha256',
                      'generated_config_sha256', 'preferred_source_inventory', 'command_record_sha256'):
            self.payload[key] = json.dumps(dict(receipt, **{field: '0' * 64})).encode()
            meta['files'][key] = delivery.digest(self.payload[key])
            self.write_amr()
            with self.subTest(field=field), self.assertRaises(ValueError):
                delivery.inspect_amr(self.amr, check_current=False)
        self.payload[key] = json.dumps(receipt).encode()
        meta['files'][key] = delivery.digest(self.payload[key])
        for file in ('COPYING', 'reference.config', 'KERNEL-SOURCE.json', 'SOURCE.tar.gz'):
            key = delivery.legacy.LICENSE_ROOT + '/' + file
            original = self.payload[key]
            self.payload[key] = tar_bytes({'Makefile': b'incomplete'})
            meta['files'][key] = delivery.digest(self.payload[key])
            self.write_amr()
            with self.subTest(file=file), self.assertRaises(ValueError):
                delivery.inspect_amr(self.amr, check_current=False)
            self.payload[key] = original
            meta['files'][key] = delivery.digest(original)

    def test_unpaired_inputs_and_failed_packaging_leave_no_output(self):
        self.fixture()
        snapshot = self.options.kernel419_source
        self.options.kernel419_source = None
        with self.assertRaisesRegex(ValueError, 'kernel419-source'):
            pack.package(self.options)
        self.options.kernel419_source = snapshot
        self.options.sbom = self.root / 'other.spdx.json'
        self.options.sbom.write_text('{"spdxVersion":"SPDX-2.3","packages":[]}')
        with self.assertRaisesRegex(ValueError, 'AMR SHA256'):
            pack.package(self.options)
        self.assertFalse(self.options.output_dir.exists())
        self.options.sbom = None
        for rel in ('module/' + delivery.LEGACY_MODULE, 'kernel-out/include/generated/autoconf.h',
                    'kernel-abi.json', 'pen_heap_buffer.h', 'receipt.json'):
            path = Path(self.stages['419']) / rel
            original = path.read_bytes()
            path.write_bytes(b'wrong')
            with self.subTest(rel=rel), self.assertRaises(ValueError):
                pack.package(self.options)
            path.write_bytes(original)
        self.amr.write_bytes(self.amr.read_bytes() + b'x')
        with self.assertRaisesRegex(ValueError, 'AMR SHA256'):
            pack.package(self.options)

    def test_app_source_must_match_every_bound_input(self):
        path = self.root / 'src.tar.gz'
        expected = {'src/app.js': delivery.digest(b'js'), 'LICENSE': delivery.digest(b'license')}
        for files in ({'src/app.js': b'js'}, {'src/app.js': b'js', 'LICENSE': b'stale'},
                      {'Pb/src/app.js': b'js', 'LICENSE': b'license'},
                      {'src/app.js': b'js', 'LICENSE': b'license', '../outside': b'other'}):
            path.write_bytes(tar_bytes(files))
            with self.subTest(files=files), self.assertRaises(ValueError):
                delivery.verify_source_tar(path, expected, exact=False)

    def test_stock_payload_checked_even_with_new_outer_digest(self):
        self.fixture()
        facts, _, _, payload = delivery.inspect_amr(self.amr, check_current=False)
        stock = self.root / delivery.STOCK_FILE
        raw = (self.kit / 'SOURCE-MANIFEST.json').read_bytes()
        stock.write_bytes(tar_bytes({'SOURCE-MANIFEST.json': raw}))
        facts['stock_source'].update(pack.describe(stock))
        with self.assertRaisesRegex(ValueError, 'Incomplete stock archive'):
            delivery.verify_stock_source(stock, facts, payload=payload)
        stock.write_bytes(tar_bytes({'SOURCE-MANIFEST.json': raw, 'config/original.config': b'bad'}))
        facts['stock_source'].update(pack.describe(stock))
        with self.assertRaisesRegex(ValueError, 'Stock payload SHA256'):
            delivery.verify_stock_source(stock, facts, payload=payload)


if __name__ == '__main__':
    unittest.main()

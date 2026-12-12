"""Exercise the read-only correspondence checker, not ELF/ABI or hardware acceptance."""
import copy
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import verify_source_delivery as delivery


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
        self.index_path.write_text(json.dumps(self.index))
        self.assertEqual(delivery.load_index(self.index_path), self.index)
        delivery.verify_stock_source(self.stock, self.index)
        delivery.verify_amr(self.amr, self.index)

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


if __name__ == '__main__':
    unittest.main()

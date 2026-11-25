"""Exercise native allocator assembly/admission; never load a kernel module."""
import copy
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tarfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium'))
import system_heap_inputs as policy
import gpu_owner_inputs as gpu
REAL_PINS=policy.pins


def digest(data):return hashlib.sha256(data).hexdigest()


class AdmissionTests(unittest.TestCase):
    def test_allocator_matrix_requires_every_stock_target_and_exact_boot(self):
        runtime=self.root/'chromium/runtime';runtime.mkdir(parents=True)
        heap=(PROJECT/'chromium/runtime/pen-system-heap-profile.h').read_text()
        stock=(PROJECT/'chromium/runtime/pen-gpu-stock-profile.h').read_text()
        header=runtime/'pen-system-heap-profile.h';header.write_text(heap)
        (runtime/'pen-gpu-stock-profile.h').write_text(stock)
        expected=REAL_PINS(self.root)['targets']
        self.assertEqual({row['board'] for row in expected},
            {'rockchip,rk3562-orange-v10','rockchip,rk3562-y02-v10'})
        orange=next(line for line in heap.splitlines(True) if '{"rockchip,rk3562-orange-v10"' in line)
        for text in (heap.replace(orange,''),heap.replace(orange,orange+orange),
                     heap.replace('rockchip,rk3562-orange-v10','rockchip,rk3562-unknown-v10'),
                     heap.replace(expected[0]['boot_sha256'],'0'*64)):
            header.write_text(text)
            with self.assertRaises(ValueError):REAL_PINS(self.root)
        # A future board must explicitly choose system-only instead of being
        # silently omitted; its owned allocator remains disabled.
        header.write_text(heap.replace(orange,orange.replace(',true}',',false}')))
        self.assertFalse(REAL_PINS(self.root)['targets'][0]['owned_allocator'])
        new_boot='ab'*32
        header.write_text(heap.replace(orange,orange+orange.replace(expected[0]['boot_sha256'],new_boot)))
        with self.assertRaises(ValueError):REAL_PINS(self.root)
        stock_line=next(line for line in stock.splitlines(True) if '{"rockchip,rk3562-orange-v10"' in line)
        (runtime/'pen-gpu-stock-profile.h').write_text(
            stock.replace(stock_line,stock_line+stock_line.replace(expected[0]['boot_sha256'],new_boot)))
        self.assertIn(dict(board=expected[0]['board'],boot_sha256=new_boot,owned_allocator=True),
                      REAL_PINS(self.root)['targets'])

    def test_real_allocator_gate_rejects_cross_board_boots_and_unknown_devices(self):
        rows=REAL_PINS()['targets']
        cc=self.root/'targets.cc'
        cc.write_text('#include "pen-system-heap-profile.h"\n#include <cassert>\nint main(){\n'+
            ''.join('assert('+('' if r['owned_allocator'] else '!')+
                'pen::gpu::SystemHeapTargetAllowed("'+r['board']+'","'+r['boot_sha256']+'"));\n'
                'assert(!pen::gpu::SystemHeapTargetAllowed("'+r['board']+'","'+('0'*64)+'"));\n'
                for r in rows)+
            'assert(!pen::gpu::SystemHeapTargetAllowed("unknown","'+rows[0]['boot_sha256']+'"));\n'+
            'assert(!pen::gpu::SystemHeapTargetAllowed("'+rows[0]['board']+'","'+rows[1]['boot_sha256']+'"));\n}\n')
        binary=self.root/'targets'
        subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(PROJECT/'chromium/runtime'),
            str(cc),'-o',str(binary)],check=True,timeout=30)
        subprocess.run([str(binary)],check=True,timeout=5)

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='pen-heap-policy-')
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        # Synthetic payload pins are local to this host test. Production pins,
        # source/receipt files and previously sealed artifacts are never edited.
        pin=policy.pins()
        self.payload={policy.MODULE:b'host fixture; not a loadable kernel module',
            policy.MARKER:b'native-experiment-v1\n',
            policy.LICENSE_ROOT+'/BUILD-RECEIPT.json':b'host fixture receipt\n',
            policy.SOURCE_ARCHIVE:policy.source_archive(),
            policy.LICENSE_ROOT+'/COPYING':b'host fixture copying\n',
            policy.LICENSE_ROOT+'/GPL-2.0':b'host fixture license\n'}
        pin.update(sha256=digest(self.payload[policy.MODULE]),
            receipt_sha256=digest(self.payload[policy.LICENSE_ROOT+'/BUILD-RECEIPT.json']))
        self.enterContext(patch.object(policy,'pins',return_value=pin))
        self.enterContext(patch.object(policy,'LICENSES',{'COPYING':digest(self.payload[policy.LICENSE_ROOT+'/COPYING']),
            'LICENSES/preferred/GPL-2.0':digest(self.payload[policy.LICENSE_ROOT+'/GPL-2.0'])}))
        meta=policy.descriptor()
        self.manifest=dict(gpu_system_heap_owner=meta,mali_driver_experiment='g29p1-gles-browser-experiment-v1',
            distribution_variant='gpu-private',engine='pen_browser',platform=dict(available='cooperative'),
            launcher='native_supervisor',gpu_kernel_policy=gpu.STOCK_POLICY,gpu_owner_protocol=gpu.PROTOCOL,
            release_accepted=False,helper_inputs=copy.deepcopy(meta['sources']),
            launcher_inputs=dict(meta['sources'],gpu_system_heap_owner=copy.deepcopy(meta)),
            files=[dict(path=name,sha256=digest(data),bytes=len(data)) for name,data in self.payload.items()])
        for name,data in self.payload.items():
            path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data);path.chmod(0o644)

    def test_runtime_and_manifest_bind_all_payload_and_current_sources(self):
        self.assertTrue(policy.verify_manifest(self.manifest))
        self.assertEqual(policy.verify_runtime(self.root,self.manifest),{policy.MODULE})
        for mutate in (
            lambda m:m.update(distribution_variant='cpu-clean'),lambda m:m.update(engine='content_shell'),
            lambda m:m.update(platform=dict(available='exclusive')),lambda m:m.update(launcher='diagnostic_shell'),
            lambda m:m.update(gpu_kernel_policy='existing-device-only'),lambda m:m.update(gpu_owner_protocol=None),
            lambda m:m.update(mali_driver_experiment=None),lambda m:m.update(release_accepted=True),
            lambda m:m.update(diagnostic_gpu_owner={'enabled':True}),lambda m:m.update(browser_pm_diagnostic='enabled'),
            lambda m:m.update(generated_code_cache_trial='profile-v1'),
            lambda m:m['gpu_system_heap_owner'].update(normal_package_allowed=False),
            lambda m:m['gpu_system_heap_owner']['target'].update(board='unknown'),
            lambda m:m['gpu_system_heap_owner']['target']['boards'].pop(),
            lambda m:m['gpu_system_heap_owner']['target']['boards'][0].update(owned_allocator=False),
            lambda m:m['gpu_system_heap_owner']['sources'].pop('chromium/runtime/pen-gpu-owner.cc'),
            lambda m:m['launcher_inputs'].pop('gpu_system_heap_owner'),
            lambda m:m['helper_inputs'].clear(),lambda m:m['launcher_inputs'].clear(),
            lambda m:m['files'].pop(),lambda m:m['files'].append(copy.deepcopy(m['files'][0])),
            lambda m:m['files'][0].update(bytes=True),lambda m:m['files'][0].update(sha256='0'*64)):
            changed=copy.deepcopy(self.manifest);mutate(changed)
            with self.subTest(mutation=mutate),self.assertRaises(ValueError):policy.verify_manifest(changed)

    def test_changed_linked_writable_missing_or_unlisted_payload_is_rejected(self):
        for name,data in self.payload.items():
            path=self.root/name
            for mode in ('changed','linked','writable','missing'):
                with self.subTest(name=name,mode=mode):
                    saved=self.root/'saved';path.rename(saved)
                    try:
                        if mode=='changed':path.write_bytes(data+b'changed')
                        elif mode=='linked':path.symlink_to(saved)
                        elif mode=='writable':path.write_bytes(data);path.chmod(0o666)
                        with self.assertRaises((ValueError,FileNotFoundError)):
                            policy.verify_runtime(self.root,self.manifest)
                    finally:
                        if path.exists() or path.is_symlink():path.unlink()
                        saved.rename(path)
        extra=self.root/policy.LICENSE_ROOT/'unlisted';extra.write_text('unlisted')
        with self.assertRaisesRegex(ValueError,'unexpected'):policy.verify_runtime(self.root,self.manifest)
        changed=copy.deepcopy(self.manifest);changed['files'].append(dict(path=policy.LICENSE_ROOT+'/unlisted',sha256='0'*64,bytes=1))
        with self.assertRaisesRegex(ValueError,'unexpected'):policy.verify_manifest(changed)

    def test_unmarked_or_ordinary_payload_cannot_bypass_owner_or_helper_gate(self):
        self.assertFalse(policy.verify_manifest({}))
        with tempfile.TemporaryDirectory() as empty:self.assertEqual(policy.verify_runtime(empty,{}),set())
        with self.assertRaisesRegex(ValueError,'unmarked'):policy.verify_runtime(self.root,{})
        for name in self.payload:
            with self.subTest(name=name),self.assertRaisesRegex(ValueError,'unmarked'):
                policy.verify_manifest(dict(files=[dict(path=name)]))
        changed=copy.deepcopy(self.manifest);changed.pop('gpu_system_heap_owner')
        with self.assertRaises(ValueError):policy.verify_manifest(changed)
        for verifier in (gpu.verify_runtime,gpu.verify_diagnostic_runtime):
            with self.subTest(verifier=verifier),self.assertRaises(ValueError):
                verifier(self.root,dict(self.manifest,diagnostic_gpu_owner={'enabled':True}))

    def test_single_extra_module_is_allowed_only_after_full_allocator_validation(self):
        # Exercise the real stock module inventory branch with fixture GPU pins.
        module=self.root/'gpu/modules/5.10.160/bifrost_kbase.ko';module.write_bytes(b'fixture gpu');module.chmod(0o644)
        worker=self.root/'libexec/pen-gpu-owner';worker.parent.mkdir();worker.write_bytes(b'fixture worker');worker.chmod(0o755)
        (self.root/'gpu-owner-protocol').write_text('native-v1\n')
        (self.root/'gpu-kernel-policy').write_text(gpu.STOCK_POLICY+'\n')
        for name in ('gpu-owner-protocol','gpu-kernel-policy'):(self.root/name).chmod(0o644)
        spec={'bifrost_kbase.ko':dict(sha256=digest(b'fixture gpu'),note_sha256='0'*64)}
        manifest=copy.deepcopy(self.manifest)
        manifest['stock_gpu_inputs']=dict(kind=gpu.STOCK_POLICY,modules=spec,
            hardware_fault_paths_accepted=False,public_release_accepted=False,source_delivery={'host':'fixture'})
        with patch.object(gpu,'pins',return_value=spec),patch.object(gpu,'verify_source_binding') as source:
            gpu.verify_runtime(self.root,manifest);source.assert_called_once()
            stray=module.with_name('unreviewed.ko');stray.write_bytes(b'unknown')
            with self.assertRaisesRegex(AssertionError,'Unexpected stock GPU module'):gpu.verify_runtime(self.root,manifest)
            stray.unlink()
            changed=copy.deepcopy(manifest);changed['gpu_system_heap_owner']['files'][policy.MODULE]='0'*64
            with self.assertRaises(ValueError):gpu.verify_runtime(self.root,changed)

    def test_assembly_is_explicit_and_never_an_ordinary_or_mixed_experiment(self):
        values=dict(native_system_heap=self.root,mali_experiment=True,variant='gpu-private',engine='pen_browser',
            platform='cooperative',stock_gpu_link=self.root,stock_gpu_helper=self.root,stock_gpu_source=self.root,
            diagnostic_gpu_owner=None,browser_pm_diagnostic=None)
        policy.verify_assembly(SimpleNamespace(**values))
        policy.verify_assembly(SimpleNamespace(**dict(values,mali_experiment=False)))
        policy.verify_assembly(SimpleNamespace(native_system_heap=None))
        for key,value in (('variant','cpu-clean'),('engine','content_shell'),
            ('platform','exclusive'),('stock_gpu_link',None),('stock_gpu_helper',None),('stock_gpu_source',None),
            ('diagnostic_gpu_owner',self.root),('browser_pm_diagnostic',self.root)):
            with self.subTest(key=key),self.assertRaises(ValueError):
                policy.verify_assembly(SimpleNamespace(**dict(values,**{key:value})))

    def test_default_g29_allows_normal_development_but_not_legacy_or_forged_profile(self):
        import mali_inputs
        pin=json.loads((PROJECT/'licenses/mali/source.json').read_bytes())
        changed=copy.deepcopy(self.manifest)
        changed.pop('mali_driver_experiment')
        changed.update(mali_driver_profile=mali_inputs.PROFILE,mali_redistribution=dict(source=pin))
        changed['launcher_inputs']['mali_driver_profile']=mali_inputs.PROFILE
        self.assertTrue(policy.verify_manifest(changed))
        self.assertTrue(changed['gpu_system_heap_owner']['normal_package_allowed'])
        self.assertFalse(changed['gpu_system_heap_owner']['public_release_accepted'])
        for mutate in (
            lambda m:m.update(mali_driver_experiment='g29p1-gles-browser-experiment-v1'),
            lambda m:m.update(mali_driver_profile='g13p0'),
            lambda m:m.update(mali_redistribution=None),
            lambda m:m['launcher_inputs'].pop('mali_driver_profile'),
            lambda m:m['mali_redistribution']['source'].update(sha256='0'*64)):
            bad=copy.deepcopy(changed);mutate(bad)
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):policy.verify_manifest(bad)

    def test_source_archive_is_reproducible_and_preserves_original_names_and_bytes(self):
        data=policy.source_archive();self.assertEqual(data,policy.source_archive())
        with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as archive:
            self.assertEqual(archive.getnames(),list(policy.SOURCE_NAMES))
            for entry in archive:
                self.assertTrue(entry.isfile());self.assertEqual(entry.mode,0o644)
                self.assertEqual((entry.uid,entry.gid,entry.mtime),(0,0,0))
                original=(PROJECT/(policy.SOURCE_ROOT+entry.name)).read_bytes()
                self.assertEqual(archive.extractfile(entry).read(),original)
                self.assertEqual(self.manifest['gpu_system_heap_owner']['source_files'][entry.name],digest(original))

    def test_production_native_session_predicate_rejects_conflicts_under_sanitizers(self):
        header=PROJECT/'chromium/runtime/pen-system-heap-profile.h'
        source='#include "'+str(header)+'"\n#include <iostream>\nint main() {\n'+'''
  bool marked,native,mali,stock,diagnostic,conflict,development;unsigned long long timeout;
  while(std::cin>>marked>>native>>mali>>stock>>diagnostic>>timeout>>conflict>>development)
    std::cout<<pen::gpu::SystemHeapSessionAllowed(marked,native,mali,stock,diagnostic,timeout,conflict,development)<<'\\n';
}
'''
        cc=self.root/'gate.cc';cc.write_text(source);binary=self.root/'gate'
        subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
            '-fno-pie','-no-pie',str(cc),'-o',str(binary)],check=True,timeout=30)
        rows=[];expected=[]
        for flags,timeout,conflict,development in itertools.product(itertools.product((False,True),repeat=5),
                (0,14,15,300,900,901), (False,True), (False,True)):
            marked,native,mali,stock,diagnostic=flags
            rows.append(' '.join(str(int(v)) for v in (*flags,timeout,conflict,development)))
            expected.append(str(int(not marked or (native and stock and not conflict and
                ((development and not mali) or
                 (not development and mali and diagnostic and 15<=timeout<=900))))))
        result=subprocess.run([str(binary)],input='\n'.join(rows)+'\n',capture_output=True,text=True,
            check=True,timeout=10,env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
        self.assertEqual(result.stdout.splitlines(),expected)


@unittest.skipUnless(os.environ.get('PEN_SYSTEM_HEAP_BUILD'),'Provide the reviewed compile-only heap build explicitly')
class ReviewedInputs(unittest.TestCase):
    def test_real_receipt_elf_source_delivery_and_staged_runtime(self):
        build=Path(os.environ['PEN_SYSTEM_HEAP_BUILD'])
        receipt=(build/'receipt.json').read_bytes();module=(build/'module/pen_system_heap.ko').read_bytes()
        inputs=policy.candidate(build)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);policy.stage(root,inputs);meta=inputs['descriptor']
            manifest=dict(gpu_system_heap_owner=meta,mali_driver_experiment='g29p1-gles-browser-experiment-v1',
                distribution_variant='gpu-private',engine='pen_browser',platform=dict(available='cooperative'),
                launcher='native_supervisor',gpu_kernel_policy=gpu.STOCK_POLICY,gpu_owner_protocol=gpu.PROTOCOL,
                release_accepted=False,helper_inputs=meta['sources'],launcher_inputs=dict(meta['sources'],gpu_system_heap_owner=meta),
                files=[dict(path=n,sha256=d,bytes=(root/n).stat().st_size) for n,d in meta['files'].items()])
            self.assertEqual(policy.verify_runtime(root,manifest),{policy.MODULE})
            self.assertEqual(len(meta['files']),6)
            with self.assertRaisesRegex(ValueError,'existing'):policy.stage(root,inputs)
        self.assertEqual((build/'receipt.json').read_bytes(),receipt)
        self.assertEqual((build/'module/pen_system_heap.ko').read_bytes(),module)

    def test_modified_or_linked_reviewed_inputs_are_not_resealed(self):
        build=Path(os.environ['PEN_SYSTEM_HEAP_BUILD'])
        original={name:(build/name).read_bytes() for name in ('receipt.json','module/pen_system_heap.ko')}
        for changed in original:
            for linked in (False,True):
                with self.subTest(path=changed,linked=linked),tempfile.TemporaryDirectory() as directory:
                    root=Path(directory)
                    for name,data in original.items():
                        path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
                        if name==changed and linked:path.symlink_to(build/name)
                        else:path.write_bytes(data+(b'changed' if name==changed else b''))
                    with self.assertRaises(ValueError):policy.candidate(root)
        for name,data in original.items():self.assertEqual((build/name).read_bytes(),data)


if __name__=='__main__':unittest.main()

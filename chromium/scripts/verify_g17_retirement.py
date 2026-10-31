#!/usr/bin/env python3
"""Pinned GCC/JM retirement proof shared by stock linking and negative tests.

This is compile evidence, never ABI, loading, hardware or public approval.
"""
import hashlib
import json
from pathlib import Path
import struct
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
import verify_g17_mmio_object as VERIFIER
OBJECT = Path("module/drivers/gpu/arm/bifrost/bifrost_kbase.o")
HELPER = Path("module/pen-gpu-supply/pen_gpu_power.ko")


def verify_devfreq_helper(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('Helper hash mismatch')
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        if elf['e_machine'] != 'EM_AARCH64' or elf['e_type'] != 'ET_REL':
            raise ValueError('Actual AArch64 module required')
        symbols = elf.get_section_by_name('.symtab')

        def method(name):
            rows = [r for r in symbols.get_symbol_by_name(name) or []
                    if r['st_info']['type'] == 'STT_FUNC' and isinstance(r['st_shndx'], int)]
            if len(rows) != 1:
                raise ValueError('Missing actual helper function: ' + name)
            return rows[0]

        def rels(row):
            found = []
            for section in elf.iter_sections():
                if not isinstance(section, RelocationSection) or section['sh_info'] != row['st_shndx']:
                    continue
                table = elf.get_section(section['sh_link'])
                for index, rel in enumerate(section.iter_relocations()):
                    if row['st_value'] <= rel['r_offset'] < row['st_value'] + row['st_size']:
                        found.append(dict(offset=rel['r_offset'] - row['st_value'], kind=rel['r_info_type'],
                            symbol=table.get_symbol(rel['r_info_sym']).name, addend=rel['r_addend'],
                            file_offset=section['sh_offset'] + index * section['sh_entsize']))
            return found

        row = method('pen_gpu_devfreq_core_exit')
        data = elf.get_section(row['st_shndx']).data()[row['st_value']:row['st_value'] + row['st_size']]
        words = struct.unpack('<' + 'I' * (len(data) // 4), data)
        expected_words = (0xd503245f, 0xa9bf7bfd, 0x910003fd, 0x94000000, 0xa8c17bfd,
                          0xb4000080, 0x90000001, 0x91000021, 0x14000000, 0xd65f03c0)
        if words != expected_words:
            raise ValueError('Exact ARM64 core-LR restore and tail transfer missing')
        actual = rels(row)
        expected_relocations = [(12, 283, 'pen_gpu_devfreq_prepare_core_exit', 0),
            (24, 275, 'pen_gpu_devfreq_core_exit_rcu', 0),
            (28, 277, 'pen_gpu_devfreq_core_exit_rcu', 0), (32, 282, 'call_rcu', 0)]
        if sorted((r['offset'], r['kind'], r['symbol'], r['addend']) for r in actual) != expected_relocations:
            raise ValueError('Wrong release callback/branch relocations')
        term = method('pen_gpu_devfreq_term')
        term_rels = rels(term)
        calls = {name: [r for r in term_rels if r['symbol'] == name and r['kind'] == 283]
                 for name in ('rcu_barrier', 'destroy_workqueue')}
        if any(len(v) != 1 for v in calls.values()) or calls['rcu_barrier'][0]['offset'] >= calls['destroy_workqueue'][0]['offset']:
            raise ValueError('Exit must join RCU then retirement work')
        term_data = elf.get_section(term['st_shndx']).data()
        for r in (calls['rcu_barrier'][0], calls['destroy_workqueue'][0]):
            if struct.unpack_from('<I', term_data, term['st_value'] + r['offset'])[0] != 0x94000000:
                raise ValueError('Exit lifecycle relocation is not a call')
        for name in ('pen_gpu_devfreq_core_exit_rcu', 'pen_gpu_devfreq_prepare_core_exit'):
            if any(r['symbol'] in ('put_device', 'module_put', 'kfree') and r['kind'] in (282, 283)
                   for r in rels(method(name))):
                raise ValueError('Core callback cannot free or return helper/parent directly')
        hooks = {}
        for caller, callee in (('init_module', 'pen_gpu_devfreq_init'),
                               ('cleanup_module', 'pen_gpu_devfreq_term')):
            hook = method(caller)
            edges = [r for r in rels(hook) if r['symbol'] == callee and r['kind'] in (282, 283)]
            if len(edges) != 1:
                raise ValueError('Root lifecycle hook missing: ' + caller)
            at = elf.get_section(hook['st_shndx'])['sh_offset'] + hook['st_value'] + edges[0]['offset']
            word = struct.unpack_from('<I', raw, at)[0]
            if word != (0x14000000 if edges[0]['kind'] == 282 else 0x94000000):
                raise ValueError('Root lifecycle relocation is not a branch: ' + caller)
            hooks[caller] = dict(file_offset=at, callee=callee)
        return dict(trampoline_words=list(words), relocations=actual,
                    trampoline_file_offset=elf.get_section(row['st_shndx'])['sh_offset'] + row['st_value'],
                    term_file_offset=elf.get_section(term['st_shndx'])['sh_offset'] + term['st_value'],
                    lifecycle_calls=calls, root_hooks=hooks, tail_transfer_verified=True,
                    full_c_lifetime_requires_source_tests=True, hardware_accepted=False)


def inspect(path, specifications):
    regions = {}
    with path.open('rb') as handle:
        elf = ELFFile(handle); symbols = elf.get_section_by_name('.symtab')
        if elf['e_machine'] != 'EM_AARCH64' or elf['e_type'] != 'ET_REL':
            raise ValueError('Requires actual ARM64 relocatable code')
        for name, caller, words, edges in specifications:
            rows = [r for r in symbols.get_symbol_by_name(caller) or []
                    if r['st_info']['type'] == 'STT_FUNC' and isinstance(r['st_shndx'], int)]
            if len(rows) != 1: raise ValueError('Missing actual ref function: ' + caller)
            row = rows[0]; section = elf.get_section(row['st_shndx']); data = section.data()
            found = [at for at in range(row['st_value'], row['st_value'] + row['st_size'] - len(words)*4 + 1, 4)
                     if all(w is None or struct.unpack_from('<I',data,at+4*i)[0]==w for i,w in enumerate(words))]
            if len(found) != 1: raise ValueError('Pinned reference sequence changed: ' + name)
            at = found[0]
            for index, callee in edges:
                call = at + 4*index; word = struct.unpack_from('<I',data,call)[0]
                if word & 0xfc000000 != 0x94000000:
                    raise ValueError('Reference call is not BL: ' + name)
                relocations = []
                for rels in elf.iter_sections():
                    if not isinstance(rels,RelocationSection) or rels['sh_info']!=row['st_shndx']: continue
                    table = elf.get_section(rels['sh_link'])
                    relocations += [table.get_symbol(r['r_info_sym']).name for r in rels.iter_relocations()
                                    if r['r_offset']==call and r['r_info_type']==283]
                if relocations:
                    if relocations != [callee]: raise ValueError('Wrong reference callee: ' + name)
                else:
                    relative = word & 0x3ffffff
                    if relative & (1<<25): relative -= 1<<26
                    if not any(r['st_shndx']==row['st_shndx'] and r['st_value']==call+4*relative
                               for r in symbols.get_symbol_by_name(callee) or []):
                        raise ValueError('Wrong static reference callee: ' + name)
            regions[name] = dict(file_offset=section['sh_offset']+at,
                words=[struct.unpack_from('<I',data,at+4*i)[0] for i in range(len(words))])
    return regions


MALI_SPECS = (
    ('worker-closed-error','kbase_devfreq_suspend_resume_worker',
     (0xf9401aa2,0xaa0003f4,0x9240bc42,0x9258dc42,0xb4000122),()),
    ('worker-pm','kbase_devfreq_suspend_resume_worker',
     (0x928482e1,0x8b010260,0x94000000,0x35fffea0),((2,'pen_mali_pm_job_error'),)),
    ('suspend-owner','kbase_devfreq_suspend_resume_worker',
     (0x710006ff,0x52000060,0x1a9f17f8,0x6a000318,0x54000160,0xf8580260,0x94000000),((6,'devfreq_suspend_device'),)),
    ('resume-owned-only','kbase_devfreq_suspend_resume_worker',
     (0x7100007f,0x7a421ae0,0x54fffc21,0xf8580260,0x94000000,0x17fffff3),((4,'devfreq_resume_device'),)),
    ('publish-count-before-error','kbase_devfreq_suspend_resume_worker',
     (0x2a0003f4,0xaa1603e0,None,0x3900d2b8,0xaa0003e1,0x35000134,0xb9002eb7,0x14000008),
     ((2,'__raw_spin_lock_irqsave'),)),
    ('latch-error','kbase_devfreq_suspend_resume_worker',(0xb90032b4,),()),
    ('enqueue-seal','kbase_devfreq_enqueue_work',
     (0x91400a60,0x39511400,0x35000180,0xb9644260,0x35000140,0xaa1303e0,0x94000000,0x350000e0),
     ((6,'pen_mali_pm_job_error'),)),
    ('close-before-null','kbase_devfreq_work_term',
     (0x91400a61,0x52800022,0xf9520a63,0x39111422,0xaa0003e1,0xf9120a7f),()),
    ('owned-put-ack','kbase_devfreq_remove',
     (0x39511280,0x34000180,0xf9401260,0x9100bfe2,0xf951ce61,0x94000000,0x3940bfe1,0x34000041,0x3911129f),
     ((5,'pen_gpu_devfreq_remove_suspended'),)),
)


HELPER_SPECS = (
    ('close-vtable','pen_devfreq_remove_owned',
     (0x52802000,0xa90b7e7f,0xf900627f,0x79019260,0xaa1703e0,0x94000000,0x34000178),((5,'mutex_unlock'),)),
    ('consume-before-ack','pen_devfreq_remove_owned',
     (0xaa1403e0,0x94000000,0x2a0003e2,0x52800020,0x390002c0,0x340000a2),((1,'devfreq_resume_device'),)),
    ('unregister-after-put','pen_devfreq_remove_owned',
     (0xaa1403e0,0x94000000,0x2a0003f4,0x340000c0),((1,'devfreq_remove_device'),)),
    ('initialize-ack','pen_gpu_devfreq_remove_suspended',
     (0xb4000122,0xa9bf7bfd,0xaa0203e3,0x910003fd,0x3900005f,0x52800022,None,0xa8c17bfd,0xd65f03c0),
     ((6,'pen_devfreq_remove_owned'),)),
)


def verify_reference_pair(candidate, helper, *, diagnostic_fault=False):
    mali = json.loads(candidate.read_bytes()); power = json.loads(helper.read_bytes())
    target = mali['inputs']['target']
    if diagnostic_fault is not (target == 'g17-reset-fault') or target not in (
            'g17-devfreq-refs','g17-devfreq-lifecycle','g17-reset-refs','g17-reset-fault'):
        raise ValueError('Explicit devfreq refs/lifecycle or diagnostic target required')
    VERIFIER.verify(candidate,pm_drain=True,diagnostic_fault=diagnostic_fault)
    mpath = Path(mali['output'])/OBJECT; hpath = Path(power['output'])/HELPER
    if not power['inputs'].get('devfreq_helper'): raise ValueError('Explicit independent helper required')
    if mali['inputs']['devfreq_interface_sha256'] != power['inputs']['helper_sources']['chromium/kernel-compat/pen_gpu_devfreq.h']:
        raise ValueError('Client/helper header mismatch')
    verify_devfreq_helper(hpath,power['modules']['pen_gpu_power.ko']['sha256'])
    return dict(mali=inspect(mpath,MALI_SPECS),helper=inspect(hpath,HELPER_SPECS),
        pinned_gcc_jm_reference_arguments_and_ack_verified=True,
        kernel_count_semantics_require_actual_core_source_tests=True,
        fatal_lifecycle_and_global_reset_return_pending=target not in ('g17-reset-refs','g17-reset-fault'),
        runtime_approval_pending=True,driver_loading_allowed=False,hardware_accepted=False)


LIFECYCLE_SPECS=(
 ('initialize-tail-lock','kbase_devfreq_lifecycle_init',
  (0xd285a600,0x8b000260,0x91400a73,0x94000000,0xb90d527f,0x791aaa7f),((3,'__mutex_init'),)),
 ('initialize-before-probing','kbase_device_misc_init',
  (0xf90023f9,0x94000000,0xd2850c08,0xb91e5a7f),((1,'kbase_devfreq_lifecycle_init'),)),
 ('init-mutex-argument','kbase_devfreq_init',
  (0xd285a606,0x910003fd,0xa9046bf9,0x8b06001a,0xa90153f3,0xa9025bf5,0xa90363f7,
   0xaa0003f8,0xaa1a03e0,0xa90573fb,0x94000000),((10,'mutex_lock'),)),
 ('init-closed-and-pm-gates','kbase_devfreq_init',
  (0x91400b00,0xf9003be0,0x39755000,0x35004000,0xf951cf00,0xb5004120,
   0xaa1803e0,0x94000000,0x2a0003f3,0x35000120),((7,'pen_mali_pm_job_error'),)),
 ('init-late-failure-unwind','kbase_devfreq_init',
  (0xaa1803e0,0x94000000,0x2a0003f3,0x34000600,0xaa1803e0,None),
  ((1,'pen_mali_pm_job_error'),(5,'kbase_devfreq_term_locked.isra.0'))),
 ('init-error-closes','kbase_devfreq_init',
  (0xf9403be1,0x52800020,0x39355020,0x140001ef),()),
 ('init-unlocks-and-returns-error','kbase_devfreq_init',
  (0xaa1a03e0,0x94000000,0x2a1303e0),((1,'mutex_unlock'),)),
 ('term-mutex-argument','kbase_devfreq_term',
  (0xd285a601,0x910003fd,0xa90153f3,0x8b010014,0xaa0003f3,0xaa1403e0,0x94000000),((6,'mutex_lock'),)),
 ('term-closes-and-joins','kbase_devfreq_term',
  (0x91400a60,0x52800021,0x39355001,0xf951ce60,0xb4000060,0xaa1303e0,None,
   0xaa1403e0,0x94000000),((6,'kbase_devfreq_term_locked.isra.0'),(8,'mutex_unlock'))),
 ('term-records-detach-result','kbase_devfreq_term_locked.isra.0',
  (0xaa1303e0,None,0xaa1303e0,None,0xb92d5260,0x2a0003e2,0x340002a0),
  ((1,'kbase_devfreq_work_term'),(3,'kbase_devfreq_remove'))),
 ('drain-entry-proof','kbase_devfreq_drain',
  (0x94000000,0x72001c1f,0x54000520,0x91400a75,0xd285a600,0x8b000276,
   0xaa1603e0,0x94000000),((0,'pen_mali_pm_is_drained'),(7,'mutex_lock'))),
 ('drain-detach-before-ledger','kbase_devfreq_drain',
  (0x52800020,0x393552a0,0xf951ce60,0xb4000320,0xaa1303e0,None,0xb96d5274,0x350001d4),
  ((5,'kbase_devfreq_term_locked.isra.0'),)),
 ('drain-requires-no-owned-resources','kbase_devfreq_drain',
  (0xf951ce60,0xb50002c0,0xf9520a60,0xb5000280,0x395112a0,0x35000240),()),
 ('drain-late-proof-and-release-marker','kbase_devfreq_drain',
  (0xaa1303e0,0x94000000,0x72001c1f,0x54000200,0x52800020,0x913556a1,0x089ffc20,
   0xaa1603e0,0x94000000,0x2a1403e0),((1,'pen_mali_pm_is_drained'),(8,'mutex_unlock'))),
 ('acquire-marker','kbase_devfreq_is_drained',(0x91400800,0x91355400,0x08dffc00,0xd65f03c0),()),
 ('coordinator-context-pm-devfreq-error-chain','kbasep_reset_quiesce',
  (0xaa1303e0,0x94000000,0x2a0003f4,0x35000100,0xaa1303e0,0x94000000,0x2a0003f4,
   0x35000080,0xaa1303e0,0x94000000,0x2a0003f4,0x90000001,0x2a1403e2),
  ((1,'pen_mali_context_drain_all'),(5,'pen_mali_pm_drain'),(9,'kbase_devfreq_drain'))),
)


def verify_lifecycle_object(path,expected):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('Lifecycle object hash mismatch')
    return inspect(path,LIFECYCLE_SPECS)


RESET_SPECS=(
 ('pm-return-lock-and-acquire-marker','kbase_pm_retire_failed_reset',
  (0xaa0003f3,None,0xd285ab00,0x8b000274,0x08dffe80,0x72001c1f,0x540004a1),((1,'kbase_pm_lock'),)),
 ('pm-return-physical-proof','kbase_pm_retire_failed_reset',
  (0xaa1303e0,0x94000000,0x72001c1f,0x54000101,0x128001f4,0xaa1303e0,None,0x2a1403e0),
  ((1,'pen_mali_pm_is_drained'),(6,'kbase_pm_unlock'))),
 ('pm-return-client-proof-and-ledger','kbase_pm_retire_failed_reset',
  (0xaa1303e0,0x94000000,0x72001c1f,0x54fffec0,0x91400a61,0x39588020,0x340001e0,
   0xb9413a60,0x7100001f,0x5400024d,0x3918803f,0x51000400,0xb9013a60,0x35000100),
  ((1,'kbase_devfreq_is_drained'),)),
 ('last-logical-idle-not-hardware-policy','kbase_pm_retire_failed_reset',
  (0xaa1303e0,0x94000000,0x91050260,0xd2800003,0x52800022,0x52800061,0x94000000),
  ((1,'kbase_clk_rate_trace_manager_gpu_idle'),(6,'__wake_up'))),
 ('publish-after-owned-count-return','kbase_pm_retire_failed_reset',
  (0x52800020,0x089ffe80,0x52800014,0x17ffffe2,0x12800e34,0x17ffffe0,0x12800e94,0x17ffffde),()),
 ('coordinator-drain-error-chain','kbasep_reset_quiesce',
  (0xaa1403e0,0x94000000,0x2a0003f3,0x35000100,0xaa1403e0,0x94000000,0x2a0003f3,
   0x35000080,0xaa1403e0,0x94000000,0x2a0003f3,0x90000001,0x2a1303e2),
  ((1,'pen_mali_context_drain_all'),(5,'pen_mali_pm_drain'),(9,'kbase_devfreq_drain'))),
 ('coordinator-returns-real-error','kbasep_reset_quiesce',
  (0xf9401280,0x94000000,0x2a1303e0,0xa94153f3,0xa9425bf5,0xa94363f7,
   0xf94023f9,0xa8c67bfd,0xd65f03c0),((1,'_dev_err'),)),
 ('worker-checks-coordinator-and-return','kbasep_reset_timeout_worker',
  (0xaa1303e0,None,0x2a0003e2,0x350000a0,0xaa1303e0,0x94000000,0x2a0003e2,0x34002a60),
  ((1,'kbasep_reset_quiesce'),(5,'kbase_pm_retire_failed_reset'))),
 ('worker-wakes-before-own-module-put','kbasep_reset_timeout_worker',
  (0x91008280,0xd2800003,0x52800022,0x52800061,0x94000000,0x17fffed0),((4,'__wake_up'),)),
 ('worker-puts-this-module-last','kbasep_reset_timeout_worker',
  (0x90000000,0x91000000,0x94000000,0x17ffffda),((2,'module_put'),)),
 ('worker-return-epilogue','kbasep_reset_timeout_worker',
  (0xa94153f3,0xa9425bf5,0xa94363f7,0xa9446bf9,0xa94573fb,0xa8c87bfd,0xd65f03c0),()),
 ('worker-clears-marker-before-producers','kbasep_reset_timeout_worker',
  (0x9284cee2,0x911b8281,0x8b020293,0xf9003fe0,0x52800000,0x089ffc20),()),
 ('wait-acquires-retirement-not-failure','kbase_reset_gpu_wait',
  (0xb9661e60,0x34000320,0xd285ab01,0x8b010275,0x08dffea0,0x72001c1f,0x54000281),()),
 ('blocked-wait-rechecks-retirement','kbase_reset_gpu_wait',
  (0xb9661e60,0x340000c0,0x08dffea0,0x72001c1f,0x54000061,0x94000000,0x17fffff6),((5,'schedule'),)),
 ('constructor-clears-before-workqueue','kbase_reset_gpu_init',
  (0x3935601f,0xb926227f,0x3918901f,0x90000000,0x91000000,0x94000000),((5,'alloc_workqueue'),)),
 ('term-joins-reset-before-counter','kbase_reset_gpu_term',
  (0xf9533800,0x94000000,0xaa1303e0,0x94000000),((1,'destroy_workqueue'),(3,'pen_mali_counter_term'))),
 ('backend-joins-before-pm-release','kbase_backend_late_term',
  (0xaa1303e0,0x94000000,0xaa1303e0,0x94000000,0xf9400bf3,0xa8c27bfd,0xd65f03c0),
  ((1,'kbase_reset_gpu_term'),(3,'kbase_hwaccess_pm_term'))),
)


LOCK_WORDS=(0xa9be7bfd,0x910003fd,0xf9000bf3,0xaa0003f3,0xd2857800,0x8b000260,
            0x94000000,0x91046260,0x94000000,0xf9400bf3,0xa8c27bfd,0xd65f03c0)


UNLOCK_WORDS=(0xa9be7bfd,0x910003fd,0xf9000bf3,0xaa0003f3,0x91046000,0x94000000,
              0xd2857800,0x8b000260,0x94000000,0xf9400bf3,0xa8c27bfd,0xd65f03c0)


def mutex_and_module_regions(path,put_region):
    regions={};module_relocs=[]
    with path.open('rb') as h:
        elf=ELFFile(h);symbols=elf.get_section_by_name('.symtab')
        for name,words,indices in (('kbase_pm_lock',LOCK_WORDS,(6,8)),('kbase_pm_unlock',UNLOCK_WORDS,(5,8))):
            rows=symbols.get_symbol_by_name(name) or []
            if len(rows)!=2:raise ValueError('Pinned JM lock implementations missing')
            for row in rows:
                section=elf.get_section(row['st_shndx']);at=row['st_value'];actual=struct.unpack_from('<12I',section.data(),at)
                if row['st_size']!=48 or actual!=words:raise ValueError('PM paired mutex instructions changed')
                for i in indices:
                    edges=[]
                    for rels in elf.iter_sections():
                        if not isinstance(rels,RelocationSection) or rels['sh_info']!=row['st_shndx']:continue
                        table=elf.get_section(rels['sh_link'])
                        edges += [table.get_symbol(r['r_info_sym']).name for r in rels.iter_relocations()
                                  if r['r_offset']==at+i*4 and r['r_info_type']==283]
                    if edges!=['mutex_unlock' if 'unlock' in name else 'mutex_lock']:
                        raise ValueError('PM paired mutex call changed')
                regions[name+'-'+hex(at)]=dict(file_offset=section['sh_offset']+at,words=list(words))
        row=(symbols.get_symbol_by_name('kbasep_reset_timeout_worker') or [])[0]
        section=elf.get_section(row['st_shndx']);at=put_region['file_offset']-section['sh_offset']
        for index,kind in ((0,275),(1,277)):
            found=[]
            for rels in elf.iter_sections():
                if not isinstance(rels,RelocationSection) or rels['sh_info']!=row['st_shndx']:continue
                table=elf.get_section(rels['sh_link'])
                foreign=[i for i,s in enumerate(table.iter_symbols()) if s.name=='module_put'];assert len(foreign)==1
                for n,r in enumerate(rels.iter_relocations()):
                    if r['r_offset']!=at+4*index:continue
                    if r['r_info_type']!=kind or table.get_symbol(r['r_info_sym']).name!='__this_module' or r['r_addend']!=0:
                        raise ValueError('Wrong module argument relocation')
                    found.append(dict(file_offset=rels['sh_offset']+n*rels['sh_entsize']+8,
                                      foreign_info=(foreign[0]<<32)|kind))
            if len(found)!=1:raise ValueError('Module argument relocation missing')
            module_relocs+=found
    return regions,module_relocs


def verify_reset_object(path,expected):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('Reset aggregate hash mismatch')
    regions=inspect(path,(*LIFECYCLE_SPECS[:-1],*RESET_SPECS))
    locks,relocs=mutex_and_module_regions(path,regions['worker-puts-this-module-last']);regions.update(locks)
    return regions,relocs


STATUS_SPECS = (
    ('status-acquire-and-classify', 'kbase_device_debugfs_reset_status_read',
     (0x91400802, 0x91356042, 0x08dffc42, 0xb9661c00, 0x72001c42,
      0x7a451804, 0x540000c1, 0x7100101f, 0x540000cc, 0x7100001f,
      0x5400018c, 0x54000120, 0x12800e80, 0x14000008, 0x7100141f,
      0x54ffffa1, 0x7100005f, 0x9a9f07e0, 0x91000800, 0x14000004,
      0xf900003f, 0xd65f03c0, 0xd2800020, 0xf9000020, 0x52800000,
      0x17fffffc), ()),
    ('status-open-no-setter', 'fops_reset_status_open',
     (0xa9bf7bfd, 0xd2800003, 0x90000004, 0x910003fd, 0x91000084,
      0x90000002, 0x91000042, 0x94000000, 0xa8c17bfd, 0xd65f03c0),
     ((7, 'simple_attr_open'),)),
)


def verify_reset_status_object(path, expected):
    """Compile-only proof: acquire before state, no setter, real getter binding."""
    regions, _ = verify_reset_object(path, expected)
    regions.update(inspect(path, STATUS_SPECS))
    relocations = []
    with path.open('rb') as handle:
        elf = ELFFile(handle)
        symbols = elf.get_section_by_name('.symtab')
        getter = symbols.get_symbol_by_name('kbase_device_debugfs_reset_status_read')[0]
        opener = symbols.get_symbol_by_name('fops_reset_status_open')[0]
        for row, name, words in ((getter, 'status-acquire-and-classify', STATUS_SPECS[0][2]),
                                 (opener, 'status-open-no-setter', STATUS_SPECS[1][2])):
            start = elf.get_section(row['st_shndx'])['sh_offset'] + row['st_value']
            if row['st_size'] != 4*len(words) or regions[name]['file_offset'] != start:
                raise ValueError('Status function has extra unchecked code')
        for offset, kind in ((20, 275), (24, 277)):
            found = []
            for section in elf.iter_sections():
                if not isinstance(section, RelocationSection) or section['sh_info'] != opener['st_shndx']:
                    continue
                table = elf.get_section(section['sh_link'])
                for index, rel in enumerate(section.iter_relocations()):
                    if rel['r_offset'] != opener['st_value'] + offset:
                        continue
                    symbol = table.get_symbol(rel['r_info_sym'])
                    if (rel['r_info_type'] != kind or symbol['st_shndx'] != getter['st_shndx'] or
                            symbol['st_value'] + rel['r_addend'] != getter['st_value']):
                        raise ValueError('Status open does not bind the real read-only getter')
                    found.append(dict(file_offset=section['sh_offset'] + index*section['sh_entsize'] + 16,
                                      addend=rel['r_addend']))
            if len(found) != 1:
                raise ValueError('Status getter argument relocation missing')
            relocations.extend(found)
    return regions, relocations

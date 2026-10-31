#!/usr/bin/env python3
"""Compare selected synchronization/QoS offsets; not whole ABI or loading approval."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from inspect_stock_platform_abi import KNOWN_IMAGES

FIELDS=('mutex.owner','mutex.wait_lock','mutex.osq','mutex.wait_list_next',
    'mutex.wait_list_prev','timer_list.entry_pprev','timer_list.function',
    'timer_list.flags','dev_pm_qos_request.type','dev_pm_qos_request.data',
    'dev_pm_qos_request.dev','device.power_qos','freq_qos_request.type',
    'freq_qos_request.qos','task_struct.stack_canary')


def analyze_layout(image, offsets, *, allowed_images=KNOWN_IMAGES):
    digest=hashlib.sha256(image).hexdigest()
    if digest not in allowed_images:raise ValueError('Unreviewed stock Image')
    evidence=[]

    def word(name, relative):
        at=offsets[name]+relative
        if at<0 or at%4 or at+4>len(image):raise ValueError('Instruction outside Image')
        value=struct.unpack_from('<I',image,at)[0]
        evidence.append(dict(function=name,relative=relative,image_offset=at,word=f'{value:08x}'))
        return value

    def exact(name, relative, expected):
        if word(name,relative)!=expected:raise ValueError('Unexpected dataflow: '+name)

    def memory(name, relative, opcode, rt, rn, scale):
        value=word(name,relative)
        if value&0xffc00000!=opcode or value&31!=rt or (value>>5)&31!=rn:
            raise ValueError('Unexpected memory/register operation: '+name)
        return ((value>>10)&0xfff)*scale

    def add(name, relative, rd, rn):
        value=word(name,relative)
        if value&0xffc00000!=0x91000000 or value&31!=rd or (value>>5)&31!=rn:
            raise ValueError('Unexpected ADD/register operation: '+name)
        return (value>>10)&0xfff

    def call(name, relative, target):
        branch=word(name,relative)
        if branch&0xfc000000!=0x94000000:raise ValueError('Missing internal call: '+name)
        immediate=branch&0x3ffffff
        if immediate&(1<<25):immediate-=1<<26
        if offsets[name]+relative+immediate*4!=offsets[target]:raise ValueError('Wrong branch target: '+name)

    mutex='__mutex_init'
    owner=memory(mutex,0,0xf9000000,31,0,8)
    wait_list=add(mutex,4,1,0)
    next_=memory(mutex,8,0xf9000000,1,0,8)
    wait_lock=memory(mutex,12,0xb9000000,31,0,4)
    osq=memory(mutex,16,0xb9000000,31,0,4)
    prev=memory(mutex,20,0xf9000000,1,0,8)
    exact(mutex,24,0xd65f03c0)
    if next_!=wait_list or prev!=next_+8:raise ValueError('Invalid mutex list dataflow')

    timer='init_timer_key'
    exact(timer,4,0xaa0003e3)  # x3 retains the caller's timer pointer.
    pprev=memory(timer,12,0xf9000000,31,0,8)
    callback=memory(timer,16,0xf9000000,1,0,8)
    flags=memory(timer,56,0xb9000000,2,3,4)

    qos='__dev_pm_qos_add_request'
    wrapper='dev_pm_qos_add_request'
    for at,value in ((24,0xaa0003f4),(36,0xaa0103f5),(40,0x2a0203f6),
                     (48,0x2a0303f7),(56,0x2a1703e3),(60,0x2a1603e2),
                     (64,0xaa1503e1),(68,0xaa1403e0)):
        exact(wrapper,at,value)
    call(wrapper,72,qos)
    for at,value in ((24,0xaa0003f4),(28,0xaa0103f3),(36,0x2a0203f5)):
        exact(qos,at,value)
    dev_read=memory(qos,60,0xf9400000,0,19,8)
    power_qos=memory(qos,68,0xf9400000,0,20,8)
    type_=memory(qos,84,0xb9000000,21,19,4)
    dev_write=memory(qos,88,0xf9000000,20,19,8)
    data=add(qos,112,1,19)
    if dev_read!=dev_write:raise ValueError('QoS device accesses disagree')

    freq='freq_qos_add_request'
    exact(freq,4,0xaa0003e4)
    exact(freq,28,0xaa0103f3)
    freq_qos=memory(freq,36,0xf9400000,0,1,8)
    exact(freq,52,0x2a0203e1)
    freq_type=memory(freq,56,0xb9000000,1,19,4)
    freq_store=memory(freq,60,0xf9000000,4,19,8)
    if freq_qos!=freq_store:raise ValueError('Frequency QoS accesses disagree')

    canaries=[]
    for protected in ('kstrtouint_from_user','kstrtoull_from_user'):
        exact(protected,32,0xd5384102)  # MRS x2, SP_EL0 (current task).
        canary=memory(protected,40,0xf9400000,3,2,8)
        saved=memory(protected,44,0xf9000000,3,31,8)
        exact(protected,96,0xd5384101)
        restored=memory(protected,100,0xf9400000,2,31,8)
        checked=memory(protected,104,0xf9400000,3,1,8)
        exact(protected,108,0xeb030042)
        call(protected,120,'__stack_chk_fail')
        if saved!=restored or canary!=checked:raise ValueError('Stack guard dataflow disagrees')
        canaries.append(canary)
    if len(set(canaries))!=1:raise ValueError('Stock stack guard offsets disagree')
    values=(owner,wait_lock,osq,next_,prev,pprev,callback,flags,type_,data,
        dev_read,power_qos,freq_type,freq_qos,canaries[0])
    return dict(kind='stock-sync-abi-selected-fields-v1',image_sha256=digest,
        observed_layout=dict(zip(FIELDS,values)),code_checks=evidence,
        analyzer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        stock_structure_sizes_proven=False,full_kernel_abi_accepted=False,driver_loading_allowed=False)


def read_compiled_layout(path):
    from elftools.elf.elffile import ELFFile
    with path.open('rb')as stream:
        elf=ELFFile(stream)
        if elf['e_machine']!='EM_AARCH64' or elf['e_type']!='ET_REL' or not elf.little_endian:
            raise ValueError('Requires an ARM64 little-endian relocatable layout witness')
        symbols=elf.get_section_by_name('.symtab')
        if symbols is None:raise ValueError('Missing layout symbols')
        fields={};sizes={}
        for symbol in symbols.iter_symbols():
            name=symbol.name
            if not name.startswith(('pen_abi_','pen_size_')):continue
            if (symbol['st_info']['type']!='STT_OBJECT'or symbol['st_size']!=4 or
                not isinstance(symbol['st_shndx'],int)):
                raise ValueError('Invalid layout constant')
            section=elf.get_section(symbol['st_shndx'])
            if symbol['st_value']+4>section['sh_size']:raise ValueError('Truncated layout section')
            if section['sh_type']=='SHT_NOBITS':value=0
            else:
                data=section.data();start=symbol['st_value']
                if start+4>len(data):raise ValueError('Truncated layout constant')
                value=struct.unpack_from('<I',data,start)[0]
            target,key=(fields,name[8:].replace('__','.'))if name.startswith('pen_abi_')else(sizes,name[9:])
            if key in target:raise ValueError('Duplicate layout constant')
            target[key]=value
    if set(fields)!=set(FIELDS):raise ValueError('Incomplete compiled layout fields')
    return fields,sizes


def validate_stack_guard(fields, argv):
    for prefix,expected in (('-mstack-protector-guard=','sysreg'),
        ('-mstack-protector-guard-reg=','sp_el0'),
        ('-mstack-protector-guard-offset=',str(fields['task_struct.stack_canary']))):
        if [arg[len(prefix):]for arg in argv if arg.startswith(prefix)]!=[expected]:
            raise ValueError('Compiler stack-guard flags disagree with the observed layout')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('image','kallsyms','kernel-exports','layout-object','layout-receipt','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    from inspect_stock_kernel_exports import parse_kallsyms
    paths=(args.image,args.kallsyms,args.kernel_exports,args.layout_object,args.layout_receipt)
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths}
    compiled=json.loads(args.layout_receipt.read_bytes())
    if (compiled.get('kind')!='g17-compile-only-sync-layout-v1'or
        compiled.get('object_sha256')!=inputs[str(args.layout_object)]or
        compiled.get('no_module_linked')is not True):
        raise ValueError('Missing matching compile-only layout receipt')
    for path,digest in compiled['inputs_sha256'].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest:
            raise ValueError('Layout compilation input changed: '+path)
    image=args.image.read_bytes();raw_exports=args.kernel_exports.read_bytes()
    exports=json.loads(raw_exports);raw_symbols=args.kallsyms.read_bytes()
    symbols=parse_kallsyms(raw_symbols.decode())
    if hashlib.sha256(image).hexdigest()!=exports['image_sha256']:
        raise ValueError('Stock Image/export mismatch')
    anchors=[symbols[name]-r['value_offset']for name,r in exports['exports'].items()if name in symbols]
    if len(anchors)<16 or len(set(anchors))!=1:raise ValueError('Inconsistent live export mapping')
    report=analyze_layout(image,{name:address-anchors[0]for name,address in symbols.items()})
    fields,sizes=read_compiled_layout(args.layout_object)
    validate_stack_guard(fields,compiled['argv'])
    report.update(compiled_layout=fields,compiled_sizes_only=sizes,
        selected_fields_match=fields==report['observed_layout'],
        inputs_sha256=inputs)
    if not report['selected_fields_match']:raise ValueError('Compiled/stock selected-field mismatch: '+json.dumps(report))
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=digest for p,digest in inputs.items()):
        raise RuntimeError('ABI witness inputs changed during inspection')
    with args.output.open('x')as stream:
        args.output.chmod(0o600);json.dump(report,stream,indent=2)
    print(json.dumps(dict(output=str(args.output),observed_layout=report['observed_layout'],
        selected_fields_match=True,full_kernel_abi_accepted=False,driver_loading_allowed=False),indent=2))


if __name__=='__main__':main()

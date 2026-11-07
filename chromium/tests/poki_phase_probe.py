"""Ephemeral named-query source inspection, not a phase-admission override."""
import hashlib
import json
from pathlib import Path
import subprocess

READ_PHASE_QUERY=r'''(()=>{
const app=globalThis.pc?.Application?.getApplication?.(),root=app?.root;
const r=root?.findByName('RunnerCharacter')?.script?.runnerCharacter;
if(!r)return null;
const mode=Object.getOwnPropertyDescriptor(r,'_moveState')?.value;
if(!Number.isInteger(mode)||mode<0||mode>64)return null;
const prototype=Object.getPrototypeOf(r),sources={};
for(const name of ['getIsAliveAndActive','getIsDeathOrDying']){
 const fn=Object.getOwnPropertyDescriptor(prototype,name)?.value;
 if(typeof fn!=='function')return null;
 const source=Function.prototype.toString.call(fn);if(!source||source.length>8192)return null;
 sources[name]=source;
}
const flags={};const controller=root.findByName('GameController')?.script?.gameController;
for(const [name,d]of Object.entries(Object.getOwnPropertyDescriptors(controller||{}))){
 if(!/pause|state|running|active/i.test(name)||/text|token|password|url/i.test(name))continue;
 if(Object.keys(flags).length>=24)break;
 const v=d.value;if(typeof v==='boolean'||typeof v==='number'&&Number.isFinite(v))flags[name]=v;
}
const own=(o,key)=>{const v=Object.getOwnPropertyDescriptor(o||{},key)?.value;return typeof v==='boolean'?v:null;};
// These three public PlayCanvas enable flags are already part of normal
// entity/Script liveness inspection, not arbitrary property enumeration.
const scriptEnabled=r.enabled,entityEnabled=r.entity?.enabled,hierarchyEnabled=r.entity?.enabledInHierarchy,
 componentEnabled=r.entity?.script?.enabled;
const guardValues={'this.enabled':typeof scriptEnabled==='boolean'?scriptEnabled:null,
 'this.entity.enabled':typeof entityEnabled==='boolean'?entityEnabled:null,
 'this.entity.enabledInHierarchy':typeof hierarchyEnabled==='boolean'?hierarchyEnabled:null,
 'this.entity.script.enabled':typeof componentEnabled==='boolean'?componentEnabled:null,
 'this._enabled':own(r,'_enabled'),'this._active':own(r,'_active')};
const stateEnum=Object.getOwnPropertyDescriptor(globalThis,'MoveState')?.value,constants={};
if(stateEnum&&(typeof stateEnum==='object'||typeof stateEnum==='function')){
 for(const [key,descriptor]of Object.entries(Object.getOwnPropertyDescriptors(stateEnum))){
  if(!/^[A-Z][A-Z0-9_]{0,63}$/.test(key))continue;
  const value=descriptor.value;
  if(Number.isInteger(value)&&value>=0&&value<=64)constants['MoveState.'+key]=value;
  if(Object.keys(constants).length>32)return null;
 }
}
return {sources,constants,mode,guardValues,controller:flags,frame:app.frame};
})()'''


def prove_predicates(sources,constants=None):
    parser=Path(__file__).with_name('poki_phase_predicate.cjs')
    payload=sources if constants is None else dict(queries=sources,constants=constants)
    process=subprocess.run(['node',str(parser)],input=json.dumps(payload),capture_output=True,
        text=True,timeout=10)
    if len(process.stdout)>32768 or process.returncode not in (0,2):
        raise RuntimeError('Phase query parser failed')
    result=json.loads(process.stdout)
    if result.get('status') not in ('proved_pure','proved_conditional','unsupported'):
        raise RuntimeError('Invalid phase query proof')
    result['parser_sha256']=hashlib.sha256(parser.read_bytes()).hexdigest()
    return result


def capture_phase_probe(client,unique_context):
    if type(unique_context) is not str or not 1<=len(unique_context)<=256:
        raise ValueError('Missing original game context')
    reply=client.call('Runtime.evaluate',dict(expression=READ_PHASE_QUERY,uniqueContextId=unique_context,
        returnByValue=True,silent=True))
    if 'exceptionDetails' in reply:raise RuntimeError('Phase query context failed')
    raw=reply.get('result',{}).get('value')
    if type(raw) is not dict:return dict(status='unavailable',reason='named_query_missing')
    sources=raw.pop('sources',None);constants=raw.pop('constants',{})
    # Raw bodies exist only for parser stdin, never in evidence or errors.
    proof=prove_predicates(sources,constants)
    return dict(proof=proof,observation=raw,limits='Pure getter semantics only; no automatic window admission.')

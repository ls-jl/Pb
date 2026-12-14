# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 设备验收步骤及结果统计，不含外部网页、脚本片段及输入数据。
# Only Pb device trial sequencing and metrics, excluding external pages, embedded snippets and input data.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Ephemeral named-query source inspection, not a phase-admission override."""
import hashlib
import json
from pathlib import Path
import subprocess
import re
import uuid
import math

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


def scoped_move_constants(client,unique_context,expected_hash,*,query_name='getIsAliveAndActive',on_enum=None):
    """Inspect only the known enum binding; never invoke the query or accessors.

    CDP scope/property replies are ephemeral. Do not return or log their other
    bindings, descriptions, bodies or errors. The retained function is compared
    to the original query hash before using its own lexical scope.
    """
    if type(unique_context) is not str or not 1<=len(unique_context)<=256 or \
            type(expected_hash) is not str or not re.fullmatch(r'[0-9a-f]{64}',expected_hash) or \
            query_name not in ('getIsAliveAndActive','getIsDeathOrDying') or \
            on_enum is not None and not callable(on_enum):
        raise ValueError('Invalid original phase-query identity')
    group='pen-phase-enum-'+uuid.uuid4().hex
    expression=r'''(()=>{
const root=globalThis.pc?.Application?.getApplication?.()?.root;
const runner=root?.findByName('RunnerCharacter')?.script?.runnerCharacter;
return runner?Object.getOwnPropertyDescriptor(Object.getPrototypeOf(runner),'getIsAliveAndActive')?.value:null;
})()'''
    expression=expression.replace("'getIsAliveAndActive'",json.dumps(query_name))

    def properties(object_id):
        return client.call('Runtime.getProperties',dict(objectId=object_id,ownProperties=True,
            accessorPropertiesOnly=False,generatePreview=False))

    def constants(object_id):
        reply=properties(object_id)
        if reply.get('exceptionDetails'):return {}
        result={}
        for item in reply.get('result',[]):
            name=item.get('name','');remote=item.get('value',{});value=remote.get('value')
            if type(name) is str and re.fullmatch(r'[A-Z][A-Z0-9_]{0,63}',name) and remote.get('type')=='number' and \
                    type(value) in (int,float) and math.isfinite(value) and value==int(value) and 0<=value<=64:
                result['MoveState.'+name]=int(value)
                if len(result)>32:return {}
        if result and on_enum is not None:on_enum(object_id,result)
        return result

    try:
        reply=client.call('Runtime.evaluate',dict(expression=expression,uniqueContextId=unique_context,
            objectGroup=group,silent=True))
        remote=reply.get('result',{});function=remote.get('objectId')
        if reply.get('exceptionDetails') or remote.get('type')!='function' or not function:return {}
        body=client.call('Runtime.callFunctionOn',dict(objectId=function,
            functionDeclaration='function(){return Function.prototype.toString.call(this)}',
            returnByValue=True,silent=True)).get('result',{}).get('value')
        if type(body) is not str or len(body)>8192 or hashlib.sha256(body.encode()).hexdigest()!=expected_hash:
            return {}
        del body
        scope_list=next((item.get('value',{}).get('objectId') for item in
            properties(function).get('internalProperties',[]) if item.get('name')=='[[Scopes]]'),None)
        if not scope_list:return {}
        scopes=properties(scope_list).get('result',[])
        if len(scopes)>16:return {}
        indexed=[item for item in scopes if re.fullmatch(r'[0-9]{1,2}',item.get('name',''))]
        if len({int(item['name']) for item in indexed})!=len(indexed):return {}
        for item in sorted(indexed,key=lambda row:int(row['name'])):
            scope=item.get('value',{});scope_id=scope.get('objectId')
            if scope.get('description')=='Global':
                # Only after checking nearer lexical scopes, read the single
                # global data binding without enumerating global properties.
                reply=client.call('Runtime.callFunctionOn',dict(objectId=function,
                    functionDeclaration="function(){return Object.getOwnPropertyDescriptor(globalThis,'MoveState')?.value}",
                    objectGroup=group,silent=True))
                enum=reply.get('result',{})
                if reply.get('exceptionDetails') or enum.get('type') not in ('object','function') or not enum.get('objectId'):
                    return {}
                return constants(enum['objectId'])
            if not scope_id or not re.match(r'^(Closure|Script|Block|Module|Local)(\b| )',scope.get('description','')):
                continue
            reply=properties(scope_id)
            if reply.get('exceptionDetails'):return {}
            binding=next((row for row in reply.get('result',[]) if row.get('name')=='MoveState'),None)
            if binding is not None:
                enum=binding.get('value',{})
                if enum.get('type') not in ('object','function') or not enum.get('objectId'):return {}
                return constants(enum['objectId'])
        return {}
    finally:
        client.call('Runtime.releaseObjectGroup',dict(objectGroup=group))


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
    if proof.get('constants') or (proof.get('unsupported_member') or {}).get('root')=='MoveState':
        # A similarly named window enum may be shadowed in the actual query.
        # Never use it as proof without resolving the retained function's scope.
        constants=scoped_move_constants(client,unique_context,
            proof['fingerprints']['getIsAliveAndActive'])
        proof=prove_predicates(sources,constants)
        raw['enum_source']='retained_query_scope_data_descriptors' if constants else 'unresolved'
    return dict(proof=proof,observation=raw,limits='Pure getter semantics only; no automatic window admission.')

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
"""Bounded game configuration evidence, never an active performance sample."""

IDLE_METADATA = r'''(()=>{
const app=globalThis.pc?.Application?.getApplication?.(),root=app?.root;
const runner=root?.findByName('RunnerCharacter'),r=runner?.script?.runnerCharacter;
if(!r||document.hidden!==false||!Number.isInteger(r._moveState)||r._moveState<0||r._moveState>64||r._moveState===2)return null;
let detailsTruncated=false;
const scalar=o=>{const out={};for(const [k,d]of Object.entries(Object.getOwnPropertyDescriptors(o||{}))){
 if(Object.keys(out).length>=32){detailsTruncated=true;break;}
 if(!/type|height|radius|width|jump|duck|swipe|touch|move|speed|time|distance|collid|obstacle|threshold|lane/i.test(k))continue;
 if(/text|token|password|secret|url|key/i.test(k))continue;
 const v=d.value;if(typeof v==='boolean'||(typeof v==='number'&&Number.isFinite(v)))out[k]=v;
}return out;};
const vec=p=>p&&[p.x,p.y,p.z].every(Number.isFinite)?{x:p.x,y:p.y,z:p.z}:null;
const scripts=[],colliders=[],seen=new Set(),visited=new Set(),stack=[root];
let discarded=0;
while(stack.length&&visited.size<2000){
 const e=stack.pop();if(!e||visited.has(e))continue;visited.add(e);
 const children=e.children||[];discarded+=Math.max(0,children.length-256);
 for(const c of children.slice(0,256)){if(stack.length<2000)stack.push(c);else discarded++;}
 const attached=e.script?._scripts||[];discarded+=Math.max(0,attached.length-64);
 for(const s of attached.slice(0,64)){
  const type=s.__scriptType?.__name||'';
  if(typeof type!=='string'||!/touch|swipe|input|runnerCharacter|obstacleCollider/i.test(type)||seen.has(type))continue;
  if(scripts.length>=16){detailsTruncated=true;continue;}
  seen.add(type);const proto=Object.getPrototypeOf(s);
  const methods=proto?Object.getOwnPropertyNames(proto)
   .filter(k=>typeof Object.getOwnPropertyDescriptor(proto,k)?.value==='function'):[];
  if(methods.length>40||type.length>64)detailsTruncated=true;
  scripts.push({type:type.slice(0,64),values:scalar(s),methods:methods.slice(0,40)});
 }
 const c=e.collision;
 if((e===runner||e.script?.obstacleCollider)&&c){
  if(colliders.length>=12){detailsTruncated=true;continue;}
  const matrix=Array.from(e.getWorldTransform?.().data||[]);
  colliders.push({runner:e===runner,type:['box','mesh','capsule','sphere','cylinder'].includes(c.type)?c.type:'unknown',
   values:scalar(c),position:vec(e.getPosition?.()),half:vec(c.halfExtents),offset:vec(c.linearOffset),
   world:matrix.length===16&&matrix.every(Number.isFinite)?matrix:null});
 }
}
return {version:1,phase:r._moveState,visited:visited.size,truncated:stack.length>0||discarded>0||detailsTruncated,scripts,colliders};
})()'''


def capture_idle_metadata(client, unique_context):
    if type(unique_context) is not str or not 1 <= len(unique_context) <= 256:
        raise ValueError('Missing unique game context')
    reply = client.call('Runtime.evaluate', dict(expression=IDLE_METADATA,
        uniqueContextId=unique_context, returnByValue=True, silent=True))
    if 'exceptionDetails' in reply:
        raise RuntimeError('Idle game metadata context failed')
    value = reply.get('result', {}).get('value')
    if value is not None and (type(value) is not dict or type(value.get('version')) is not int or
            value['version'] != 1 or type(value.get('phase')) is not int or
            not 0 <= value['phase'] <= 64 or value['phase'] == 2):
        raise RuntimeError('Invalid idle game metadata')
    return value

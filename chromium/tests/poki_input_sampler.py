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
"""Bounded passive native-touch evidence in the original game frame."""
import time
import uuid


CREATE_INPUT_SAMPLER=r'''(()=>{
const app=globalThis.pc?.Application?.getApplication?.(),root=app?.root;
const runner=root?.findByName('RunnerCharacter'),script=runner?.script?.runnerCharacter;
const canvas=app?.graphicsDevice?.canvas;
if(!app||!runner||!script||!canvas)return null;
const rows=[],active=new Map(),types=['touchstart','touchmove','touchend','touchcancel'];
let closed=false,invalid=0,overflow=0,sequence=0;
const alive=()=>!closed&&globalThis.pc?.Application?.getApplication?.()===app&&
 app.root===root&&runner.script?.runnerCharacter===script&&app.graphicsDevice?.canvas===canvas&&
 document.hidden===false&&(()=>{for(let e=runner;e;e=e.parent)if(e===root)return true;return false})();
const push=row=>{if(rows.length===128){rows.shift();++overflow;}rows.push(row);};
const receive=e=>{
 if(!alive())return;
 const now=performance.now();
 for(const t of Array.from(e.changedTouches||[]).slice(0,11)){
  const values=[t.identifier,t.clientX,t.clientY,e.timeStamp,now];
  if(!values.every(Number.isFinite)||!Number.isInteger(t.identifier)||e.timeStamp<0){++invalid;continue;}
  const row={sequence:++sequence,type:e.type,id:t.identifier,x:t.clientX,y:t.clientY,
   timestamp:e.timeStamp,received:now,trusted:e.isTrusted===true,frame:app.frame,
   runnerX:script._worldPosition?.x,move:script._moveState,targetCanvas:e.target===canvas};
  if(e.type==='touchstart'){
   if(active.has(t.identifier)||active.size>=10){++invalid;continue;}
   active.set(t.identifier,{start:row,last:row,moves:0});push(row);
  }else{
   const contact=active.get(t.identifier);
   if(!contact){++invalid;continue;}
   if(e.type==='touchmove'){contact.last=row;++contact.moves;}
   else{push({...row,start:contact.start,lastMove:contact.last,moves:contact.moves});active.delete(t.identifier);}
  }
 }
};
for(const type of types)window.addEventListener(type,receive,{capture:true,passive:true});
const close=()=>{if(closed)return;closed=true;
 for(const type of types)window.removeEventListener(type,receive,true);active.clear();rows.length=0;};
return {sample(){if(!alive())return null;
 return {version:1,invalid,overflow,active:active.size,sequence,frame:app.frame,
  rows:rows.splice(0)};},close};
})()'''


class PokiInputSampler:
    def __init__(self,client,unique_context):
        if type(unique_context) is not str or not 1<=len(unique_context)<=256:
            raise ValueError('Missing unique input context')
        self.client=client;self.group='pen-game-input-'+uuid.uuid4().hex
        self.object_id=None;self.closed=False
        try:
            reply=client.call('Runtime.evaluate',dict(expression=CREATE_INPUT_SAMPLER,
                uniqueContextId=unique_context,objectGroup=self.group,silent=True))
            remote=reply.get('result',{})
            if 'exceptionDetails' in reply or remote.get('type')!='object' or not remote.get('objectId'):
                raise RuntimeError('Native input observer target is not ready')
            self.object_id=remote['objectId']
        except BaseException:
            self.close();raise

    def sample(self):
        if self.closed:raise RuntimeError('Native input observer is closed')
        began=time.monotonic()
        reply=self.client.call('Runtime.callFunctionOn',dict(objectId=self.object_id,
            functionDeclaration='function() { return this.sample(); }',returnByValue=True,silent=True))
        value=reply.get('result',{}).get('value')
        if 'exceptionDetails' in reply or type(value) is not dict or value.get('version')!=1:
            raise RuntimeError('Native input observer target changed')
        value['observerRpcMs']=(time.monotonic()-began)*1000
        return value

    def close(self):
        if self.closed:return
        self.closed=True
        try:
            if self.object_id:
                self.client.call('Runtime.callFunctionOn',dict(objectId=self.object_id,
                    functionDeclaration='function() { this.close(); }',silent=True))
        finally:
            self.client.call('Runtime.releaseObjectGroup',dict(objectGroup=self.group))

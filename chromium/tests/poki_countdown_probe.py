"""Bounded read-only revive UI observations; no gameplay or editing calls."""
import uuid


CREATE = r'''(()=>{
const app=globalThis.pc?.Application?.getApplication?.(),root=app?.root;
const runner=root?.findByName('RunnerCharacter')?.script?.runnerCharacter;
const ui=root?.findByName('SaveMe');
if(!app||!runner||!ui)return null;
const own=(o,k)=>o&&Object.getOwnPropertyDescriptor(o,k)?.value;
const num=v=>typeof v==='number'&&Number.isFinite(v)?v:null;
const active=e=>{for(let n=0;e&&n<100;e=e.parent,n++){
 if(!e.enabled)return false;if(e===root)return true;}return false;};
const nodes=[],work=[ui];
while(work.length){
 if(nodes.length+work.length>128)return null;
 const e=work.shift();nodes.push(e);
 if(!Array.isArray(e.children))return null;
 work.push(...e.children);
}
return function(){
 const began=performance.now();
 if(globalThis.pc?.Application?.getApplication?.()!==app||app.root!==root||
    runner.entity?.script?.runnerCharacter!==runner||!active(runner.entity))return null;
 // The tracked tree must remain attached. Never reuse stale UI after rebuild.
 if(root.findByName('SaveMe')!==ui||nodes.some(e=>e!==ui&&!nodes.includes(e.parent)))return null;
 const rows=nodes.map((e,index)=>{
  const element=e.element,values={},scripts=[];
  for(const key of ['_width','_height','_opacity']){
   const value=num(own(element,key));if(value!==null)values[key]=value;
  }
  for(const key of ['localScale','_localScale']){
   const value=own(e,key);
   if(value)for(const axis of ['x','y','z']){
    const v=num(own(value,axis));if(v!==null)values[key+'.'+axis]=v;
   }
  }
  const list=own(e.script,'_scripts');
  if(Array.isArray(list)&&list.length<=32)for(const script of list){
   const fields={};
   for(const key of Object.getOwnPropertyNames(script).slice(0,256)){
    if(!/^[_A-Za-z][_A-Za-z0-9]{0,63}$/.test(key)||
       !/(timer|elapsed|remaining|progress|duration|countdown|timeleft)/i.test(key))continue;
    const v=num(own(script,key));if(v!==null)fields[key]=v;
   }
   scripts.push(fields);
  }
  return {index,active:active(e),values,scripts};
 });
 return {version:1,observedTime:began,frame:num(own(app,'frame')),
  hidden:document.hidden,mode:num(own(runner,'_moveState')),active:active(ui),rows,
  observerMs:performance.now()-began};
};})()'''


class CountdownProbe:
    def __init__(self, client, context):
        self.client = client
        self.group = 'pen-countdown-' + uuid.uuid4().hex
        self.closed = False
        try:
            result = client.call('Runtime.evaluate', dict(expression=CREATE,
                uniqueContextId=context, objectGroup=self.group, silent=True))
            value = result.get('result', {})
            if 'exceptionDetails' in result or value.get('type') != 'function' or not value.get('objectId'):
                raise RuntimeError('No bounded live revive UI')
            self.object_id = value['objectId']
        except BaseException:
            self.close()
            raise

    def sample(self):
        if self.closed:
            raise RuntimeError('Countdown probe is closed')
        result = self.client.call('Runtime.callFunctionOn', dict(objectId=self.object_id,
            functionDeclaration='function(){return this();}', returnByValue=True, silent=True))
        if 'exceptionDetails' in result:
            raise RuntimeError('Countdown observation failed')
        value = result.get('result', {}).get('value')
        if not isinstance(value, dict) or value.get('version') != 1:
            raise RuntimeError('Countdown target was replaced')
        return value

    def close(self):
        if not self.closed:
            self.closed = True
            self.client.call('Runtime.releaseObjectGroup', dict(objectGroup=self.group))

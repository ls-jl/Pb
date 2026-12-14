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
"""Read-only PlayCanvas game observations, retained only in the CDP session."""
import math
import time
import uuid


CREATE_SAMPLER = r'''(()=>{
const app=globalThis.pc?.Application?.getApplication?.(),root=app?.root;
const r=root?.findByName('RunnerCharacter')?.script?.runnerCharacter;
if(!r)return null;
const canvas=app.graphicsDevice.canvas;
const hintEntity=root.findByName('TutorialSwipeIndicator'),hint=hintEntity?.script?.tutorialSwipeIndicator;
const ui=['HomeUI','SaveMe','pnl_content (Game Over)'].map(name=>({name,entity:root.findByName(name)}));
const active=e=>{if(!e)return null;for(let p=e,n=0;p;p=p.parent){if(!p.enabled||++n>100)return false;if(p===root)return true;}return false};
const vec=p=>p?({x:p.x,y:p.y,z:p.z}):null;let sequence=0,rect=null;
const ownNumber=(o,key)=>{const value=Object.getOwnPropertyDescriptor(o,key)?.value;
 return typeof value==='number'&&Number.isFinite(value)?value:null;};
const surfaces=new WeakMap();
const tracks=new WeakMap();
const prototype=Object.getPrototypeOf(r),phaseNames=['getIsAliveAndActive','getIsDeathOrDying'];
const phaseFns=phaseNames.map(name=>Object.getOwnPropertyDescriptor(prototype,name)?.value);
const laneQuery=Object.getOwnPropertyDescriptor(prototype,'getLaneChangeActive')?.value;
// A source-identity pin for the inspected scalar query, never executed/eval'd.
const knownLaneQuery=typeof laneQuery==='function'&&Function.prototype.toString.call(laneQuery)===
 'getLaneChangeActive(){return this._currentLaneChangeProgress<1}';
const controllerEntity=root.findByName('GameController'),controller=controllerEntity?.script?.gameController;
let phaseEnum=null,phaseConstants=null,phaseBinding=null,phaseRevoked=false,diagnoseObserver=false;
let tutorialLookupMode='native',lookupPairSequence=0;
const lookupWork=[];
// Oracle comparison only: the measured iterative variant was slower on Y02.
const iterativeTutorial=()=>{
 let visited=0,peak=1;lookupWork.push(root);
 try{
  while(lookupWork.length){
   if(visited>=65536)return {node:null,complete:false,visited,peak};
   const node=lookupWork.pop();++visited;
   if(!node)return {node:null,complete:false,visited,peak};
   if(node.name==='RunnerTutorial')return {node,complete:true,visited,peak};
   const children=node.children;
   if(!Array.isArray(children)||lookupWork.length+children.length>65536)
    return {node:null,complete:false,visited,peak};
   for(let i=children.length-1;i>=0;--i)lookupWork.push(children[i]);
   peak=Math.max(peak,lookupWork.length);
  }return {node:null,complete:true,visited,peak};
 }finally{lookupWork.length=0;}
};
const live=()=>globalThis.pc?.Application?.getApplication?.()===app&&app.root===root&&active(r.entity)===true&&
 r.entity.script?.runnerCharacter===r&&app.graphicsDevice.canvas===canvas;
const phaseIntact=()=>{
 const intact=live()&&Object.getPrototypeOf(r)===prototype&&phaseFns.every((fn,i)=>
  typeof fn==='function'&&Object.getOwnPropertyDescriptor(prototype,phaseNames[i])?.value===fn);
 if(phaseBinding&&!intact)phaseRevoked=true;return intact&&!phaseRevoked;
};
const enumIntact=(enumeration,constants)=>!!enumeration&&Object.entries(constants).every(([key,value])=>
 Object.getOwnPropertyDescriptor(enumeration,key.slice('MoveState.'.length))?.value===value);
let tutorialOwner=null,tutorialScript=null,tutorialSeenActive=false,tutorialCompleted=false,lastMove=r._moveState;
const observe=function(){
 const began=performance.now();
 const diagnose=diagnoseObserver;
 let visited=0,positionQueries=0,meshCacheHits=0,rayQueries=0;
 if(!live())return null;
 const store=app.systems.collision.store;
 const tutorialBegan=diagnose?performance.now():0;
 let tutorialEntity,lookupComplete=true,nativeLookupMs=null,iterativeLookupMs=null,lookupResult=null,lookupMatch=null,lookupOrder=null;
 if(!diagnose)tutorialEntity=root.findByName('RunnerTutorial');
 else{
  let nativeEntity;
  const native=()=>{const at=performance.now();nativeEntity=root.findByName('RunnerTutorial');nativeLookupMs=performance.now()-at;};
  const iterative=()=>{const at=performance.now();lookupResult=iterativeTutorial();iterativeLookupMs=performance.now()-at;};
  if(tutorialLookupMode==='native'){native();tutorialEntity=nativeEntity;}
  else if(tutorialLookupMode==='iterative'){iterative();tutorialEntity=lookupResult.node;lookupComplete=lookupResult.complete;}
  else{
   lookupOrder=lookupPairSequence++%2===0?'native-first':'iterative-first';
   if(lookupOrder==='native-first'){native();iterative();}else{iterative();native();}
   lookupComplete=lookupResult.complete;
   lookupMatch=lookupComplete&&(lookupResult.node===nativeEntity||lookupResult.node===null&&nativeEntity==null);
   tutorialEntity=lookupResult.node;
  }
 }
 const tutorialLookupMs=diagnose?performance.now()-tutorialBegan:0;
 const tutorial=tutorialEntity?.script?.runnerTutorial;
 const tutorialAttached=active(tutorialEntity)===true;
 const hintActive=!!(active(hintEntity)&&hint?._active);
 let tutorialActive=null,tutorialSource='unknown';
 if(tutorialAttached&&typeof tutorial?._active==='boolean'){
  if(tutorialOwner!==tutorialEntity||tutorialScript!==tutorial){
   tutorialOwner=tutorialEntity;tutorialScript=tutorial;
   tutorialSeenActive=false;tutorialCompleted=false;
  }
  tutorialActive=tutorial._active;tutorialSource='live_script';
  if(tutorialActive){tutorialSeenActive=true;tutorialCompleted=false;}
  else if(hintActive){tutorialActive=null;tutorialSource='hint_transition';}
  else if(tutorialSeenActive)tutorialCompleted=true;
 }else if(!tutorialEntity&&tutorialCompleted&&!hintActive){
  tutorialActive=false;tutorialSource='completed_same_context';
 }else if(tutorialEntity){
  tutorialSeenActive=false;tutorialCompleted=false;
 }
 if(!lookupComplete||lookupMatch===false){tutorialActive=null;tutorialSource='lookup_unverified';}
 if(lastMove!==r._moveState){
  for(const item of ui)item.entity=root.findByName(item.name);
  lastMove=r._moveState;
 }
 const refreshRect=!rect||sequence++%5===0;
 const rectBegan=diagnose&&refreshRect?performance.now():0;
 if(refreshRect)rect=canvas.getBoundingClientRect().toJSON();
 const rectMs=diagnose&&refreshRect?performance.now()-rectBegan:0;
 const p=vec(r._worldPosition);const collisions=[];let surfaceBudget=1;
 const capsule=r.entity.collision;
 const radius=capsule?.type==='capsule'?Object.getOwnPropertyDescriptor(capsule,'_radius')?.value:null;
 const setupEnded=diagnose?performance.now():0;
 for(const item of Object.values(store)){
  if(diagnose)++visited;
  const e=item.entity,c=e?.collision;
  if(!e?.script?.obstacleCollider||!c||!['box','mesh'].includes(c.type)||!active(e))continue;
  if(diagnose)++positionQueries;
  const q=e.getPosition();if(Math.abs(q.x-p.x)>8||Math.abs(q.z-p.z)>65)continue;
  const prior=tracks.get(e);let velocityZ=null;
  if(prior&&prior.frame===app.frame){
   if(began-prior.at<1000)velocityZ=prior.velocityZ;
  }else{
   if(prior&&began>prior.at&&began-prior.at<=1500){
    const speed=(q.z-prior.z)*1000/(began-prior.at);
    if(Number.isFinite(speed)&&Math.abs(speed)<=100)velocityZ=speed;
   }
   tracks.set(e,{frame:app.frame,at:began,z:q.z,velocityZ});
  }
  let surface=null,surfaceBounds=null;
  if(c.type==='mesh'){
   // Query physics geometry only, never step the simulation or read GPU pixels.
   const key=[q.x,q.y,q.z,...(e.getWorldTransform?.().data||[])].join(',');
   const cached=surfaces.get(e);
   if(cached?.key===key&&cached.component===c&&cached.model===c.model&&cached.asset===c.asset){
    surface=cached.points;surfaceBounds=cached.bounds;if(diagnose)++meshCacheHits;
   }
   else if(Math.abs(q.x-p.x)<2.7&&Math.abs(q.z-p.z)<28&&surfaceBudget&&app.systems.rigidbody?.raycastAll&&globalThis.pc.Vec3){
    surfaceBudget--;const probes=[];
    const trace=z=>{
     if(diagnose)++rayQueries;
     const hits=app.systems.rigidbody.raycastAll(new pc.Vec3(q.x,q.y+8,z),new pc.Vec3(q.x,q.y-2,z));
     const hit=hits.filter(h=>h.entity===e&&h.normal?.y>.5).sort((a,b)=>b.point.y-a.point.y)[0];
     const value={z,hit:hit?{z:hit.point.z,y:hit.point.y,ny:hit.normal.y,nz:hit.normal.z}:null};
     probes.push(value);return value;
    };
    for(let dz=-12;dz<=12;dz+=1.5)trace(q.z+dz);
    const first=probes.findIndex(v=>v.hit),last=probes.findLastIndex(v=>v.hit);
    surfaceBounds={entry:first>0,exit:last>=0&&last<probes.length-1};
    // Refine each outer edge to <10cm; coarse samples alone can invent a
    // false gap between a ramp and its adjoining roof. At most 25 rays total.
    if(first>=0){
     const refine=(inside,outside)=>{for(let i=0;i<4;i++){
      const mid=trace((inside.z+outside.z)/2);
      if(mid.hit)inside=mid;else outside=mid;
     }return Math.abs(inside.z-outside.z);};
     const entry=probes[first],exit=probes[last],before=probes[first-1],after=probes[last+1];
     if(before)surfaceBounds.entryError=refine(entry,before);
     if(after)surfaceBounds.exitError=refine(exit,after);
    }
    surface=probes.sort((a,b)=>a.z-b.z).map(v=>v.hit);
    surfaces.set(e,{key,component:c,model:c.model,asset:c.asset,points:surface,bounds:surfaceBounds});
   }
  }
  const rule=name=>{const d=Object.getOwnPropertyDescriptor(e.script.obstacleCollider,name);
   return typeof d?.value==='boolean'?d.value:null;};
  collisions.push({name:e.name.slice(0,80),p:vec(q),half:vec(c.halfExtents),offset:vec(c.linearOffset),
                   rules:{collisionObstacle:rule('collisionObstacle'),collisionDuckable:rule('collisionDuckable')},
                   type:c.type,surface,surfaceBounds,velocityZ,scripts:['obstacleCollider']});
 }
 collisions.sort((a,b)=>Math.abs(a.p.z-p.z)-Math.abs(b.p.z-p.z));
 const scanEnded=diagnose?performance.now():0;
 const queriesSame=phaseBinding?phaseIntact():false;
 const enumSame=phaseBinding?enumIntact(phaseEnum,phaseConstants):false;
 if(phaseBinding&&!enumSame)phaseRevoked=true;
 const focused=typeof document.hasFocus==='function'?document.hasFocus():null;
 const phaseEvidence=phaseBinding?{binding:phaseBinding,queries_same:queriesSame&&!phaseRevoked,
  enum_same:enumSame&&!phaseRevoked,mode:Object.getOwnPropertyDescriptor(r,'_moveState')?.value,
  time_scale:typeof app.timeScale==='number'&&Number.isFinite(app.timeScale)?app.timeScale:null,
  script_enabled:r.enabled===true,component_enabled:r.entity.script.enabled===true,
  controller_active:active(controllerEntity)===true&&controllerEntity.script?.gameController===controller&&
   controller?.enabled===true&&controllerEntity.script.enabled===true}:null;
 const phaseEnded=diagnose?performance.now():0;
 const laneProgress=ownNumber(r,'_currentLaneChangeProgress');
 const changing=knownLaneQuery&&Object.getPrototypeOf(r)===prototype&&
  Object.getOwnPropertyDescriptor(prototype,'getLaneChangeActive')?.value===laneQuery&&laneProgress!==null?
  laneProgress<1:null;
 const value={frame:app.frame,observedTime:began,hidden:document.hidden,focused,viewport:[innerWidth,innerHeight],phaseEvidence,
 size:[app.graphicsDevice.width,app.graphicsDevice.height],canvas:rect,
 runner:{p,lane:r._currentLane,move:r._moveState,distance:r._runnerDistance,jump_time:r.JUMP_TIME,
         capsule_radius:typeof radius==='number'&&Number.isFinite(radius)&&radius>0?radius:null,
         abilityState:{groundContactAge:ownNumber(r,'_lastGroundContactTimer'),
          duckElapsed:ownNumber(r,'_timeSinceDuck'),inputBlock:ownNumber(r,'_inputBlock'),
          coyoteDefault:ownNumber(r,'COYOTE_TIME_DEFAULT'),coyoteLaneSwap:ownNumber(r,'COYOTE_TIME_LANESWAP'),
          duckTimeout:ownNumber(r,'DUCK_TIMEOUT'),laneProgress},
         jump:r._jumpActive,duck:r._duckActiveTimer>0,changing,speed:r._currentRunSpeed},
 tutorial:{active:tutorialActive,source:tutorialSource,present:!!tutorialEntity,
           attached:tutorialAttached,liveFlag:typeof tutorial?._active==='boolean',
           hint:hintActive,direction:hint?.swipeDirection},
 ui:ui.map(x=>({name:x.name,active:active(x.entity)})),collisions:collisions.slice(0,40)};
 const ended=performance.now();value.observerMs=ended-began;
 if(diagnose)value.observerBreakdown={version:2,setup_ms:setupEnded-began,scan_ms:scanEnded-setupEnded,
  phase_ms:phaseEnded-scanEnded,result_ms:ended-phaseEnded,
  tutorial_lookup_ms:tutorialLookupMs,rect_ms:rectMs,
  lookup_strategy:tutorialLookupMode,lookup_complete:lookupComplete,lookup_match:lookupMatch,lookup_order:lookupOrder,
  native_lookup_ms:nativeLookupMs,iterative_lookup_ms:iterativeLookupMs,
  lookup_visited:lookupResult?.visited??null,lookup_stack_peak:lookupResult?.peak??null,
  visited,position_queries:positionQueries,mesh_cache_hits:meshCacheHits,ray_queries:rayQueries,rect_refreshed:refreshRect};
 return value;
};
Object.defineProperties(observe,{
 setObserverDiagnostics:{value:function(enabled){
  if(typeof enabled!=='boolean')throw Error('Invalid observer diagnostics mode');
  if(!enabled)tutorialLookupMode='native';
  diagnoseObserver=enabled;return enabled;
 }},
 setTutorialLookup:{value:function(strategy){
  if(!diagnoseObserver||!['native','iterative','verify'].includes(strategy))throw Error('Invalid tutorial lookup experiment');
  tutorialLookupMode=strategy;lookupPairSequence=0;return strategy;
 }},
 phaseMetadata:{value:function(){
  if(!phaseIntact())return null;
  const sources={};for(let i=0;i<phaseNames.length;++i){
   const source=Function.prototype.toString.call(phaseFns[i]);if(!source||source.length>8192)return null;
   sources[phaseNames[i]]=source;
  }return {sources};
 }},
 bindPhaseEnum:{value:function(enumeration,constants,binding){
  if(!phaseIntact()||typeof binding!=='string'||!/^[0-9a-f]{32}$/.test(binding)||
     !constants||Object.keys(constants).sort().join(',')!=='MoveState.DYING,MoveState.IDLE'||
     constants['MoveState.IDLE']!==1||constants['MoveState.DYING']!==10||!enumIntact(enumeration,constants)||
     phaseBinding&&(phaseBinding!==binding||phaseEnum!==enumeration))return false;
  phaseEnum=enumeration;phaseConstants={...constants};phaseBinding=binding;return true;
 }}
});return observe;})()'''


class PokiGameSampler:
    def __init__(self, client, unique_context):
        if type(unique_context) is not str or not 1 <= len(unique_context) <= 256:
            raise ValueError('Missing unique game context')
        self.client=client
        self.unique_context=unique_context
        self.phase_model=None
        self.diagnostics=False
        self.lookup_strategy='native'
        self.group='pen-game-observer-'+uuid.uuid4().hex
        self.closed=False
        try:
            result=client.call('Runtime.evaluate',dict(expression=CREATE_SAMPLER,
                uniqueContextId=unique_context,objectGroup=self.group,silent=True))
            remote=result.get('result',{})
            if 'exceptionDetails' in result or remote.get('type')!='function' or not remote.get('objectId'):
                raise RuntimeError('Game observer target is not ready')
            self.object_id=remote['objectId']
        except BaseException:
            self.close()
            raise

    def sample(self):
        if self.closed:raise RuntimeError('Game observer is closed')
        began=time.monotonic()
        response=self.client.call('Runtime.callFunctionOn',dict(objectId=self.object_id,
            functionDeclaration='function() { return this(); }',returnByValue=True,silent=True))
        value=response.get('result',{}).get('value')
        if 'exceptionDetails' in response or type(value) is not dict:
            raise RuntimeError('Game observer context was destroyed or replaced')
        cost=value.get('observerMs')
        if type(cost) not in (int,float) or not math.isfinite(cost) or cost<0:
            raise RuntimeError('Missing observer cost')
        if self.diagnostics:
            stages=value.get('observerBreakdown')
            timing=('setup_ms','scan_ms','phase_ms','result_ms')
            counters=('visited','position_queries','mesh_cache_hits','ray_queries')
            fields={'version',*timing,*counters,'rect_refreshed','tutorial_lookup_ms','rect_ms',
                'lookup_strategy','lookup_complete','lookup_match','lookup_order','native_lookup_ms',
                'iterative_lookup_ms','lookup_visited','lookup_stack_peak'}
            if type(stages) is not dict or set(stages)!=fields or type(stages.get('version')) is not int or stages['version']!=2 or any(
                    type(stages.get(key)) not in (int,float) or not math.isfinite(stages[key]) or stages[key]<0
                    for key in timing) or any(type(stages.get(key)) is not int or stages[key]<0 for key in counters) or \
                    type(stages.get('rect_refreshed')) is not bool or any(
                        type(stages.get(key)) not in (int,float) or not math.isfinite(stages[key]) or
                        not 0<=stages[key]<=stages['setup_ms'] for key in ('tutorial_lookup_ms','rect_ms')) or \
                    stages['position_queries']>stages['visited'] or stages['mesh_cache_hits']>stages['position_queries'] or \
                    stages['ray_queries']>25 or (not stages['rect_refreshed'] and stages['rect_ms']!=0) or not math.isclose(
                        sum(stages[key] for key in timing),cost,abs_tol=1e-6,rel_tol=0):
                raise RuntimeError('Invalid observer timing breakdown')
            mode=stages.get('lookup_strategy')
            expected_times=('native_lookup_ms','iterative_lookup_ms') if mode=='verify' else (
                ('native_lookup_ms',) if mode=='native' else ('iterative_lookup_ms',))
            if mode!=self.lookup_strategy or stages.get('lookup_complete') is not True or any(
                    type(stages.get(key)) not in (int,float) or not math.isfinite(stages[key]) or stages[key]<0
                    for key in expected_times) or sum(stages[key] for key in expected_times)>stages['tutorial_lookup_ms']+1e-6:
                raise RuntimeError('Invalid tutorial lookup evidence')
            if any(stages.get(key) is not None for key in
                    ('native_lookup_ms','iterative_lookup_ms') if key not in expected_times) or \
                    mode=='native' and any(stages.get(key) is not None for key in ('lookup_visited','lookup_stack_peak')):
                raise RuntimeError('Unexpected tutorial lookup data')
            if mode=='verify':
                if stages.get('lookup_match') is not True or stages.get('lookup_order') not in ('native-first','iterative-first'):
                    raise RuntimeError('Tutorial lookup mismatch')
            elif stages.get('lookup_match') is not None or stages.get('lookup_order') is not None:
                raise RuntimeError('Unexpected tutorial lookup comparison')
            if mode!='native' and any(type(stages.get(key)) is not int or not 1<=stages[key]<=65536
                    for key in ('lookup_visited','lookup_stack_peak')):
                raise RuntimeError('Invalid tutorial lookup work bounds')
        elif value.get('observerBreakdown') is not None:
            raise RuntimeError('Unexpected observer instrumentation state')
        value['observerRpcMs']=(time.monotonic()-began)*1000
        return value

    def set_diagnostics(self,enabled):
        if self.closed:raise RuntimeError('Game observer is closed')
        if type(enabled) is not bool:raise ValueError('Invalid observer diagnostics mode')
        reply=self.client.call('Runtime.callFunctionOn',dict(objectId=self.object_id,
            functionDeclaration='function(enabled){return this.setObserverDiagnostics(enabled)}',
            arguments=[dict(value=enabled)],returnByValue=True,silent=True))
        if reply.get('exceptionDetails') or reply.get('result',{}).get('value') is not enabled:
            raise RuntimeError('Observer diagnostics acknowledgement failed')
        self.diagnostics=enabled
        if not enabled:self.lookup_strategy='native'

    def set_tutorial_lookup(self,strategy):
        if self.closed:raise RuntimeError('Game observer is closed')
        if not self.diagnostics or strategy not in ('native','iterative','verify'):
            raise ValueError('Tutorial lookup experiments require observer diagnostics')
        reply=self.client.call('Runtime.callFunctionOn',dict(objectId=self.object_id,
            functionDeclaration='function(strategy){return this.setTutorialLookup(strategy)}',
            arguments=[dict(value=strategy)],returnByValue=True,silent=True))
        if reply.get('exceptionDetails') or reply.get('result',{}).get('value')!=strategy:
            raise RuntimeError('Tutorial lookup experiment acknowledgement failed')
        self.lookup_strategy=strategy

    def bind_phase(self,session):
        if self.closed:raise RuntimeError('Game observer is closed')
        if self.phase_model is not None:
            if self.phase_model.session!=session:raise RuntimeError('Game observer session changed')
            return self.phase_model
        from poki_phase_model import bind_sampler_phase
        self.phase_model=bind_sampler_phase(self,session)
        return self.phase_model

    def close(self):
        if not self.closed:
            self.closed=True
            self.client.call('Runtime.releaseObjectGroup',dict(objectGroup=self.group))

import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import vm from 'node:vm'
const script=readFileSync(new URL('./fixtures/display-power.js',import.meta.url),'utf8')
let now=0,id=0,draws=0,lost=false,removed=0
const frames=new Map(),listeners=new Map()
const gl={RENDERER:1,COLOR_BUFFER_BIT:2,clearColor(){},clear(){draws++},getParameter(){return 'Mali-G52'},
  isContextLost:()=>lost,getExtension(name){return name==='WEBGL_lose_context'?{loseContext(){lost=true}}:null}}
const document={hidden:false,visibilityState:'visible',body:{append(){}},createElement:()=>({style:{},getContext:()=>gl,remove(){removed++}}),
  addEventListener(name,callback){listeners.set(name,callback)},removeEventListener(name){listeners.delete(name)}}
const context=vm.createContext({window:{},document,performance:{now:()=>now},
  requestAnimationFrame(callback){frames.set(++id,callback);return id},cancelAnimationFrame(value){frames.delete(value)},addEventListener(){}})
vm.runInContext(script,context)
const probe=context.window.penDisplayPowerProbe
function tick(){const [key,callback]=frames.entries().next().value;frames.delete(key);now+=16;callback()}
tick();tick();assert.equal(draws,2)
for(let i=0;i<100;i++)assert.equal(probe.sample().frames,2)
assert.equal(draws,2,'Read-only sample must not cause rendering')
document.hidden=true;document.visibilityState='hidden';listeners.get('visibilitychange')()
assert.equal(probe.sample().hidden,true);assert.equal(probe.sample().visibility.length,2)
tick();assert.equal(probe.sample().frames,3,'Probe observes scheduling, never invents browser throttling')
now=60000;tick();assert.equal(probe.sample().active,false);assert.equal(draws,3)
assert.equal(frames.size,0);assert.equal(listeners.size,0);assert.equal(removed,1)
probe.stop();assert.equal(removed,1)
console.log('Display power fixture: sampling is read-only, bounded RAF, visibility, context state and idempotent cleanup; mocked WebGL, not device PM.')

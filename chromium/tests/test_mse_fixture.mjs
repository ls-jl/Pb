// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const source=[...readFileSync(new URL('./fixtures/mse-seat.html',import.meta.url),'utf8').matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1];
function fixture({supported=true,deferFirst=false,search='?mse=1',format='NV12'}={}){
  const sources=[],fetches=[],sizes=[],revoked=[],callbacks=new Map(),timers=[];
  let serial=0,delayed,closedFrames=0;
  const ranges={length:1,start:()=>.033333,end:()=>36.033333};
  class Buffer extends EventTarget{
    updating=false;timestampOffset=0;buffered=ranges;
    appendBuffer(bytes){
      assert.equal(this.updating,false);this.updating=true;sizes.push(bytes.byteLength);
      const done=()=>{this.updating=false;this.dispatchEvent(new Event('updateend'));};
      if(deferFirst&&!delayed){delayed=done;deferFirst=false;}else queueMicrotask(done);
    }
  }
  class MediaSource extends EventTarget{
    readyState='closed';
    static isTypeSupported(mime){assert.equal(mime,new URLSearchParams(search).get('codec')==='hevc'?
      'video/mp4; codecs="hev1.1.6.L93.B0"':'video/mp4; codecs="avc1.64001f"');return supported;}
    addSourceBuffer(){this.buffer=new Buffer;return this.buffer;}
    endOfStream(){assert.equal(this.buffer.updating,false);this.readyState='ended';}
  }
  class Video extends EventTarget{
    paused=false;currentTime=0;videoWidth=1280;videoHeight=720;readyState=4;ended=false;seeking=false;error=null;
    seekable=ranges;buffered=ranges;
    pause(){this.paused=true;}async play(){this.paused=false;}
    removeAttribute(){delete this.src;}load(){this.currentTime=0;}
    requestVideoFrameCallback(callback){const id=++serial;callbacks.set(id,callback);return id;}
    cancelVideoFrameCallback(id){callbacks.delete(id);}
    getVideoPlaybackQuality(){return {totalVideoFrames:0,droppedVideoFrames:0};}
  }
  const video=new Video,button={remove(){},getBoundingClientRect:()=>({toJSON:()=>({x:80,y:70,width:240,height:72})})},window={};
  class VideoFrame {
    format=format;visibleRect={width:video.videoWidth,height:video.videoHeight};timestamp=Math.round(video.currentTime*1000000);
    allocationSize({rect}){return format==='NV12'?rect.width*36:rect.width*24*4;}
    async copyTo(bytes,{rect}){bytes.fill(7);return format==='NV12'?
      [{offset:0,stride:rect.width},{offset:rect.width*24,stride:rect.width}]:[{offset:0,stride:rect.width*4}];}
    close(){closedFrames++;}
  }
  const URL={createObjectURL(media){sources.push(media);queueMicrotask(()=>{media.readyState='open';media.dispatchEvent(new Event('sourceopen'));});return 'blob:fixture/'+sources.length;},
    revokeObjectURL(value){revoked.push(value);}};
  async function fetch(url,{signal,credentials}){
    assert.equal(credentials,'omit');assert(!signal.aborted);fetches.push(url);
    let used=false;
    return {ok:true,body:{getReader:()=>({
      async read(){if(signal.aborted)throw Error('aborted');if(used)return {done:true};used=true;return {done:false,value:new Uint8Array(70000)};},
      releaseLock(){},
    })}};
  }
  vm.runInNewContext(source,{window,location:{search},URLSearchParams,MediaSource,VideoFrame,URL,AbortController,
    document:{querySelector:selector=>selector==='video'?video:button},fetch,
    setTimeout:(_callback,delay)=>{timers.push(delay);return timers.length;},clearTimeout(){},addEventListener(){}});
  async function settled(){for(let count=0;count<20;++count){await new Promise(setImmediate);if(window.mseResult().appended.length===3)return;}assert.fail('Fixture did not append');}
  return {window,video,button,sources,fetches,sizes,revoked,callbacks,timers,settled,late:()=>delayed?.(),closedFrames:()=>closedFrames};
}

assert.throws(()=>fixture({search:'?mse=0'}),/Explicit/);
assert.throws(()=>fixture({search:'?mse=1&codec=invalid'}),/Invalid MSE codec/);
for(const cycles of ['0','11','NaN','01'])assert.throws(()=>fixture({search:'?mse=1&cycles='+cycles}),/Invalid bounded/);
const test=fixture();
await assert.rejects(test.window.mseFrameSample(),/No active/);
assert.throws(()=>test.window.mseAction('low'),/Inactive/);
test.button.onclick({isTrusted:true});await test.settled();
const state=test.window.mseResult();
assert.equal(state.codec,'h264');assert.equal(state.button.width,240);
assert.equal(state.trusted,true);assert.equal(state.epoch,1);assert.equal(state.chunks,6);assert.equal(state.bytes,210000);
assert.equal(state.readyState,'ended');assert.equal(test.timers[0],90000);
test.window.mseAction('pause');assert.equal(test.window.mseResult().paused,true);
test.window.mseAction('resume');assert.equal(test.window.mseResult().paused,false);
assert.deepEqual(test.fetches,['/mse-720.mp4','/mse-360.mp4','/mse-720.mp4']);
assert(test.sizes.every(size=>size<=65536));assert.equal(test.sources[0].buffer.mode,'segments');
const stale=[...test.callbacks.values()][0];test.window.mseAction('restart');await test.settled();stale();
assert.equal(test.window.mseResult().epoch,2);assert.equal(test.window.mseResult().frames,0);assert.equal(test.callbacks.size,1);
assert.equal(test.revoked.length,1);test.window.mseAction('low');assert.equal(test.video.currentTime,13);
assert.throws(()=>test.window.mseAction('unknown'),/Unknown/);
const releaseFrame=[...test.callbacks.values()][0];
test.window.mseAction('release');releaseFrame();
assert.equal(test.window.mseResult().epoch,3);assert.equal(test.window.mseResult().readyState,'none');
assert.equal(test.window.mseResult().paused,true);assert.equal(test.callbacks.size,0);
test.window.mseAction('restart');await test.settled();assert.equal(test.window.mseResult().epoch,4);
const repeated=fixture({search:'?mse=1&cycles=10'});repeated.button.onclick({isTrusted:true});await repeated.settled();
assert.equal(repeated.timers[0],270000);
const cancelled=fixture({deferFirst:true});cancelled.button.onclick({isTrusted:true});await new Promise(setImmediate);
cancelled.window.mseAction('restart');await cancelled.settled();cancelled.late();await new Promise(setImmediate);
assert.equal(cancelled.window.mseResult().error,'');assert.equal(cancelled.window.mseResult().epoch,2);
assert.equal(cancelled.window.mseResult().bytes,210000);
const refused=fixture({supported:false});refused.button.onclick({isTrusted:true});
assert.equal(refused.fetches.length,0);assert.equal(refused.window.mseResult().finished,true);
const frames=fixture();frames.button.onclick({isTrusted:true});await frames.settled();
const picture=await frames.window.mseFrameSample();assert.equal(picture.width,1280);assert.equal(picture.header.bytes.length,46080);
assert.equal(frames.closedFrames(),1);
const pending=frames.window.mseFrameSample();frames.window.mseAction('release');
await assert.rejects(pending,/Stale MSE picture/);assert.equal(frames.closedFrames(),2);
const wrongFormat=fixture({format:'RGBA'});wrongFormat.button.onclick({isTrusted:true});await wrongFormat.settled();
await assert.rejects(wrongFormat.window.mseFrameSample(),/CPU NV12/);assert.equal(wrongFormat.closedFrames(),1);
const hevc=fixture({search:'?mse=1&codec=hevc'});hevc.button.onclick({isTrusted:true});await hevc.settled();
assert.equal(hevc.window.mseResult().codec,'hevc');assert.equal(hevc.window.mseResult().appended.length,3);
const hevcGpu=fixture({search:'?mse=1&codec=hevc',format:'BGRX'});hevcGpu.button.onclick({isTrusted:true});await hevcGpu.settled();
const gpuPicture=await hevcGpu.window.mseFrameSample();assert.equal(gpuPicture.format,'BGRX');
assert.equal(gpuPicture.width,1280);assert.equal(gpuPicture.header.rect.width,320);
assert.equal(gpuPicture.header.planes.length,1);assert.equal(hevcGpu.closedFrames(),1);
const order=fixture({search:'?mse=1&codec=hevc'});order.button.onclick({isTrusted:true});await order.settled();
function present(time){const [id,callback]=[...order.callbacks][0];order.callbacks.delete(id);callback(0,{mediaTime:time});}
present(1);present(1.1);assert.equal(order.window.mseResult().presentation.backwards,0);
present(1.05);assert.equal(order.window.mseResult().presentation.backwards,1);
order.window.mseAction('back');present(0);present(0.1);present(0.2);
assert.equal(order.window.mseResult().presentation.backwards,1);
present(NaN);assert.equal(order.window.mseResult().presentation.invalid,1);
console.log('MSE fixture protocol only: incremental segments, bounded cycles, release, source epochs and stale append/frame cancellation passed');

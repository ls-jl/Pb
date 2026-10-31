import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const calls=[];
const gl={createShader:()=>({}),shaderSource(){},compileShader(){},getShaderParameter:()=>true,
  createProgram:()=>({}),attachShader(){},linkProgram(){},useProgram(){},getProgramParameter:()=>true,
  createBuffer:()=>({}),bindBuffer(){},bufferData(){},getAttribLocation:()=>0,
  enableVertexAttribArray(){},vertexAttribPointer(){},getUniformLocation:()=>0,uniform1f(){},
  drawArrays(){calls.push('draw');},finish(){calls.push('finish');},getError:()=>0,
  readPixels(x,y,w,h,format,type,pixel){calls.push('read');pixel.set([51,153,230,255]);}};
const context=vm.createContext({window:{},performance:{now:()=>1000}});
vm.runInContext(fs.readFileSync(new URL('./fixtures/webgl-scene.js',import.meta.url),'utf8'),context);
const draw=context.window.createPenScene({clientWidth:960,clientHeight:234,getContext:()=>gl});
assert.equal(draw.check().error,0);
assert.deepEqual(calls,['draw','finish','read']);
console.log('WebGL probe redraws after presentation before checking pixels');

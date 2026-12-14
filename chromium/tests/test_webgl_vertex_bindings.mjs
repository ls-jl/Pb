// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import vm from 'node:vm';

const html = readFileSync(new URL('./fixtures/webgl-vertex-bindings.html',import.meta.url),'utf8');
const source = html.match(/<script>([\s\S]*?)<\/script>/)[1];

function fixture(fault = '') {
  const states = [];
  function context(api) {
    const state = {draws:0,uploads:0,orphans:0,pointers:0,reads:0,deleted:0,pixel:[0,0,0,255]};
    states.push(state);
    let bound, current, error = 0;
    const makeVAO = () => ({attributes:[]});
    const defaults = makeVAO(); current = defaults;
    const gl = {
      NO_ERROR:0,INVALID_OPERATION:1282,VERTEX_SHADER:1,FRAGMENT_SHADER:2,COMPILE_STATUS:3,LINK_STATUS:4,
      ARRAY_BUFFER:5,DYNAMIC_DRAW:6,STATIC_DRAW:7,FLOAT:8,UNSIGNED_BYTE:9,RGBA:10,
      TRIANGLES:11,COLOR_BUFFER_BIT:12,DITHER:13,
      createShader:() => ({}),shaderSource(){},compileShader(){},
      getShaderParameter:() => fault !== 'compile',getShaderInfoLog:() => 'fixture_compile',
      createProgram:() => ({}),attachShader(){},bindAttribLocation(){},linkProgram(){},
      getProgramParameter:() => true,getProgramInfoLog:() => '',useProgram(){},viewport(){},disable(){},
      createBuffer:() => ({}),bindBuffer:(_,value) => { bound = value; },
      bufferData(_,value) {
        assert.ok(bound);
        if (typeof value === 'number') {
          if (value) {
            ++state.orphans;
            assert.notEqual(current.attributes[0].buffer,bound,'Orphan while the other VAO is current');
          }
          bound.bytes = new Uint8Array(value);
        } else { ++state.uploads; bound.bytes = new Uint8Array(value); }
      },
      bufferSubData(_,offset,bytes) {
        assert.equal(offset,0); assert.ok(bound.bytes.length > 0);
        if (fault !== 'orphan_upload') bound.bytes.set(bytes,offset);
      },
      vertexAttribPointer(index,size,type,normalized,stride,offset) {
        ++state.pointers;
        assert.ok(bound);
        current.attributes[index] = {enabled:current.attributes[index]?.enabled,buffer:bound,size,type,normalized,stride,offset};
      },
      enableVertexAttribArray(index) { current.attributes[index].enabled = true; },
      createVertexArray:makeVAO,bindVertexArray:value => { current = value || defaults; },
      deleteVertexArray:() => { ++state.deleted; },
      getExtension(name) {
        assert.equal(name,'OES_vertex_array_object');
        if (fault === 'no_vao') return null;
        return {createVertexArrayOES:gl.createVertexArray,bindVertexArrayOES:gl.bindVertexArray,
          deleteVertexArrayOES:gl.deleteVertexArray};
      },
      clearColor(){},clear() { state.pixel = [0,0,0,255]; },
      drawArrays(mode,first,count) {
        assert.equal(mode,gl.TRIANGLES); assert.equal(first,0); assert.equal(count,3);
        ++state.draws;
        const [p,c,inactive] = current.attributes;
        assert.ok(p.enabled && c.enabled && inactive.enabled);
        assert.equal(inactive.offset,256); assert.equal(inactive.buffer.bytes.length,0);
        if (fault === 'inactive_rejected') { error = gl.INVALID_OPERATION; return; }
        if (p.buffer.bytes.length === 0) {
          if (fault === 'accepted_empty') return;
          error = gl.INVALID_OPERATION;
          if (fault === 'invalid_writes') state.pixel = [255,255,255,255];
          return;
        }
        assert.ok(p.offset > 0 && c.offset > p.offset);
        assert.equal(c.type,gl.UNSIGNED_BYTE); assert.equal(c.normalized,true);
        const data = new DataView(p.buffer.bytes.buffer);
        const coordinates = [-1,-1,3,-1,-1,3];
        const valid = coordinates.every((value,index) =>
          data.getFloat32(p.offset + Math.floor(index / 2) * p.stride + index % 2 * 4,true) === value);
        state.pixel = valid ? Array.from(c.buffer.bytes.slice(c.offset,c.offset + 4)) : [0,0,0,255];
        if (fault === 'draw_error') error = gl.INVALID_OPERATION;
      },
      readPixels(x,y,w,h,format,type,pixel) {
        assert.deepEqual([x,y,w,h,format,type],[16,16,1,1,gl.RGBA,gl.UNSIGNED_BYTE]);
        ++state.reads; pixel.set(fault === 'stale_pixel' ? [0,0,0,255] : state.pixel);
      },
      getError() { const value = error; error = 0; return value; },
      isContextLost:() => fault === 'lost',
      deleteBuffer:() => { ++state.deleted; },deleteShader:() => { ++state.deleted; },
      deleteProgram:() => { ++state.deleted; },
    };
    return gl;
  }
  const listeners = {};
  const result = {};
  const canvases = Object.fromEntries(['webgl1','webgl2'].map(api => [api,{
    getContext(name,options) {
      assert.equal(name,api === 'webgl1' ? 'webgl' : 'webgl2');
      assert.equal(options.antialias,false);
      if (fault === 'no_context' || fault === 'no_webgl2' && api === 'webgl2') return null;
      return context(api);
    },
    addEventListener:(name,callback) => { listeners[api] = callback; },
  }]));
  const sandbox = {document:{getElementById:id => id === 'result' ? result : canvases[id]},
    performance:{now:() => fault === 'timeout' && states.length ? 2000 : 0}};
  sandbox.window = sandbox;
  vm.runInNewContext(source,sandbox);
  return {probe:sandbox.__penVertexProbe,states,listeners,result};
}

test('two independent APIs: exact samples, retained pointers, bounded draws and cleanup',() => {
  const {probe,states,result} = fixture();
  assert.equal(probe.done,true); assert.equal(probe.passed,true,probe.error); assert.equal(probe.error,'');
  assert.deepEqual(JSON.parse(result.textContent),JSON.parse(JSON.stringify(probe)));
  assert.equal(probe.checks.length,2);
  for (const [index,state] of states.entries()) {
    assert.equal(state.draws,20); assert.equal(state.reads,20);
    assert.equal(state.orphans,8); assert.equal(state.uploads,2);
    assert.equal(state.pointers,10,'Orphan/reupload must not reissue attribute pointers');
    assert.equal(state.deleted,9);
    assert.equal(probe.checks[index].activeEmptyError,1282);
    assert.equal(probe.checks[index].validDrawsPassed,true);
    assert.equal(probe.checks[index].status,'passed');
  }
  assert.ok(states.reduce((total,state) => total + state.draws,0) < 64);
});

test('unsupported APIs/extensions are explicit and cannot pass overall',() => {
  for (const fault of ['no_webgl2','no_context','no_vao']) {
    const {probe} = fixture(fault);
    assert.equal(probe.done,true); assert.equal(probe.passed,false);
    assert.ok(probe.checks.some(row => row.status === 'unsupported' && !row.passed));
    assert.notEqual(probe.error,'');
    if (fault === 'no_webgl2') assert.equal(probe.checks[0].passed,true);
  }
});

test('robust empty-buffer fetches may return no error but must preserve pixels and recover',() => {
  const {probe,states} = fixture('accepted_empty');
  assert.equal(probe.passed,true,probe.error);
  for (const [index,state] of states.entries()) {
    assert.equal(probe.checks[index].activeEmptyError,0);
    assert.equal(state.reads,20);
    assert.equal(state.deleted,9);
  }
});

test('wrong pixels, dropped uploads, invalid writes, GL errors and compilation fail closed',() => {
  for (const fault of ['stale_pixel','orphan_upload','invalid_writes','inactive_rejected','draw_error','compile','lost','timeout']) {
    const {probe} = fixture(fault);
    assert.equal(probe.done,true,fault); assert.equal(probe.passed,false,fault);
    assert.ok(probe.checks.some(row => row.status === 'failed'),fault);
    assert.notEqual(probe.error,'',fault);
  }
});

test('context loss after completion revokes success and updates published result',() => {
  const {probe,listeners,result} = fixture();
  listeners.webgl2();
  assert.equal(probe.done,true); assert.equal(probe.passed,false);
  assert.equal(probe.checks[1].status,'failed'); assert.equal(probe.error,'webgl2:context_lost');
  assert.equal(JSON.parse(result.textContent).passed,false);
});

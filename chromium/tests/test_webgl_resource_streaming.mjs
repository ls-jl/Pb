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

const html = readFileSync(new URL('./fixtures/webgl-resource-streaming.html',import.meta.url),'utf8');
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
assert.equal(scripts.length,1);
const source = scripts[0][1];

// This model executes the real fixture orchestration. It does not compile GLSL,
// exercise a browser/driver, or establish hardware acceptance.
function fixture(fault = '', mode = 'verify', uploadMiB = 0) {
  const streaming = mode !== 'verify';
  const state = {created:[],deleted:[],draws:[],reads:0,uploads:[],orphans:[],
    programs:[],pointers:0,integerPointers:0,events:[],errorChecks:[],lost:false,textureUpdates:[],invalidated:[]};
  const bindings = new Map(), bases = new Map(), textures = new Map();
  let currentProgram, vao, activeUnit = 0, pendingError = 0, now = 0;
  let viewport, scissor, scissorEnabled = false;
  let framebuffer = new Uint8Array(32 * 32 * 4);
  const listeners = {}, documentListeners = new Map(), frames = new Map();
  let frameId = 0;
  const make = kind => {
    if (fault === 'create_' + kind) return null;
    const value = {kind,id:state.created.length}; state.created.push(value); return value;
  };
  const bytes = value => new Uint8Array(value.buffer,value.byteOffset,value.byteLength);
  function multiply(matrix, vector) {
    return [0,1,2,3].map(row => vector.reduce((sum,n,col) => sum + matrix[col * 4 + row] * n,0));
  }
  function draw(instances) {
    if (streaming) return streamDraw(instances);
    assert.equal(state.reads,0,'No readback between application draws');
    assert.equal(state.errorChecks.length,1,'Only the setup getError may precede batch draws');
    assert.equal(state.draws.length < 128,true);
    assert.equal(currentProgram,state.programs[state.draws.length % 2]);
    assert.ok(scissorEnabled);
    assert.equal(vao.element,bindings.get(gl.ELEMENT_ARRAY_BUFFER));
    assert.equal(vao.attributes.length,2);
    const [position, boneIndex] = vao.attributes;
    assert.equal(position.buffer,bindings.get(gl.ARRAY_BUFFER));
    assert.deepEqual([position.size,position.type,position.stride,position.offset,position.enabled],
      [2,gl.FLOAT,12,0,true]);
    assert.deepEqual([boneIndex.size,boneIndex.type,boneIndex.stride,boneIndex.offset,boneIndex.enabled,boneIndex.integer],
      [1,gl.UNSIGNED_INT,12,8,true,true]);
    assert.equal(position.buffer,boneIndex.buffer);
    assert.equal(position.buffer.data.length,36); assert.equal(vao.element.data.length,6);
    const viewBytes = bases.get(0).data, materialBytes = bases.get(1).data;
    assert.equal(viewBytes.length,560); assert.equal(materialBytes.length,272);
    const view = new Float32Array(viewBytes.buffer), material = new Float32Array(materialBytes.buffer);
    assert.ok(view.slice(0,64).every(n => n === 0));
    assert.ok(view.slice(80,136).every(n => n === 0));
    assert.deepEqual(Array.from(view.slice(136,140)),[1,1,0,0]);
    assert.ok(material.slice(0,64).every(n => n === 0));
    const uniforms = currentProgram.uniforms;
    assert.deepEqual(Object.keys(uniforms).sort(),['bias','bones','gain','morphs','shift']);
    const bones = textures.get(uniforms.bones), morphs = textures.get(uniforms.morphs);
    assert.deepEqual([bones.width,bones.height,morphs.width,morphs.height],[4,2,3,1]);
    for (const texture of [bones,morphs]) {
      assert.equal(texture.parameters.get(gl.TEXTURE_MIN_FILTER),gl.NEAREST);
      assert.equal(texture.parameters.get(gl.TEXTURE_MAG_FILTER),gl.NEAREST);
      assert.equal(texture.parameters.get(gl.TEXTURE_WRAP_S),gl.CLAMP_TO_EDGE);
      assert.equal(texture.parameters.get(gl.TEXTURE_WRAP_T),gl.CLAMP_TO_EDGE);
    }
    const identity = [1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
    assert.deepEqual(Array.from(bones.data),[...identity,...identity]);
    assert.ok(morphs.data.every(n => n === 0));
    const vertexData = new DataView(position.buffer.data.buffer);
    const indexData = new Uint16Array(vao.element.data.buffer);
    assert.deepEqual(Array.from(indexData).sort(),[0,1,2]);
    const rgba = Array.from(material.slice(64,68));
    if (currentProgram.alternate) [rgba[0],rgba[2]] = [rgba[2],rgba[0]];
    const color = rgba.map((n,i) => Math.round((n * uniforms.gain + uniforms.bias[i]) * 255));
    const [vx,vy,vw,vh] = viewport, [sx,sy,sw,sh] = scissor;
    const drawIndex = state.draws.length;
    assert.deepEqual(viewport,[(drawIndex % 16) * 2,Math.floor(drawIndex / 16) * 2,2,2]);
    assert.deepEqual(scissor,viewport);
    for (let instance = 0; instance < instances; ++instance) {
      const points = Array.from(indexData,index => {
        const bone = vertexData.getUint32(index * 12 + 8,true);
        assert.ok(bone === 0 || bone === 1);
        const p = [vertexData.getFloat32(index * 12,true) * view[136] + uniforms.shift[0] + instance * 0.03125,
          vertexData.getFloat32(index * 12 + 4,true) * view[137] + uniforms.shift[1] + instance * 0.03125,0,1];
        const clip = multiply(view.slice(64,80),multiply(bones.data.slice(bone * 16,bone * 16 + 16),p));
        for (let i = 0; i < 4; ++i) clip[i] += morphs.data[index * 4 + i];
        assert.equal(clip[3],1);
        return [vx + (clip[0] + 1) * vw / 2,vy + (clip[1] + 1) * vh / 2];
      });
      const edge = (a,b,x,y) => (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]);
      for (let y = sy; y < sy + sh; ++y) for (let x = sx; x < sx + sw; ++x) {
        if (points.every((p,i) => edge(p,points[(i + 1) % 3],x + 0.5,y + 0.5) >= 0))
          framebuffer.set(color,(y * 32 + x) * 4);
      }
    }
    state.draws.push({program:currentProgram.id,instances,viewport:[...viewport]});
    state.events.push('draw');
    if (fault === 'draw_error' && state.draws.length === 17) pendingError = gl.INVALID_OPERATION;
    if (fault === 'lost' && state.draws.length === 17) state.lost = true;
    if (fault === 'loss_event' && state.draws.length === 17) listeners.webglcontextlost();
    if (fault === 'timeout' && state.draws.length === 17) now = 5000;
  }
  function streamDraw(instances) {
    const index = state.draws.length % 64;
    assert.equal(instances,index % 2 ? 2 : 1);
    assert.deepEqual(viewport,[(index % 8)*8,Math.floor(index/8)*8,8,8]);
    assert.deepEqual(scissor,viewport);
    const [position,boneIndex] = vao.attributes;
    assert.equal(position.buffer,boneIndex.buffer);
    assert.equal(boneIndex.integer,true);
    const vertices = new DataView(position.buffer.data.buffer);
    assert.deepEqual([0,1,2].map(i => vertices.getFloat32(i*12,true)),[-2,6,-2]);
    assert.deepEqual([0,1,2].map(i => vertices.getFloat32(i*12+4,true)),[-2,-2,6]);
    const bone = vertices.getUint32(8,true);
    assert.ok([0,1,2].every(i => vertices.getUint32(i*12+8,true)===bone));
    const view = new Float32Array(bases.get(0).data.buffer);
    const material = new Float32Array(bases.get(1).data.buffer);
    const uniforms = currentProgram.uniforms;
    const bones = textures.get(uniforms.bones), morphs = textures.get(uniforms.morphs);
    assert.ok([0,1,2].every(i => morphs.data[i*4]===morphs.data[0]));
    let color = Array.from(material.slice(64,68));
    if (currentProgram.alternate) [color[0],color[2]]=[color[2],color[0]];
    color = color.map((n,i) => Math.round((n*uniforms.gain+uniforms.bias[i]+
      [view[76],bones.data[bone*16+12],morphs.data[0],0][i])*255));
    const [x,y,w,h] = viewport;
    for(let j=y;j<y+h;++j) for(let i=x;i<x+w;++i) framebuffer.set(color,(j*64+i)*4);
    state.draws.push({program:currentProgram.id,instances,viewport:[...viewport]});
    state.events.push('draw');
  }
  const gl = {};
  const constants = ['VERTEX_SHADER','FRAGMENT_SHADER','COMPILE_STATUS','LINK_STATUS','ARRAY_BUFFER',
    'ELEMENT_ARRAY_BUFFER','UNIFORM_BUFFER','DYNAMIC_DRAW','FLOAT','UNSIGNED_INT','UNSIGNED_SHORT',
    'UNSIGNED_BYTE','RGBA','RGBA32F','TEXTURE0','TEXTURE_2D','TEXTURE_MIN_FILTER','TEXTURE_MAG_FILTER',
    'TEXTURE_WRAP_S','TEXTURE_WRAP_T','NEAREST','CLAMP_TO_EDGE','DITHER','BLEND','DEPTH_TEST',
    'SCISSOR_TEST','COLOR_BUFFER_BIT','TRIANGLES','UNIFORM_BLOCK_DATA_SIZE','UNIFORM_OFFSET',
    'UNIFORM_MATRIX_STRIDE','UNIFORM_IS_ROW_MAJOR','COPY_WRITE_BUFFER'];
  constants.forEach((name,index) => { gl[name] = index + 1; });
  Object.assign(gl,{NO_ERROR:0,INVALID_OPERATION:1282,INVALID_INDEX:0xffffffff,
    createShader:() => make('Shader'),
    shaderSource(shader,text) { shader.source = text; },compileShader(){},
    getShaderParameter:() => fault !== 'compile',getShaderInfoLog:() => 'injected_compile',
    createProgram() {
      const value = make('Program');
      if (value) { value.shaders = []; value.uniforms = {}; state.programs.push(value); }
      return value;
    },
    attachShader(program,shader) { program.shaders.push(shader); },
    linkProgram(program) { program.alternate = program.shaders.some(s => s.source.includes('color.bgra')); },
    getProgramParameter:() => fault !== 'link',getProgramInfoLog:() => 'injected_link',
    useProgram(value) { currentProgram = value; },
    getUniformBlockIndex:(_,name) => fault === 'block' ? gl.INVALID_INDEX : name === 'View' ? 0 : 1,
    getActiveUniformBlockParameter(_,block,parameter) {
      assert.equal(parameter,gl.UNIFORM_BLOCK_DATA_SIZE);
      return fault === 'block_size' ? 544 : block === 0 ? (fault === 'size_552' ? 552 : 560) : 272;
    },
    uniformBlockBinding(_,block,binding) { assert.equal(block,binding); },
    getUniformIndices(_,names) {
      assert.deepEqual(Array.from(names),['viewMatrix','viewExtent','materialColor']);
      return fault === 'uniform_indices' ? [0,1,gl.INVALID_INDEX] : [0,1,2];
    },
    getActiveUniforms(_,indices,parameter) {
      if (parameter === gl.UNIFORM_OFFSET) return fault === 'offsets' ? [0,544,256] : [256,544,256];
      assert.deepEqual(Array.from(indices),[0]);
      if (parameter === gl.UNIFORM_MATRIX_STRIDE) return [fault === 'stride' ? 4 : 16];
      assert.equal(parameter,gl.UNIFORM_IS_ROW_MAJOR); return [fault === 'row_major'];
    },
    getUniformLocation:(program,name) => fault === 'uniform' ? null : {program,name},
    uniform1i(location,value) { assert.equal(location.program,currentProgram); currentProgram.uniforms[location.name] = value; },
    uniform1f(location,value) { gl.uniform1i(location,value); },
    uniform2f(location,...value) { gl.uniform1i(location,value); },
    uniform4f(location,...value) { gl.uniform1i(location,value); },
    createVertexArray:() => make('VertexArray'),bindVertexArray(value) { vao = value; },
    createBuffer:() => make('Buffer'),
    bindBuffer(target,value) {
      bindings.set(target,value);
      if (vao && target === gl.ELEMENT_ARRAY_BUFFER) vao.element = value;
    },
    bufferData(target,value,usage) {
      assert.equal(usage,gl.DYNAMIC_DRAW); assert.equal(typeof value,'number');
      const buffer = bindings.get(target); assert.ok(buffer);
      buffer.data = new Uint8Array(value);
      state.orphans.push({target,bytes:value,afterDraw:state.draws.length});
    },
    bufferSubData(target,offset,data) {
      assert.equal(offset,0); const buffer = bindings.get(target); assert.ok(buffer);
      assert.equal(buffer.data.length,data.byteLength);
      if (!(fault === 'dropped_upload' && target === gl.UNIFORM_BUFFER && buffer === bases.get(1)))
        buffer.data.set(bytes(data),offset);
      state.uploads.push({target,bytes:data.byteLength,afterDraw:state.draws.length});
      if (fault === 'upload_error' && state.uploads.length === 1) pendingError = gl.INVALID_OPERATION;
    },
    getBufferSubData(target,offset,data) {
      assert.equal(target,gl.COPY_WRITE_BUFFER);
      data.set(bindings.get(target).data.subarray(offset,offset+data.byteLength));
      if (fault === 'retained_upload_corrupt') data[0] ^= 255;
    },
    bindBufferBase(target,index,value) { assert.equal(target,gl.UNIFORM_BUFFER); bases.set(index,value); },
    vertexAttribPointer(index,size,type,normalized,stride,offset) {
      assert.equal(normalized,false); ++state.pointers;
      vao.attributes ??= []; vao.attributes[index] = {buffer:bindings.get(gl.ARRAY_BUFFER),size,type,stride,offset};
    },
    vertexAttribIPointer(index,size,type,stride,offset) {
      ++state.integerPointers;
      vao.attributes[index] = {buffer:bindings.get(gl.ARRAY_BUFFER),size,type,stride,offset,integer:true};
    },
    enableVertexAttribArray(index) { vao.attributes[index].enabled = true; },
    createTexture:() => make('Texture'),activeTexture(unit) { activeUnit = unit - gl.TEXTURE0; },
    bindTexture(target,value) { assert.equal(target,gl.TEXTURE_2D); textures.set(activeUnit,value); },
    texParameteri(target,parameter,value) {
      assert.equal(target,gl.TEXTURE_2D); const texture = textures.get(activeUnit);
      texture.parameters ??= new Map(); texture.parameters.set(parameter,value);
    },
    texImage2D(target,level,internal,width,height,border,format,type,data) {
      assert.deepEqual([target,level,internal,border,format,type],[gl.TEXTURE_2D,0,gl.RGBA32F,0,gl.RGBA,gl.FLOAT]);
      assert.equal(data.length,width * height * 4);
      Object.assign(textures.get(activeUnit),{width,height,data:new Float32Array(data)});
    },
    texSubImage2D(target,level,x,y,width,height,format,type,data) {
      assert.deepEqual([target,level,x,y,format,type],[gl.TEXTURE_2D,0,0,0,gl.RGBA,gl.FLOAT]);
      const texture=textures.get(activeUnit);
      assert.deepEqual([texture.width,texture.height],[width,height]);
      if (fault !== 'stale_texture' || state.draws.length < 64) texture.data.set(data);
      state.textureUpdates.push({unit:activeUnit,afterDraw:state.draws.length});
    },
    getExtension(name) {
      assert.equal(name,'WEBGL_lose_context');
      if(fault === 'no_restore') return null;
      return {
        loseContext() {
          state.lost=true;
          state.invalidated.push(...state.created.filter(value=>!state.deleted.includes(value)&&!state.invalidated.includes(value)));
          listeners.webglcontextlost({preventDefault(){state.preventedLoss=true;}});
        },
        restoreContext() {
          if(fault==='restore_timeout')return;
          state.lost=false;listeners.webglcontextrestored();
        },
      };
    },
    disable(capability) { if (capability === gl.SCISSOR_TEST) scissorEnabled = false; },
    enable(capability) { assert.equal(capability,gl.SCISSOR_TEST); scissorEnabled = true; },
    viewport(...value) { viewport = value; },scissor(...value) { scissor = value; },
    clearColor(...value) { assert.deepEqual(value,[0,0,0,1]); },
    clear(mask) {
      assert.equal(mask,gl.COLOR_BUFFER_BIT); assert.equal(scissorEnabled,false);
      if(streaming)framebuffer=new Uint8Array(64*64*4);
      framebuffer.fill(0); for (let i = 3; i < framebuffer.length; i += 4) framebuffer[i] = 255;
      if (fault === 'setup_error') pendingError = gl.INVALID_OPERATION;
    },
    drawElements(mode,count,type,offset) {
      assert.deepEqual([mode,count,type,offset],[gl.TRIANGLES,3,gl.UNSIGNED_SHORT,0]); draw(1);
    },
    drawElementsInstanced(mode,count,type,offset,instances) {
      assert.deepEqual([mode,count,type,offset,instances],[gl.TRIANGLES,3,gl.UNSIGNED_SHORT,0,2]); draw(instances);
    },
    readPixels(x,y,width,height,format,type,pixels) {
      if(streaming) {
        assert.deepEqual([x,y,width,height,format,type],[0,0,64,64,gl.RGBA,gl.UNSIGNED_BYTE]);
        ++state.reads;pixels.set(framebuffer);
        if(fault==='wrong_pixel')pixels[0]^=255;
        return;
      }
      assert.deepEqual([x,y,width,height,format,type],[0,0,32,32,gl.RGBA,gl.UNSIGNED_BYTE]);
      assert.equal(state.draws.length,128); assert.equal(state.reads,0);
      ++state.reads; state.events.push('read'); pixels.set(framebuffer);
      if (fault === 'wrong_pixel') pixels[0] ^= 255;
      if (fault === 'untouched_pixel') pixels[(31 * 32 + 31) * 4] = 255;
      if (fault === 'read_error') pendingError = gl.INVALID_OPERATION;
      if (fault === 'read_timeout') now = 5000;
    },
    getError() {
      state.errorChecks.push([state.draws.length,state.reads,state.deleted.length]);
      const result = pendingError; pendingError = 0; return result;
    },
    isContextLost:() => state.lost,
  });
  for (const kind of ['Shader','Program','VertexArray','Buffer','Texture']) gl['delete' + kind] = value => {
    assert.equal(value.kind,kind); assert.ok(!state.deleted.includes(value));
    assert.ok(!state.invalidated.includes(value),'Old-context objects must not be deleted against the restored context');
    state.deleted.push(value);
    if (fault === 'cleanup_throw' && state.deleted.length === 1) throw Error('injected_delete');
    if (fault === 'cleanup_error') pendingError = gl.INVALID_OPERATION;
  };
  const result = {}, canvas = {
    style:{},
    width:fault === 'canvas_size' ? 31 : 32,height:32,
    addEventListener(name,callback) { listeners[name] = callback; },
    getContext(name,options) {
      assert.equal(name,'webgl2');
      assert.deepEqual(JSON.parse(JSON.stringify(options)),{
        alpha:false,antialias:false,depth:false,stencil:false,preserveDrawingBuffer:mode !== 'stream-perf',
      });
      state.contextOptions = JSON.parse(JSON.stringify(options));
      gl.getContextAttributes = () => fault === 'context_attributes' ? null
        : {...state.contextOptions,preserveDrawingBuffer:fault === 'preservation_mismatch'
          ? !state.contextOptions.preserveDrawingBuffer : state.contextOptions.preserveDrawingBuffer};
      if (fault === 'context_throw') throw Error('injected_context');
      return fault === 'unsupported' ? null : gl;
    },
  };
  const document = {hidden:false,body:{style:{}},getElementById:id => id === 'result' ? result : canvas,
    addEventListener:(name,callback)=>documentListeners.set(name,callback),
    removeEventListener:(name,callback)=>{if(documentListeners.get(name)===callback)documentListeners.delete(name);}};
  const sandbox = {document,performance:{now:() => now},URLSearchParams,
    location:{search:'?mode='+mode+'&uploadMiB='+uploadMiB},innerWidth:64,innerHeight:64,
    setTimeout,clearTimeout,
    requestAnimationFrame:callback=>{frames.set(++frameId,callback);return frameId;},
    cancelAnimationFrame:id=>frames.delete(id)};
  sandbox.window = sandbox;
  const completion=vm.runInNewContext(source,sandbox,{timeout:1000});
  return {probe:sandbox.__penResourceProbe,state,result,listeners,bindings,bases,textures,sandbox,completion,
    async step(delta=16) {
      await Promise.resolve(); now+=delta;
      const first=frames.entries().next();
      if(!first.done){const[id,callback]=first.value;frames.delete(id);callback(now);}
      await Promise.resolve();await Promise.resolve();
    },
    hide(){document.hidden=true;documentListeners.get('visibilitychange')?.();}};
}

function published(run, expected) {
  assert.equal(run.probe.done,true);
  assert.equal(run.probe.status,expected,run.probe.error);
  for (const name of ['passed','failed','unsupported']) assert.equal(run.probe[name],name === expected);
  assert.deepEqual(JSON.parse(run.result.textContent),JSON.parse(JSON.stringify(run.probe)));
  assert.ok(run.state.errorChecks.length <= 4,'getError calls have a fixed, draw-count-independent ceiling');
}

function cleaned(run) {
  assert.deepEqual(run.state.deleted.map(value => value.id),run.state.created.map(value => value.id).reverse());
  for (const value of [...run.bindings.values(),...run.bases.values(),...run.textures.values()]) assert.equal(value,null);
}

test('fake GL orchestration only: 128 streamed draws, one final read, exact cells and cleanup',() => {
  for (const fault of ['', 'size_552']) {
    const run = fixture(fault), {probe,state} = run; published(run,'passed'); cleaned(run);
    assert.equal(probe.error,''); assert.equal(probe.draws,128); assert.equal(probe.pixelsVerified,1024);
    assert.equal(probe.deleted,13); assert.equal(state.created.length,13);
    assert.equal(state.programs.length,2); assert.equal(state.pointers,1); assert.equal(state.integerPointers,1);
    assert.equal(state.reads,1); assert.equal(state.events.at(-1),'read');
    assert.equal(state.uploads.length,128 * 4); assert.equal(state.orphans.length,4 + 64 * 4);
    for (let draw = 0; draw < 128; ++draw) {
      assert.equal(state.draws[draw].instances,draw % 2 ? 2 : 1);
      assert.equal(state.uploads.filter(row => row.afterDraw === draw).length,4);
      const allocations = state.orphans.filter(row => row.afterDraw === draw);
      assert.equal(allocations.length,(draw === 0 ? 4 : 0) + (draw % 2 === 0 ? 4 : 0));
    }
    assert.equal(new Set(state.draws.map(row => row.viewport.join(','))).size,128);
  }
});

test('unavailable WebGL2 is explicit unsupported, not a pass or WebGL1 fallback',() => {
  const run = fixture('unsupported'); published(run,'unsupported');
  assert.equal(run.probe.error,'webgl2_unavailable'); assert.equal(run.state.created.length,0);
  assert.equal(run.state.draws.length,0); assert.equal(run.state.reads,0);
  assert.equal(run.state.errorChecks.length,0);
});

test('actual getError calls occur only at setup, batch, readback and cleanup boundaries',() => {
  const run = fixture(); published(run,'passed');
  assert.deepEqual(run.state.errorChecks,[[0,0,0],[128,0,0],[128,1,0],[128,1,13]]);
  for (const fault of ['draw_error','upload_error']) {
    const failed = fixture(fault); published(failed,'failed'); cleaned(failed);
    assert.equal(failed.probe.error,'batch:gl_error_1282',fault);
    assert.equal(failed.state.draws.length,128,fault);
    assert.equal(failed.state.reads,0,'Sticky batch errors fail before readback');
    assert.deepEqual(failed.state.errorChecks,[[0,0,0],[128,0,0],[128,0,13]]);
  }
  const setup = fixture('setup_error'); published(setup,'failed'); cleaned(setup);
  assert.equal(setup.probe.error,'setup:gl_error_1282');
  assert.deepEqual(setup.state.errorChecks,[[0,0,0],[0,0,13]]);
  assert.equal(setup.state.reads,0);
});

test('malformed setup and allocation/compile/link failures fail closed with partial cleanup',() => {
  for (const fault of ['context_throw','context_attributes','preservation_mismatch','canvas_size','create_Shader','create_Program','create_VertexArray',
    'create_Buffer','create_Texture','compile','link','block','block_size','uniform_indices','offsets',
    'stride','row_major','uniform']) {
    const run = fixture(fault); published(run,'failed');
    assert.notEqual(run.probe.error,'',fault); assert.equal(run.state.draws.length,0,fault);
    assert.equal(run.state.reads,0,fault); cleaned(run);
  }
});

test('wrong/stale pixels, GL errors, context loss and deadlines cannot report success',() => {
  for (const fault of ['wrong_pixel','untouched_pixel','dropped_upload','draw_error','upload_error',
    'read_error','lost','loss_event','timeout','read_timeout','cleanup_throw','cleanup_error']) {
    const run = fixture(fault); published(run,'failed'); cleaned(run);
    assert.notEqual(run.probe.error,'',fault); assert.ok(run.state.draws.length <= 128,fault);
    if (['lost','loss_event','timeout'].includes(fault)) {
      assert.equal(run.state.draws.length,17,fault); assert.equal(run.state.reads,0,fault);
    }
    if (['draw_error','upload_error'].includes(fault)) {
      assert.equal(run.state.draws.length,128,fault); assert.equal(run.state.reads,0,fault);
    }
    if (['wrong_pixel','untouched_pixel','dropped_upload'].includes(fault)) assert.match(run.probe.error,/pixel_byte_/);
    if (fault.endsWith('timeout')) assert.equal(run.probe.error,'time_budget');
  }
});

test('late context-loss event revokes published success without resubmission or allocation',() => {
  const run = fixture(); published(run,'passed');
  run.listeners.webglcontextlost(); published(run,'failed'); cleaned(run);
  assert.equal(run.probe.error,'context_lost'); assert.equal(run.state.draws.length,128);
  assert.equal(run.state.reads,1); assert.equal(run.state.created.length,13);
});

test('standalone original shaders retain WebGL2 semantics and have no premature readback/finish',() => {
  assert.doesNotMatch(html,/<script\b[^>]*\bsrc\s*=|https?:\/\//i);
  assert.doesNotMatch(source,/\bfinish\s*\(|\beval\s*\(|getContext\(['"]webgl['"]/);
  assert.match(source,/layout\(location=1\) in uint boneIndex/);
  assert.match(source,/vertexAttribIPointer\(1,1,gl.UNSIGNED_INT,12,8\)/);
  assert.match(source,/texelFetch\(bones/); assert.match(source,/texelFetch\(morphs/);
  assert.match(source,/layout\(std140\) uniform View/); assert.match(source,/layout\(std140\) uniform Material/);
});

test('continuous actual fixture: texture/UBO generations, known pixels, rebuild and context restore',async()=>{
  const run=fixture('','stream-verify');
  assert.equal(run.probe.phase,'ready');assert.equal(run.sandbox.startResourceProbe(),true);
  assert.equal(run.sandbox.startResourceProbe(),false);
  for(let i=0;i<20&&!run.probe.done;++i){await run.step();if(run.probe.phase==='restoring')await new Promise(resolve=>setTimeout(resolve,40));}
  await run.completion;
  assert.equal(run.probe.status,'passed',run.probe.error);
  assert.equal(run.probe.frame,8);assert.equal(run.probe.restores,1);
  assert.equal(run.probe.contextGeneration,2);assert.ok(run.probe.resourceGeneration>=4);
  assert.equal(run.probe.pixelsVerified,8*64*64);assert.equal(run.state.reads,8);
  assert.equal(run.probe.contextAttributes.preserveDrawingBuffer,true);
  assert.equal(run.probe.draws,8*64);assert.equal(run.state.textureUpdates.length,8*65);
  assert.equal(run.state.deleted.length+run.state.invalidated.length,run.state.created.length);
  assert.equal(run.probe.contextInvalidated,run.state.invalidated.length);
});

test('continuous performance mode submits without readback or forced context loss',async()=>{
  const run=fixture('','stream-perf');
  assert.equal(run.sandbox.startResourceProbe(),true);
  for(let i=0;i<60&&!run.probe.done;++i)await run.step(400);
  await run.completion;
  assert.equal(run.probe.status,'passed',run.probe.error);assert.equal(run.state.reads,0);
  assert.equal(run.probe.pixelsVerified,0);assert.equal(run.probe.restores,0);
  assert.equal(run.probe.performance.readbackEnabled,false);
  assert.equal(run.probe.contextAttributes.preserveDrawingBuffer,false);
  assert.ok(run.probe.performance.elapsedMs>=20000);assert.ok(run.probe.resourceGeneration>=2);
  assert.equal(run.state.deleted.length,run.state.created.length);
});

test('continuous fixture rejects stale texture output, hidden pages and unavailable restore',async()=>{
  for(const fault of ['stale_texture','wrong_pixel','no_restore','hidden']){
    const run=fixture(fault,'stream-verify');assert.equal(run.sandbox.startResourceProbe(),true);
    for(let i=0;i<12&&!run.probe.done;++i){
      if(fault==='hidden'&&i===1)run.hide();
      await run.step();
    }
    await run.completion;
    assert.equal(run.probe.status,'failed',fault);assert.notEqual(run.probe.error,'',fault);
    assert.equal(run.state.deleted.length+run.state.invalidated.length,run.state.created.length);
  }
});

test('optional live upload fixture retains data, validates reuse and does not read in the frame loop',async()=>{
  const run=fixture('','stream-perf',4);
  assert.equal(run.probe.upload.bytes,4*1024*1024);
  assert.equal(run.sandbox.checkResourceUpload(),true);
  assert.equal(run.sandbox.reuploadResourceData(),true);
  assert.equal(run.sandbox.checkResourceUpload(),true);
  assert.equal(run.probe.upload.checks,2);assert.equal(run.probe.upload.reuploads,1);
  assert.equal(run.sandbox.startResourceProbe(),true);
  for(let i=0;i<60&&!run.probe.done;++i)await run.step(400);
  await run.completion;
  assert.equal(run.probe.status,'passed',run.probe.error);
  assert.equal(run.state.reads,0);assert.equal(run.probe.upload.checks,2);
  assert.equal(run.state.deleted.length,run.state.created.length);
  assert.equal(run.sandbox.checkResourceUpload,undefined);
  assert.equal(run.sandbox.reuploadResourceData,undefined);
});

test('optional upload fixture rejects invalid sizes and detects corrupted live bytes',async()=>{
  for(const amount of [-1,1,64,NaN]){
    const run=fixture('','stream-perf',amount);await run.completion;
    assert.equal(run.probe.status,'failed');assert.equal(run.probe.error,'upload_size');
    assert.equal(run.state.created.length,0);
  }
  const run=fixture('retained_upload_corrupt','stream-perf',4);
  assert.throws(()=>run.sandbox.checkResourceUpload(),/retained_upload_content/);
  run.sandbox.startResourceProbe();run.hide();await run.step();await run.completion;
  assert.equal(run.state.deleted.length,run.state.created.length);
});

test('optional upload callbacks cannot revive a destroyed GL context',async()=>{
  const run=fixture('','stream-verify',4);
  const oldCheck=run.sandbox.checkResourceUpload;
  run.sandbox.startResourceProbe();
  for(let i=0;i<20&&!run.probe.done;++i){
    await run.step();
    if(run.probe.phase==='restoring')await new Promise(resolve=>setTimeout(resolve,40));
  }
  await run.completion;
  assert.equal(run.probe.status,'passed',run.probe.error);
  assert.equal(run.probe.upload.generation,2);
  assert.equal(oldCheck(),false);
  assert.equal(run.state.deleted.length+run.state.invalidated.length,run.state.created.length);
});

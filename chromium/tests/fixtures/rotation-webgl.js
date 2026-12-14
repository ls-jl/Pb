// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Bounded, local GPU observation. No input, camera, microphone or network API.
if (new URLSearchParams(location.search).get('gpu') === '1') {
  const canvas=document.createElement('canvas');
  canvas.width=32;canvas.height=16;
  canvas.style.cssText='position:fixed;left:calc(50% - 16px);top:calc(50% + 56px);pointer-events:none';
  document.body.append(canvas);
  const gl=canvas.getContext('webgl');
  window.rotationGPU={verified:false,frames:0,renderer:'',error:'',
    contextLosses:0,contextRestores:0,webglErrors:0,contextLost:false};
  canvas.addEventListener('webglcontextlost',()=>{
    rotationGPU.contextLosses++;rotationGPU.contextLost=true;
  });
  canvas.addEventListener('webglcontextrestored',()=>{
    rotationGPU.contextRestores++;rotationGPU.contextLost=false;
  });
  if (!gl) rotationGPU.error='No WebGL context';
  else {
    const debug=gl.getExtension('WEBGL_debug_renderer_info');
    rotationGPU.renderer=String(gl.getParameter(debug?debug.UNMASKED_RENDERER_WEBGL:gl.RENDERER));
    const shader=(type,source)=>{
      const shader=gl.createShader(type);gl.shaderSource(shader,source);gl.compileShader(shader);
      if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
      return shader;
    };
    const healthy=()=>{
      for(let i=0;i<16;++i) {
        if(gl.getError()===gl.NO_ERROR)break;
        rotationGPU.webglErrors++;
      }
      rotationGPU.contextLost=rotationGPU.contextLost||gl.isContextLost();
      return !rotationGPU.contextLost&&!rotationGPU.contextLosses&&!rotationGPU.contextRestores&&
        !rotationGPU.webglErrors&&!rotationGPU.error;
    };
    try {
      const program=gl.createProgram();
      gl.attachShader(program,shader(gl.VERTEX_SHADER,'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}'));
      gl.attachShader(program,shader(gl.FRAGMENT_SHADER,'precision mediump float;uniform float green;void main(){gl_FragColor=vec4(1.,green,0.,1.);}'));
      gl.linkProgram(program);
      if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
      gl.useProgram(program);
      const buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
      const position=gl.getAttribLocation(program,'p');gl.enableVertexAttribArray(position);
      gl.vertexAttribPointer(position,2,gl.FLOAT,false,0,0);
      const green=gl.getUniformLocation(program,'green');
      let completionProgram=null,completionColor=null,lastNonce='',completionSequence=0;
      window.rotationGPUChallenge=nonce=>{
        if(typeof nonce!=='string'||!/^[0-9a-f]{32}$/.test(nonce)||nonce===lastNonce)
          throw Error('Invalid or repeated GPU completion nonce');
        if(!rotationGPU.verified||!healthy())throw Error('Unhealthy GPU completion context');
        lastNonce=nonce;
        try {
          // Build only on explicit request; ordinary animation keeps its original shader/readback cost.
          if(!completionProgram) {
            completionProgram=gl.createProgram();
            gl.attachShader(completionProgram,shader(gl.VERTEX_SHADER,'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}'));
            gl.attachShader(completionProgram,shader(gl.FRAGMENT_SHADER,'precision mediump float;uniform vec4 color;void main(){gl_FragColor=color;}'));
            gl.bindAttribLocation(completionProgram,position,'p');gl.linkProgram(completionProgram);
            if(!gl.getProgramParameter(completionProgram,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(completionProgram));
            completionColor=gl.getUniformLocation(completionProgram,'color');
          }
          gl.useProgram(completionProgram);
          const sample=color=>{
            gl.uniform4f(completionColor,...color.map(value=>value/255));
            gl.drawArrays(gl.TRIANGLES,0,3);
            const pixel=new Uint8Array(4);gl.readPixels(16,8,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
            if(!healthy()||color.some((value,index)=>pixel[index]!==value))throw Error('GPU completion readback failed');
            return Array.from(pixel);
          };
          const colors=[[255,0,0,255],[0,255,0,255]];
          if(parseInt(nonce.slice(-1),16)%2)colors.reverse();
          const pixels=colors.map(sample);
          const restored=sample([0,0,255,255]);
          return {nonce,sequence:++completionSequence,pixels,restored};
        } catch(error) {
          rotationGPU.error=String(error);throw error;
        } finally {
          gl.useProgram(program);
          if(!healthy()) {
            rotationGPU.error=rotationGPU.error||'GPU completion state restoration failed';
            throw Error(rotationGPU.error);
          }
        }
      };
      const until=performance.now()+30000;
      let scheduledFrame=0;
      if(new URLSearchParams(location.search).get('performance')==='1')window.stopRotationBenchmarkGpu=()=>{
        cancelAnimationFrame(scheduledFrame);scheduledFrame=0;return true;
      };
      function draw() {
        gl.uniform1f(green,(rotationGPU.frames%2)*0.5);gl.drawArrays(gl.TRIANGLES,0,3);
        if(!rotationGPU.frames) {
          const pixel=new Uint8Array(4);gl.readPixels(16,8,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
          const clean=healthy();
          rotationGPU.verified=pixel[0]===255&&pixel[1]===0&&pixel[2]===0&&pixel[3]===255&&clean;
        }
        rotationGPU.frames++;
        if(performance.now()<until)scheduledFrame=requestAnimationFrame(draw);
      }
      scheduledFrame=requestAnimationFrame(draw);
    } catch(error) {rotationGPU.error=String(error);}
  }
}

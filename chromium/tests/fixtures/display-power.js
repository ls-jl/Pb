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
// Bounded synthetic GPU activity; sampling never reads pixels or draws a frame.
(()=>{
  const canvas=document.createElement('canvas');canvas.width=32;canvas.height=16;
  canvas.style.cssText='position:fixed;left:calc(50% - 16px);top:calc(50% + 100px);pointer-events:none';
  document.body.append(canvas);
  const gl=canvas.getContext('webgl'),state={frames:0,active:true,error:'',visibility:[]};
  let frame=0;const until=performance.now()+60000;
  const visible=()=>{if(state.visibility.length<32)state.visibility.push({at:performance.now(),hidden:document.hidden})};
  const stop=()=>{
    if(!state.active)return;state.active=false;cancelAnimationFrame(frame);
    document.removeEventListener('visibilitychange',visible);
    gl?.getExtension('WEBGL_lose_context')?.loseContext();canvas.remove();
  };
  function draw(){
    if(!state.active)return;
    if(performance.now()>=until){stop();return;}
    gl.clearColor(0,(state.frames%2)*.5,1,1);gl.clear(gl.COLOR_BUFFER_BIT);state.frames++;
    frame=requestAnimationFrame(draw);
  }
  if(!gl){state.error='NoWebGL';stop();}
  else{
    const debug=gl.getExtension('WEBGL_debug_renderer_info');
    state.renderer=String(gl.getParameter(debug?debug.UNMASKED_RENDERER_WEBGL:gl.RENDERER));
    visible();document.addEventListener('visibilitychange',visible);frame=requestAnimationFrame(draw);
  }
  window.penDisplayPowerProbe={sample:()=>({...state,hidden:document.hidden,visibilityState:document.visibilityState,
    contextLost:gl?gl.isContextLost():true}),stop};
  addEventListener('pagehide',stop,{once:true});
})();

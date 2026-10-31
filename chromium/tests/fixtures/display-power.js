// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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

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
// Synthetic, bounded codec control test. No capture, upload or saved media.
(()=>{
  let active=null,latest={running:false},serial=0;
  const phases=[{width:640,height:480,bitrate:300000},{width:640,height:480,bitrate:600000},
    {width:960,height:720,bitrate:800000},{width:640,height:480,bitrate:400000}];
  const live=run=>active===run&&!run.cancelled;
  function dispose(run){
    run.cancelled=true;clearTimeout(run.guard);clearTimeout(run.hold);
    run.release?.(false);run.release=null;
    for(const name of ['encoder','decoder']){
      const codec=run[name];run[name]=null;if(codec&&codec.state!=='closed')codec.close();
    }
    run.packets.length=0;
    if(active===run)active=null;
  }
  function fail(run,error){
    if(!live(run))return;
    run.result.error=error?.message||error?.name||String(error);run.result.finished=true;
    run.result.running=false;dispose(run);
  }
  function input(phase,index){
    const pixels=phase.width*phase.height,data=new Uint8Array(pixels*3/2);
    data.fill(32+index*6,0,pixels);data.fill(128,pixels);
    return new VideoFrame(data,{format:'I420',codedWidth:phase.width,codedHeight:phase.height,
      timestamp:index*33333-10000,colorSpace:{primaries:'bt709',transfer:'bt709',matrix:'bt709',fullRange:false}});
  }
  async function pixels(frame,phase,index){
    try{
      if(frame.timestamp!==index*33333-10000||frame.displayWidth!==phase.width||frame.displayHeight!==phase.height)
        throw Error('DecodedIdentity');
      const format=frame.format,packed=['RGBX','BGRX','RGBA','BGRA'].includes(format);
      if(!packed&&!['I420','NV12'].includes(format))throw Error('DecodedFormat');
      const options={rect:{x:0,y:0,width:32,height:32}},data=new Uint8Array(frame.allocationSize(options));
      const layout=await frame.copyTo(data,options),channels=packed?3:1,sum=Array(channels).fill(0);
      for(let y=8;y<24;y++)for(let x=8;x<24;x++)for(let c=0;c<channels;c++)
        sum[c]+=data[layout[0].offset+y*layout[0].stride+x*(packed?4:1)+c];
      const observed=sum.map(value=>value/256),luma=32+index*6,expected=packed?(luma-16)*255/219:luma;
      if(observed.some(value=>!Number.isFinite(value)||Math.abs(value-expected)>18))throw Error('DecodedPixels');
      return {index,timestamp:frame.timestamp,width:frame.displayWidth,height:frame.displayHeight,format,observed,expected};
    }finally{frame.close();}
  }
  async function execute(run,mode){
    try{
      run.encoder=new VideoEncoder({error:error=>fail(run,error),output:chunk=>{
        if(!live(run))return;
        const phase=run.phase,index=phase.index*6+phase.encoded;
        if(phase.encoded>=6||chunk.timestamp!==index*33333-10000||chunk.byteLength<=0||
          run.result.bytes+chunk.byteLength>8*1024*1024){fail(run,Error('EncodedIdentityOrBound'));return;}
        run.packets.push(chunk);phase.encoded++;run.result.bytes+=chunk.byteLength;
      }});
      for(let step=0;step<phases.length;step++){
        if(!live(run))return;
        const phase={...phases[step],index:step,encoded:0,decoded:0,pixels:[]};
        run.phase=phase;run.result.phases.push(phase);run.packets.length=0;
        const config={codec:'avc1.42001f',width:phase.width,height:phase.height,bitrate:phase.bitrate,
          framerate:30,bitrateMode:mode,latencyMode:'realtime',hardwareAcceleration:'prefer-hardware',avc:{format:'annexb'}};
        const supported=await VideoEncoder.isConfigSupported(config);
        if(!live(run))return;
        phase.support=supported;
        if(!supported.supported||['codec','width','height','bitrate','bitrateMode'].some(key=>supported.config[key]!==config[key]))
          throw Error('UnsupportedControlConfig');
        run.encoder.configure(config);
        for(let offset=0;offset<6;offset++){
          const frame=input(phase,step*6+offset);
          try{run.encoder.encode(frame,{keyFrame:offset===0});}finally{frame.close();}
        }
        await run.encoder.flush();if(!live(run))return;
        if(phase.encoded!==6)throw Error('EncodedCount');
        const pending=[];
        run.decoder=new VideoDecoder({error:error=>fail(run,error),output:frame=>{
          if(!live(run)){frame.close();return;}
          const index=step*6+phase.decoded++;
          pending.push(pixels(frame,phase,index).then(row=>phase.pixels.push(row)).catch(error=>fail(run,error)));
        }});
        run.decoder.configure({codec:config.codec,codedWidth:phase.width,codedHeight:phase.height,
          hardwareAcceleration:'prefer-hardware',optimizeForLatency:true});
        for(const chunk of run.packets)run.decoder.decode(chunk);
        await run.decoder.flush();await Promise.all(pending);if(!live(run))return;
        if(phase.decoded!==6||phase.pixels.length!==6)throw Error('DecodedCount');
        run.packets.length=0;run.result.awaitingAdvance=true;
        const advanced=await new Promise(resolve=>{
          run.release=resolve;run.hold=setTimeout(()=>fail(run,Error('ObservationTimeout')),8000);
        });
        if(!advanced||!live(run))return;
        run.decoder.close();run.decoder=null;
      }
      run.encoder.close();run.encoder=null;run.result.completed=true;
      run.result.finished=true;run.result.running=false;dispose(run);
    }catch(error){fail(run,error);}
  }
  window.penWebCodecsControls={
    start(mode){
      if(active||!['constant','variable'].includes(mode))return false;
      const result={kind:'pen-webcodecs-controls-v1',id:++serial,mode,running:true,finished:false,
        completed:false,error:'',bytes:0,awaitingAdvance:false,phases:[]};
      const run={result,encoder:null,decoder:null,packets:[],cancelled:false,release:null};
      active=run;latest=result;run.guard=setTimeout(()=>fail(run,Error('CodecControlTimeout')),45000);
      execute(run,mode);return true;
    },
    snapshot(){return JSON.parse(JSON.stringify(latest));},
    advance(step){
      const run=active;
      if(!run||!run.result.awaitingAdvance||run.phase.index!==step||!run.release)return false;
      run.result.awaitingAdvance=false;clearTimeout(run.hold);const release=run.release;run.release=null;release(true);return true;
    },
    abort(){if(!active)return false;fail(active,Error('Aborted'));return true;}
  };
  addEventListener('pagehide',()=>window.penWebCodecsControls.abort(),{once:true});
})();

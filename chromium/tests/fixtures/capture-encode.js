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
// Private diagnostic: real getUserMedia only, bounded RAM, no uploads or files.
(()=>{
  const start=document.querySelector('#start'),normal=start.onclick;
  const types={vp8:['video/webm;codecs=vp8,opus'],h264:[
    'video/mp4;codecs=avc1.42001E,opus','video/x-matroska;codecs=avc1,opus']};
  const state={phase:'idle',error:'',guardFired:false,sourceEnded:false,encodedBytes:0,
    chunks:0,decodedFrames:0,decodedAudioFrames:0,received:0,echoed:0,sent:0};
  let configuration=null,source=null,peers=[],recorder=null,chunks=[],url='',playback=null;
  let reader=null,audio=null,processor=null,guard=null,poll=null,epoch=0,sampling=false;
  let rtcChannel=null;const pendingMessages=new Set();
  const support=()=>({record:Object.fromEntries(Object.entries(types).map(([codec,values])=>
    [codec,values.filter(type=>typeof MediaRecorder!=='undefined'&&MediaRecorder.isTypeSupported(type))])),
    rtc:typeof RTCRtpSender==='undefined'?[]:RTCRtpSender.getCapabilities('video').codecs.map(codec=>codec.mimeType.toLowerCase())});
  window.configureCaptureEncoding=(mode,codec,width,height,finalization='explicit',rtcSoakSeconds=0,gpuLossTrial=false)=>{
    if(configuration||state.phase!=='idle'||!['record','rtc'].includes(mode)||!types[codec]||
      !['explicit','automatic'].includes(finalization)||
      ![0,60,900].includes(rtcSoakSeconds)||
      typeof gpuLossTrial!=='boolean'||
      (gpuLossTrial&&(mode!=='rtc'||codec!=='h264'||rtcSoakSeconds!==0))||
      (rtcSoakSeconds!==0&&(mode!=='rtc'||codec!=='h264'))||
      ![[960,720],[2592,1944],[3264,2448]].some(size=>size[0]===width&&size[1]===height))return false;
    configuration={mode,codec,width,height,finalization,rtcSoakSeconds,gpuLossTrial};state.configuration={...configuration};state.support=support();return true;
  };
  function dispose(){
    clearTimeout(guard);clearInterval(poll);
    source?.getTracks().forEach(track=>track.stop());source=null;
    if(recorder&&recorder.state!=='inactive')recorder.stop();
    peers.forEach(peer=>peer.close());peers=[];
    rtcChannel=null;pendingMessages.clear();
    reader?.cancel().catch(()=>{});reader=null;processor?.disconnect();processor=null;
    if(audio&&audio.state!=='closed')audio.close().catch(()=>{});audio=null;
    if(playback){playback.pause();playback.removeAttribute('src');playback.load();playback=null;}
    if(url)URL.revokeObjectURL(url);url='';chunks=[];
  }
  function fail(error){state.error=error?.name||String(error);state.failedConstraint=error?.constraint||'';state.phase='failed';++epoch;dispose();}
  function consumeAudio(stream,current){
    audio=new AudioContext({sampleRate:48000});audio.resume().catch(error=>{if(current===epoch)fail(error);});
    processor=audio.createScriptProcessor(1024,2,1);
    processor.onaudioprocess=event=>{if(current===epoch)state.decodedAudioFrames+=event.inputBuffer.length;};
    // Unwritten output is zero: never monitor the microphone through speakers.
    audio.createMediaStreamSource(stream).connect(processor);processor.connect(audio.destination);
  }
  async function consumeVideo(track,current){
    reader=new MediaStreamTrackProcessor({track}).readable.getReader();const active=reader;
    try{while(current===epoch){const {value,done}=await active.read();if(done)break;
      try{if(current===epoch){++state.decodedFrames;state.frame={width:value.codedWidth,height:value.codedHeight};}}
      finally{value.close();}}}catch(error){if(current===epoch&&!state.sourceEnded)fail(error);}
  }
  async function decodeRecording(current){
    if(current!==epoch||state.error)return;
    try{
      state.phase='decoding';clearTimeout(guard);
      const blob=new Blob(chunks,{type:recorder.mimeType});chunks=[];
      if(!blob.size||blob.size>8*1024*1024)throw Error('InvalidRecordingSize');
      state.blobBytes=blob.size;state.mime=recorder.mimeType;
      url=URL.createObjectURL(blob);playback=document.createElement('video');
      playback.muted=true;playback.preload='auto';playback.src=url;
      playback.onerror=()=>{if(current===epoch)fail(Error('RecordingPlaybackFailed'));};
      playback.addEventListener('playing',()=>{
        if(current!==epoch)return;
        state.playbackSize={width:playback.videoWidth,height:playback.videoHeight};
        const decoded=playback.captureStream();
        state.recordedAudioTracks=decoded.getAudioTracks().length;
        if(decoded.getAudioTracks().length)consumeAudio(decoded,current);
        const track=decoded.getVideoTracks()[0];if(track)consumeVideo(track,current);
      },{once:true});
      playback.onended=()=>{if(current!==epoch)return;state.phase='completed';++epoch;dispose();};
      guard=setTimeout(()=>{state.guardFired=true;fail(Error('RecordingDecodeTimeout'));},8000);
      await playback.play();
    }catch(error){if(current===epoch)fail(error);}
  }
  function record(current){
    const mime=state.support.record[configuration.codec][0];
    recorder=new MediaRecorder(source,{mimeType:mime,videoBitsPerSecond:350000,audioBitsPerSecond:32000});
    state.mime=recorder.mimeType;
    recorder.ondataavailable=event=>{
      if(current!==epoch||!event.data.size)return;
      state.encodedBytes+=event.data.size;++state.chunks;
      if(state.encodedBytes>8*1024*1024||state.chunks>128){fail(Error('RecordingMemoryBound'));return;}
      chunks.push(event.data);
    };
    recorder.onerror=event=>{if(current===epoch)fail(event.error||Error('RecorderFailed'));};
    recorder.onstop=()=>{++state.stopEvents;state.recorderStopped=true;decodeRecording(current);};
    state.stopEvents=0;state.pauseEvents=0;
    recorder.onpause=()=>{++state.pauseEvents;};recorder.start(250);
  }
  async function rtc(current){
    const left=new RTCPeerConnection({iceServers:[]}),right=new RTCPeerConnection({iceServers:[]});
    if(configuration.gpuLossTrial){
      state.rtcIdentity={document:crypto.randomUUID(),pairs:1,offers:0,
        sourceTracks:source.getTracks().map(track=>({id:track.id,kind:track.kind})),remoteTracks:[]};
    }
    peers=[left,right];const pending=[[],[]];
    for(const [from,to,index] of [[left,right,1],[right,left,0]])from.onicecandidate=event=>{
      if(!event.candidate||current!==epoch)return;
      if(to.remoteDescription)to.addIceCandidate(event.candidate).catch(error=>{if(current===epoch)fail(error);});else pending[index].push(event.candidate);
    };
    right.ontrack=event=>{
      if(current!==epoch)return;
      if(configuration.gpuLossTrial)state.rtcIdentity.remoteTracks.push({id:event.track.id,kind:event.track.kind});
      if(event.track.kind==='video')consumeVideo(event.track,current);
      else consumeAudio(new MediaStream([event.track]),current);
    };
    right.ondatachannel=event=>event.channel.onmessage=message=>{
      if(current!==epoch)return;
      if(typeof message.data!=='string'||!/^capture-[1-9][0-9]*$/.test(message.data)){fail(Error('InvalidCaptureMessage'));return;}
      ++state.received;event.channel.send(message.data);
    };
    const channel=left.createDataChannel('capture-local');
    rtcChannel=channel;
    channel.onopen=()=>{if(current===epoch)for(let i=0;i<8;++i)sendCaptureMessage();};
    channel.onmessage=message=>{if(current!==epoch)return;
      if(!pendingMessages.delete(message.data)){fail(Error('UnexpectedCaptureEcho'));return;}
      ++state.echoed;};
    const transceiver=left.addTransceiver(source.getVideoTracks()[0],{streams:[source]});
    transceiver.setCodecPreferences(RTCRtpSender.getCapabilities('video').codecs.filter(codec=>
      codec.mimeType.toLowerCase()==='video/'+configuration.codec));
    left.addTrack(source.getAudioTracks()[0],source);
    const offer=await left.createOffer();
    if(configuration.gpuLossTrial)++state.rtcIdentity.offers;
    await left.setLocalDescription(offer);await right.setRemoteDescription(offer);
    for(const candidate of pending[1])await right.addIceCandidate(candidate);
    const answer=await right.createAnswer();await right.setLocalDescription(answer);await left.setRemoteDescription(answer);
    for(const candidate of pending[0])await left.addIceCandidate(candidate);
    async function sample(){
      if(sampling||current!==epoch)return;sampling=true;
      try{
        state.connection=left.connectionState;state.remoteConnection=right.connectionState;
        const sent=await left.getStats(),received=await right.getStats();
        if(current!==epoch)return;
        for(const report of sent.values())if(report.type==='outbound-rtp'&&report.kind==='video'){
          state.outbound={codec:sent.get(report.codecId)?.mimeType,frames:report.framesEncoded||0,
            bytes:report.bytesSent||0,width:report.frameWidth||0,height:report.frameHeight||0,
            encoder:report.encoderImplementation||'',powerEfficient:report.powerEfficientEncoder??null};
        }
        for(const report of received.values())if(report.type==='inbound-rtp'){
          if(report.kind==='video')state.inbound={codec:received.get(report.codecId)?.mimeType,
            frames:report.framesDecoded||0,bytes:report.bytesReceived||0,width:report.frameWidth||0,height:report.frameHeight||0,
            decoder:report.decoderImplementation||''};
          if(report.kind==='audio')state.audioInbound={codec:received.get(report.codecId)?.mimeType,packets:report.packetsReceived||0};
        }
      }catch(error){if(current===epoch)fail(error);}finally{sampling=false;}
    }
    poll=setInterval(sample,250);await sample();
  }
  async function begin(event){
    if(state.phase!=='idle')return;
    state.trusted=event.isTrusted;state.phase='requesting';const current=++epoch;
    state.support=support();
    if(configuration.mode==='record'?!state.support.record[configuration.codec].length:
        !state.support.rtc.includes('video/'+configuration.codec)){
      state.phase='unsupported';return;
    }
    const timeout=configuration.gpuLossTrial?60000:
      configuration.rtcSoakSeconds?(configuration.rtcSoakSeconds+30)*1000:20000;
    guard=setTimeout(()=>{state.guardFired=true;fail(Error('CaptureEncodeTimeout'));},timeout);
    try{
      const stream=await navigator.mediaDevices.getUserMedia({audio:{sampleRate:48000,channelCount:2,
        echoCancellation:false,noiseSuppression:false,autoGainControl:false},
        video:{width:{exact:configuration.width},height:{exact:configuration.height}}});
      if(current!==epoch){stream.getTracks().forEach(track=>track.stop());return;}
      source=stream;
      const original=source.getVideoTracks()[0].getSettings();
      state.nativeSettings={width:original.width,height:original.height,frameRate:original.frameRate,resizeMode:original.resizeMode};
      const capabilities=source.getVideoTracks()[0].getCapabilities?.()||{};
      state.capabilities={width:capabilities.width,height:capabilities.height,frameRate:capabilities.frameRate,resizeMode:capabilities.resizeMode};
      for(const track of source.getTracks())track.onended=()=>{
        if(current!==epoch||source.getTracks().some(track=>track.readyState==='live'))return;
        state.sourceEnded=true;
        if(configuration.mode==='rtc'){state.phase='completed';++epoch;dispose();}
        else if(configuration.finalization==='explicit'&&recorder&&recorder.state!=='inactive'){
          state.recorderStopReason='native-source-ended';recorder.stop();
        }
      };
      await source.getVideoTracks()[0].applyConstraints({width:{ideal:640,max:640},height:{ideal:480,max:480},
        frameRate:{ideal:10,max:10},resizeMode:'crop-and-scale'});
      if(current!==epoch)return;
      const video=source.getVideoTracks()[0].getSettings(),input=source.getAudioTracks()[0].getSettings();
      state.settings={video:{width:video.width,height:video.height,frameRate:video.frameRate,resizeMode:video.resizeMode},
        audio:{sampleRate:input.sampleRate,channelCount:input.channelCount}};
      if(configuration.mode==='record')record(current);else await rtc(current);
      if(current===epoch)state.phase='live';
    }catch(error){if(current===epoch)fail(error);}
  }
  start.onclick=event=>configuration?(event.isTrusted&&begin(event)):normal(event);
  function sendCaptureMessage(){
    if(rtcChannel?.readyState!=='open'||pendingMessages.size>=16)return 0;
    const ordinal=++state.sent,payload='capture-'+ordinal;
    pendingMessages.add(payload);rtcChannel.send(payload);return ordinal;
  }
  window.pingCaptureChannel=()=>(configuration?.rtcSoakSeconds||configuration?.gpuLossTrial)&&state.phase==='live'?sendCaptureMessage():0;
  window.pauseCaptureRecording=()=>{
    if(configuration?.mode!=='record'||state.phase!=='live'||recorder?.state!=='recording')return false;
    recorder.pause();return true;
  };
  window.captureEncodingProbe=()=>({...state,control:start.getBoundingClientRect().toJSON(),
    recorderState:recorder?.state||'',
    liveTracks:source?.getTracks().filter(track=>track.readyState==='live').length||0});
  window.runRecorderRestartProbe=async()=>{
    // Generated Canvas tracks exercise the recorder lifetime only. They are
    // not physical camera/capture acceptance and never request permission.
    const canvas=document.createElement('canvas');canvas.width=160;canvas.height=120;
    const context=canvas.getContext('2d'),tracks=[];
    const result={completed:false,stops:0,bytes:0,error:''};let codec,timer;
    const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
    try{
      const first=canvas.captureStream(10);tracks.push(...first.getTracks());
      codec=new MediaRecorder(first,{mimeType:'video/webm;codecs=vp8'});
      codec.onstop=()=>{++result.stops;};codec.onerror=event=>{result.error=event.error?.name||'RecorderError';};
      codec.ondataavailable=event=>{result.bytes+=event.data.size;};
      codec.start(50);
      first.getVideoTracks()[0].stop();
      codec.stop();
      first.removeTrack(first.getVideoTracks()[0]);
      const second=canvas.captureStream(10);tracks.push(...second.getTracks());
      first.addTrack(second.getVideoTracks()[0]);codec.start(50);
      let sequence=0;timer=setInterval(()=>{
        context.fillStyle=sequence++%2?'#48a':'#a84';context.fillRect(0,0,160,120);
      },25);
      await delay(300);
      if(codec.state!=='recording'||result.stops!==1||result.error)throw Error('StaleRecordingCallback');
      codec.stop();
      for(let attempt=0;attempt<20&&result.stops<2;++attempt)await delay(25);
      if(result.stops!==2||result.bytes<100||result.error)throw Error('RecordingRestartFailed');
      result.completed=true;
    }catch(error){result.error=error.message||error.name;}
    finally{clearInterval(timer);if(codec&&codec.state!=='inactive')codec.stop();tracks.forEach(track=>track.stop());}
    return result;
  };
  window.runWebCodecsEncoderProbe=async()=>{
    const result={encoded:0,decoded:0,reopened:0,completed:false,error:'',pixelSamples:[],colorSamples:[]};
    const colors=[{x:64,y:64,yuv:[100,90,200]},{x:128,y:64,yuv:[145,80,60]},{x:192,y:64,yuv:[80,200,100]}];
    const timestamps=Array.from({length:24},(_,i)=>i*33333-10000),packets=[],pending=[];
    const config={codec:'avc1.42001f',width:320,height:240,bitrate:300000,framerate:30,
      hardwareAcceleration:'prefer-hardware',avc:{format:'annexb'}};
    let encoder,decoder,guard,aborted=false;
    const stop=()=>{aborted=true;for(const codec of [encoder,decoder])if(codec&&codec.state!=='closed')codec.close();};
    function input(index){
      const data=new Uint8Array(320*240*3/2);data.fill(128,320*240);
      for(let y=0;y<240;++y)for(let x=0;x<320;++x)data[y*320+x]=x<32&&y<32?32+(index%12)*12:64;
      for(const patch of colors){
        for(let y=patch.y;y<patch.y+32;++y)for(let x=patch.x;x<patch.x+32;++x)data[y*320+x]=patch.yuv[0];
        for(let y=patch.y/2;y<patch.y/2+16;++y)for(let x=patch.x/2;x<patch.x/2+16;++x){
          data[320*240+y*160+x]=patch.yuv[1];data[320*240*5/4+y*160+x]=patch.yuv[2];
        }
      }
      return new VideoFrame(data,{format:'I420',codedWidth:320,codedHeight:240,timestamp:timestamps[index]??0,
        colorSpace:{primaries:'bt709',transfer:'bt709',matrix:'bt709',fullRange:false}});
    }
    try{
      guard=setTimeout(stop,8000);
      encoder=new VideoEncoder({error:error=>{result.error=error.name;stop();},output:chunk=>{
        if(aborted)return;
        if(chunk.timestamp!==timestamps[result.encoded]||chunk.byteLength>1024*1024){
          result.error='EncoderIdentityOrSize';stop();return;
        }
        packets.push(chunk);++result.encoded;
      }});
      encoder.configure(config);
      for(let i=0;i<24;++i){const frame=input(i);try{encoder.encode(frame,{keyFrame:i%8===0});}finally{frame.close();}}
      await encoder.flush();encoder.close();
      decoder=new VideoDecoder({error:error=>{result.error=error.name;stop();},output:frame=>{
        const index=result.decoded++;
        pending.push((async()=>{try{
          if(index>=24||frame.timestamp!==timestamps[index]||frame.displayWidth!==320||frame.displayHeight!==240)throw Error('DecoderIdentity');
          const format=frame.format,data=new Uint8Array(frame.allocationSize()),layout=await frame.copyTo(data);
          const packed=['RGBX','BGRX','RGBA','BGRA'].includes(format),planar=['I420','NV12'].includes(format);
          if(!packed&&!planar)throw Error('UnexpectedDecoderFormat');
          const channels=packed?3:1,sums=Array(channels).fill(0),luma=32+(index%12)*12;
          for(let y=8;y<24;++y)for(let x=8;x<24;++x)for(let c=0;c<channels;++c)
            sums[c]+=data[layout[0].offset+y*layout[0].stride+x*(packed?4:1)+c];
          const observed=sums.map(sum=>sum/256),expected=packed?(luma-16)*255/219:luma;
          result.pixelSamples.push({index,format,observed,expected});
          if(observed.some(value=>Math.abs(value-expected)>18))throw Error('DecoderPixels');
          const chroma=[];
          for(const patch of colors){
            const x0=patch.x+8,y0=patch.y+8,sum=[0,0,0];
            for(let y=y0;y<y0+16;++y)for(let x=x0;x<x0+16;++x){
              if(packed){
                const p=layout[0].offset+y*layout[0].stride+x*4,bgr=format.startsWith('BG');
                sum[0]+=data[p+(bgr?2:0)];sum[1]+=data[p+1];sum[2]+=data[p+(bgr?0:2)];
              }else{
                sum[0]+=data[layout[0].offset+y*layout[0].stride+x];
                if(format==='NV12'){
                  const p=layout[1].offset+(y>>1)*layout[1].stride+(x>>1)*2;
                  sum[1]+=data[p];sum[2]+=data[p+1];
                }else for(let c=1;c<3;++c)sum[c]+=data[layout[c].offset+(y>>1)*layout[c].stride+(x>>1)];
              }
            }
            chroma.push({x:x0,y:y0,observed:sum.map(value=>value/256)});
          }
          result.colorSamples.push({index,format,chroma});
        }finally{frame.close();}})().catch(error=>{result.error=error.message||error.name;}));
      }});
      decoder.configure({codec:config.codec,hardwareAcceleration:'prefer-hardware'});
      for(const chunk of packets)decoder.decode(chunk);
      await decoder.flush();await Promise.all(pending);decoder.close();packets.length=0;
      if(result.error)throw Error(result.error);
      // Closing while a task is pending must not deliver into the next owner.
      encoder=new VideoEncoder({error:()=>{},output:()=>{}});encoder.configure(config);
      let frame=input(0);try{encoder.encode(frame);}finally{frame.close();}encoder.close();
      encoder=new VideoEncoder({error:error=>{result.error=error.name;stop();},output:()=>{++result.reopened;}});
      encoder.configure(config);frame=input(0);try{encoder.encode(frame);}finally{frame.close();}
      await encoder.flush();encoder.close();
      result.completed=!aborted&&!result.error&&result.encoded===24&&result.decoded===24&&result.reopened===1;
    }catch(error){result.error=error.message||error.name;}finally{clearTimeout(guard);stop();packets.length=0;}
    return result;
  };
  addEventListener('pagehide',()=>{++epoch;dispose();},{once:true});
})();

/* Independent host H264/Opus/SCTP receiver. No capture or peer reconstruction. */
(()=>{
  'use strict';
  const session=new URLSearchParams(location.search).get('rtc');
  if(!/^[0-9a-f]{32}$/.test(session))throw Error('Invalid RTC session');
  const state={session,started:false,stopped:false,peers:0,offers:0,received:0,connection:'new',connectionHistory:[],
    frames:0,backwards:0,invalid:0,time:null,audioFrames:0,audioEnergy:0,error:'',ice:[],tracks:[]};
  let peer=null,video=null,reader=null,audio=null,processor=null,audioSource=null,timer=null;
  const remoteTracks=[];
  let frameCallback=0,previous=null,sampling=false;
  const fresh=()=>state.started&&!state.stopped;
  function fail(error){if(!state.stopped)state.error=String(error);}
  function frame(_now,info){
    if(!fresh())return;
    ++state.presented;state.presentationTime=info.mediaTime;
    frameCallback=video.requestVideoFrameCallback(frame);
  }
  window.startGpuRtc=event=>{
    if(!event.isTrusted||state.started||state.stopped)return false;
    state.started=true;state.presented=0;++state.peers;
    audio=new AudioContext({sampleRate:48000});audio.resume().catch(fail);
    peer=new RTCPeerConnection({iceServers:[],bundlePolicy:'max-bundle'});
    video=document.createElement('video');video.muted=true;video.playsInline=true;
    video.style.cssText='position:fixed;left:20px;top:330px;width:320px;height:240px;object-fit:contain';
    video.srcObject=new MediaStream();document.body.append(video);
    frameCallback=video.requestVideoFrameCallback(frame);
    peer.onicecandidate=event=>{if(fresh()&&event.candidate){
      if(state.ice.length>=64){fail('ICE bound');return;}state.ice.push(event.candidate.toJSON());
    }};
    peer.onconnectionstatechange=()=>{if(fresh()){
      // Trickle ICE can briefly fail before later candidates arrive. The host
      // collector has a finite connection deadline; do not latch that transient.
      state.connection=peer.connectionState;
      if(state.connectionHistory.length<16)state.connectionHistory.push(state.connection);
    }};
    peer.ondatachannel=event=>{
      if(!fresh())return;
      if(event.channel.label!=='pen-h264-'+session){fail('Wrong data channel');return;}
      event.channel.onmessage=message=>{
        if(!fresh())return;
        if(state.received>=16||message.data!==session+':'+state.received){fail('Wrong data message');return;}
        ++state.received;event.channel.send(message.data);
      };
    };
    peer.ontrack=event=>{
      if(!fresh())return;
      if(state.tracks.some(row=>row.kind===event.track.kind)){fail('Duplicate remote track');return;}
      remoteTracks.push(event.track);
      state.tracks.push({kind:event.track.kind,id:event.track.id});
      if(event.track.kind==='video'){
        video.srcObject.addTrack(event.track);video.play().catch(fail);
        reader=new MediaStreamTrackProcessor({track:event.track}).readable.getReader();
        (async()=>{try{while(fresh()){
          const item=await reader.read();if(item.done)break;
          const decoded=item.value;
          try{
            if(!Number.isFinite(decoded.timestamp)||decoded.timestamp<0)++state.invalid;
            else{if(previous!==null&&decoded.timestamp<=previous)++state.backwards;previous=decoded.timestamp;state.time=decoded.timestamp;}
            ++state.frames;
          }finally{decoded.close();}
        }}catch(error){fail(error);}})();
      }else if(event.track.kind==='audio'){
        // Retain every graph node; output is silence, not an acoustic-output test.
        processor=audio.createScriptProcessor(1024,2,1);
        processor.onaudioprocess=event=>{if(fresh()){
          state.audioFrames+=event.inputBuffer.length;
          const samples=event.inputBuffer.getChannelData(0);
          for(let index=0;index<samples.length;index+=16)state.audioEnergy+=samples[index]*samples[index];
        }};
        audioSource=audio.createMediaStreamSource(new MediaStream([event.track]));
        audioSource.connect(processor);processor.connect(audio.destination);
      }else fail('Unexpected remote track');
    };
    timer=setInterval(async()=>{
      if(!fresh()||sampling)return;sampling=true;
      try{
        const stats=await peer.getStats();if(!fresh())return;
        for(const row of stats.values())if(row.type==='inbound-rtp'){
          if(row.kind==='video')state.video={codec:stats.get(row.codecId)?.mimeType,decoded:row.framesDecoded||0,
            width:row.frameWidth||0,height:row.frameHeight||0,decoder:row.decoderImplementation||'',
            powerEfficient:row.powerEfficientDecoder??null};
          else if(row.kind==='audio')state.audio={codec:stats.get(row.codecId)?.mimeType,packets:row.packetsReceived||0};
        }
      }catch(error){fail(error);}finally{sampling=false;}
    },500);
    return true;
  };
  window.applyGpuRtcOffer=async(id,sdp)=>{
    if(id!==session||!fresh()||state.offers||typeof sdp!=='string'||sdp.length>98304)throw Error('Stale RTC offer');
    ++state.offers;await peer.setRemoteDescription({type:'offer',sdp});
    await peer.setLocalDescription(await peer.createAnswer());
    return {type:peer.localDescription.type,sdp:peer.localDescription.sdp};
  };
  window.addGpuRtcIce=async(id,index,candidate)=>{
    if(id!==session||!fresh()||!peer.remoteDescription)throw Error('Stale RTC ICE');
    await peer.addIceCandidate({sdpMLineIndex:index,candidate});return true;
  };
  window.gpuRtcSnapshot=async()=>{
    if(!fresh()||!video.videoWidth)throw Error('No RTC frame');
    video.pause();await new Promise(requestAnimationFrame);await new Promise(requestAnimationFrame);
    const decoded=new VideoFrame(video);
    try{
      if(!['RGBX','BGRX','RGBA','BGRA'].includes(decoded.format))throw Error('Non-GPU RTC frame');
      const options={rect:{x:320,y:180,width:2,height:2}},bytes=new Uint8Array(decoded.allocationSize(options));
      const layout=await decoded.copyTo(bytes,options),rgb=[0,0,0],bgr=decoded.format.startsWith('BG');
      for(let y=0;y<2;y++)for(let x=0;x<2;x++){
        const p=layout[0].offset+y*layout[0].stride+x*4;
        rgb[0]+=bytes[p+(bgr?2:0)]/4;rgb[1]+=bytes[p+1]/4;rgb[2]+=bytes[p+(bgr?0:2)]/4;
      }
      return {timestamp:decoded.timestamp,width:decoded.displayWidth,height:decoded.displayHeight,format:decoded.format,rgb};
    }finally{decoded.close();}
  };
  window.gpuRtcResume=()=>video.play().then(()=>true);
  window.gpuRtcProbe=()=>({...state,ice:[...state.ice],tracks:[...state.tracks],paused:video?.paused??true,
    audioContext:audio?.state??null,heldAudioSource:!!audioSource});
  window.stopGpuRtc=async()=>{
    if(state.stopped)return true;state.stopped=true;clearInterval(timer);
    for(const track of remoteTracks)track.stop();remoteTracks.length=0;
    if(video){video.cancelVideoFrameCallback(frameCallback);video.pause();
      video.srcObject=null;video.load();}
    const cancelled=reader?.cancel().catch(()=>{});reader=null;peer?.close();peer=null;
    audioSource?.disconnect();audioSource=null;processor?.disconnect();processor=null;
    if(audio&&audio.state!=='closed')await audio.close();audio=null;await cancelled;return true;
  };
})();

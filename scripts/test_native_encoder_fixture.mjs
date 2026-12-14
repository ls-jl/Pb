// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Exercise the shipped diagnostic's pixel validation, not a second formula.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source = fs.readFileSync(new URL('../chromium/tests/fixtures/capture-encode.js', import.meta.url), 'utf8');
async function probe(format, corrupt = false) {
  const window = {};
  const colors=[[100,90,200,226,66,16],[145,80,60,28,196,48],[80,200,100,23,72,226]];
  let decoded = 0, closed = 0;
  class Encoder {
    constructor(callbacks) { this.callbacks = callbacks; this.state = 'unconfigured'; }
    configure() { this.state = 'configured'; }
    encode(frame) {
      assert.equal(frame.options.format,'I420');
      assert.equal(frame.options.colorSpace.matrix,'bt709');
      for(let i=0;i<3;++i){
        const x=72+i*64,y=72,c=(y>>1)*160+(x>>1);
        assert.deepEqual([frame.data[y*320+x],frame.data[320*240+c],frame.data[320*240*5/4+c]],colors[i].slice(0,3));
      }
      this.callbacks.output({timestamp: frame.timestamp, byteLength: 64, source: frame.data});
    }
    async flush() {}
    close() { this.state = 'closed'; }
  }
  class Decoder extends Encoder {
    decode(chunk) {
      const index = decoded++;
      const packed = ['BGRX', 'RGBX', 'RGBA', 'BGRA'].includes(format);
      const luma = 32 + (index % 12) * 12;
      const stride=packed?1296:336,layout=[{offset:32,stride}];
      if(!packed){
        layout.push({offset:32+stride*240+16,stride:format==='NV12'?336:176});
        if(format!=='NV12')layout.push({offset:layout[1].offset+176*120+16,stride:176});
      }
      const bytes=packed?32+stride*240+32:layout.at(-1).offset+layout.at(-1).stride*120+32;
      this.callbacks.output({timestamp: chunk.timestamp, displayWidth: 320, displayHeight: 240,
        format, allocationSize: () => bytes,
        async copyTo(data) {
          data.fill(corrupt ? 255 : packed ? Math.round((luma - 16) * 255 / 219) : luma);
          for(const [left,top] of [[72,72],[136,72],[200,72]]){
            for(let y=top;y<top+16;++y)for(let x=left;x<left+16;++x){
              const c=(y>>1)*160+(x>>1),yuv=[chunk.source[y*320+x],chunk.source[320*240+c],chunk.source[320*240*5/4+c]];
              if(packed){
                const rgb=colors.find(row=>row.slice(0,3).every((v,i)=>v===yuv[i])).slice(3);
                const p=layout[0].offset+y*stride+x*4,bgr=format.startsWith('BG');
                data.set([rgb[bgr?2:0],rgb[1],rgb[bgr?0:2],255],p);
              }else{
                data[layout[0].offset+y*stride+x]=yuv[0];
                if(format==='NV12')data.set(yuv.slice(1),layout[1].offset+(y>>1)*layout[1].stride+(x>>1)*2);
                else for(let k=1;k<3;++k)data[layout[k].offset+(y>>1)*layout[k].stride+(x>>1)]=yuv[k];
              }
            }
          }
          return layout;
        }, close() {++closed;}});
    }
  }
  vm.runInNewContext(source, {window, document: {querySelector: () => ({onclick() {}})},
    addEventListener() {}, setTimeout, clearTimeout, VideoEncoder: Encoder, VideoDecoder: Decoder,
    VideoFrame: class { constructor(data, options) { this.timestamp = options.timestamp;this.data=data;this.options=options; } close() {} }});
  const result=await window.runWebCodecsEncoderProbe();
  assert.equal(closed,24);
  return result;
}

for (const format of ['I420', 'NV12', 'BGRX', 'RGBX', 'BGRA', 'RGBA']) {
  const result = await probe(format);
  assert.equal(result.completed, true, `${format}: ${result.error}`);
  assert.equal(result.pixelSamples.length, 24);
  assert.equal(result.colorSamples.length,24);
  const expected=['I420','NV12'].includes(format)?[[100,90,200],[145,80,60],[80,200,100]]:
    [[226,66,16],[28,196,48],[23,72,226]];
  for(const sample of result.colorSamples)for(let i=0;i<3;++i){
    assert.deepEqual([sample.chroma[i].x,sample.chroma[i].y],[72+i*64,72]);
    assert.deepEqual(Array.from(sample.chroma[i].observed),expected[i]);
  }
  assert.equal(result.reopened, 1);
  assert.equal((await probe(format, true)).error, 'DecoderPixels');
}
assert.equal((await probe('unknown')).error, 'UnexpectedDecoderFormat');

// This checks that the automatic device trial cannot accidentally finalize
// through its own page handler. Native finalization is tested on the pen.
for (const finalization of ['explicit', 'automatic']) {
  const window = {}, button = {onclick() {}, getBoundingClientRect: () => ({toJSON: () => ({})})}, callbacks = {};
  let stops = 0;
  const video = {kind: 'video', readyState: 'live', async applyConstraints() {},
    getSettings: () => ({width: 960, height: 720, frameRate: 30}), stop() { this.readyState = 'ended'; }};
  const audio = {kind: 'audio', readyState: 'live', getSettings: () => ({sampleRate: 48000, channelCount: 2}),
    stop() { this.readyState = 'ended'; }};
  const stream = {getTracks: () => [video, audio], getVideoTracks: () => [video], getAudioTracks: () => [audio]};
  class Recorder {
    static isTypeSupported() { return true; }
    constructor(stream, options) { this.state = 'inactive'; this.mimeType = options.mimeType; }
    start() { this.state = 'recording'; }
    stop() { ++stops; this.state = 'inactive'; }
  }
  vm.runInNewContext(source, {window, document: {querySelector: () => button}, MediaRecorder: Recorder,
    navigator: {mediaDevices: {getUserMedia: async () => stream}},
    addEventListener(name, callback) { callbacks[name] = callback; },
    setTimeout() {}, clearTimeout() {}, clearInterval() {}});
  assert.equal(window.configureCaptureEncoding('record', 'vp8', 960, 720, 'invalid'), false);
  assert.equal(window.configureCaptureEncoding('record', 'vp8', 960, 720, finalization), true);
  await button.onclick({isTrusted: true});
  // End the video first, then audio; the first event must not stop recording.
  video.readyState = 'ended'; video.onended(); assert.equal(stops, 0);
  audio.readyState = 'ended'; audio.onended();
  assert.equal(stops, finalization === 'explicit' ? 1 : 0);
  assert.equal(window.captureEncodingProbe().sourceEnded, true);
  callbacks.pagehide();
  const closed = stops;
  audio.onended(); video.onended(); assert.equal(stops, closed);
}
console.log('Native encoder fixture: planar/packed pixels, corruption and unsupported readback formats checked');
console.log('Recorder finalization fixture: automatic mode never calls page stop; explicit cleanup and old events isolated');

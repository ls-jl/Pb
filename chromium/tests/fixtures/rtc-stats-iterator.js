'use strict';
(() => {
  const kind = new URLSearchParams(location.search).get('kind');
  if (!['exhausted', 'partial'].includes(kind)) throw Error('Explicit iterator control required');
  const count = 400;
  const state = {version:1, kind, count, phase:'ready', trusted:false, reports:0,
    uniqueStamps:[0,0], visibleMin:null, visibleMax:0, sent:0, echoed:0,
    peersClosed:false, verified:false, error:''};
  const held = [];
  let left, right, channel, remoteChannel;
  const queues = [[], []];
  const stamps = [-Infinity, -Infinity];
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const deadline = setTimeout(() => fail(Error('fixture_deadline')), 120000);
  function closePeers() {
    channel?.close(); remoteChannel?.close(); left?.close(); right?.close();
    state.peersClosed = (!left || left.connectionState === 'closed') &&
      (!right || right.connectionState === 'closed');
    left = right = channel = remoteChannel = null;
    queues[0].length = queues[1].length = 0;
  }
  function fail(error) {
    if (state.phase === 'failed' || state.phase === 'released') return;
    state.error = /^[\w-]{1,64}$/.test(error.message) ? error.message : 'fixture_error';
    state.phase = 'failed'; closePeers(); held.length = 0; clearTimeout(deadline);
  }
  function retain(report, peer) {
    const keys = [];
    let timestamp;
    report.forEach((value, key) => {
      keys.push(key);
      if (value.type === 'peer-connection') timestamp = value.timestamp;
      const copy = report.get(key);
      if (!copy || copy.id !== key || copy.type !== value.type) throw Error('report_lookup_changed');
    });
    if (keys.length < 2 || keys.length > 2000 || !Number.isFinite(timestamp) || timestamp <= stamps[peer])
      throw Error('missing_or_cached_report');
    stamps[peer] = timestamp; state.uniqueStamps[peer]++;
    const iterator = report.entries();
    if (kind === 'exhausted') {
      let index = 0;
      for (let item = iterator.next(); !item.done; item = iterator.next()) {
        if (item.value[0] !== keys[index++]) throw Error('iteration_order_changed');
      }
      if (index !== keys.length || !iterator.next().done) throw Error('iterator_not_exhausted');
    } else {
      const first = iterator.next();
      if (first.done || first.value[0] !== keys[0]) throw Error('partial_cursor_changed');
    }
    // No report, closure, or returned stats dictionary is retained here.
    held.push({iterator, nextKey:keys[1]});
    state.visibleMin = state.visibleMin === null ? keys.length : Math.min(state.visibleMin, keys.length);
    state.visibleMax = Math.max(state.visibleMax, keys.length); state.reports++;
  }
  async function run() {
    left = new RTCPeerConnection({iceServers:[]});
    right = new RTCPeerConnection({iceServers:[]});
    for (const [peer, target, queue] of [[left,right,1],[right,left,0]]) {
      peer.onicecandidate = event => {
        if (!event.candidate || state.peersClosed) return;
        if (target.remoteDescription) target.addIceCandidate(event.candidate).catch(fail);
        else queues[queue].push(event.candidate);
      };
    }
    right.ondatachannel = event => {
      remoteChannel = event.channel;
      remoteChannel.onmessage = event => remoteChannel.send(event.data);
    };
    channel = left.createDataChannel('owned-stats');
    channel.onopen = () => {for (let i=0;i<8;i++) {channel.send('owned-'+i); state.sent++;}};
    channel.onmessage = () => state.echoed++;
    const offer = await left.createOffer(); await left.setLocalDescription(offer); await right.setRemoteDescription(offer);
    for (const candidate of queues[1]) await right.addIceCandidate(candidate);
    queues[1].length = 0;
    const answer = await right.createAnswer(); await right.setLocalDescription(answer); await left.setRemoteDescription(answer);
    for (const candidate of queues[0]) await left.addIceCandidate(candidate);
    queues[0].length = 0;
    const until = performance.now()+15000;
    while (state.echoed !== 8 || left.connectionState !== 'connected' || right.connectionState !== 'connected') {
      if (state.phase === 'failed') return;
      if (performance.now() > until) throw Error('connection_deadline');
      await sleep(100);
    }
    state.phase = 'collecting';
    for (let i=0;i<count;i++) {
      if (state.phase === 'failed') return;
      const began = performance.now();
      const reports = await Promise.all([left.getStats(),right.getStats()]);
      if (state.phase === 'failed') return;
      retain(reports[0],0); retain(reports[1],1);
      await sleep(Math.max(0,100-(performance.now()-began)));
    }
    closePeers();
    if (!state.peersClosed || held.length !== count*2) throw Error('incomplete_control');
    state.phase = 'held';
  }
  document.querySelector('button').onclick = event => {
    if (state.phase !== 'ready') return;
    if (!event.isTrusted) {fail(Error('untrusted_start')); return;}
    state.trusted = true; state.phase = 'connecting'; event.target.remove();
    void run().catch(fail);
  };
  window.statsIteratorProbe = () => ({...state, uniqueStamps:[...state.uniqueStamps], held:held.length,
    width:innerWidth,height:innerHeight, mediaCaptureUsed:false});
  window.verifyStatsIterators = () => {
    if (state.verified) return true;
    if (state.phase !== 'held' || !state.peersClosed || held.length !== count*2) throw Error('not_held');
    for (const index of [0, Math.floor(held.length/2), held.length-1]) {
      const value = held[index].iterator.next();
      if (kind === 'exhausted' ? !value.done : value.done || value.value[0] !== held[index].nextKey)
        throw Error('retained_iterator_changed');
    }
    state.verified = true; return true;
  };
  window.releaseStatsIterators = () => {
    if (!state.verified || state.phase !== 'held') throw Error('not_verified');
    held.length = 0; state.phase = 'released'; clearTimeout(deadline); return true;
  };
  addEventListener('pagehide',() => {closePeers(); held.length=0; clearTimeout(deadline);}, {once:true});
})();

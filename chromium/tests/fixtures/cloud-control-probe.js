// Local-only diagnostic: transformed touch -> encoded coordinates -> RTC echo.
// It never accesses real media devices or a cloud-game account.
(() => {
  const board = document.getElementById('board');
  const surface = document.createElement('canvas');
  surface.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;touch-action:none';
  surface.id = 'control-surface';
  board.prepend(surface);
  const records = [], received = [], errors = [];
  const active = new Set();
  const peers = [new RTCPeerConnection(), new RTCPeerConnection()];
  const pending = [[], []];
  let channel, sink, generation = 0, closed = false, policy = 'none';
  window.setCloudControlPolicy = value => {
    if (value !== 'none' && value !== 'auto') return;
    policy = value; surface.style.touchAction = value;
  };
  const bounded = (list, value) => { if (list.length === 512) list.shift(); list.push(value); };
  const dimensions = () => ({width: board.offsetWidth, height: board.offsetHeight});
  function matrix() {
    const style = getComputedStyle(board);
    const origin = style.transformOrigin.split(' ').map(parseFloat);
    return new DOMMatrix().translate(board.offsetLeft + origin[0], board.offsetTop + origin[1])
        .multiply(new DOMMatrix(style.transform)).translate(-origin[0], -origin[1]);
  }
  function paint() {
    const size = dimensions();
    surface.width = size.width; surface.height = size.height;
    const context = surface.getContext('2d');
    context.fillStyle = '#253b42'; context.fillRect(0, 0, size.width, size.height);
    context.strokeStyle = '#5d858f';
    for (let x = 0; x < size.width; x += 40) {
      context.beginPath(); context.moveTo(x, 0); context.lineTo(x, size.height); context.stroke();
    }
    context.fillStyle = '#81c995';
    for (const point of received.slice(-50)) {
      context.beginPath();
      context.arc(point.x * size.width / 1920, point.y * size.height / 1080, 4, 0, 2 * Math.PI);
      context.fill();
    }
  }
  for (const [index, peer] of peers.entries()) {
    peer.onicecandidate = async event => {
      if (!event.candidate || closed) return;
      const target = 1 - index;
      try {
        if (peers[target].remoteDescription) await peers[target].addIceCandidate(event.candidate);
        else pending[target].push(event.candidate);
      } catch (error) { errors.push(error.name); }
    };
  }
  async function remote(index, description) {
    await peers[index].setRemoteDescription(description);
    for (const candidate of pending[index].splice(0)) await peers[index].addIceCandidate(candidate);
  }
  peers[1].ondatachannel = event => {
    sink = event.channel;
    sink.onmessage = event => { if (!closed && sink.readyState === 'open') sink.send(event.data); };
  };
  channel = peers[0].createDataChannel('local-control');
  channel.onmessage = event => { bounded(received, JSON.parse(event.data)); paint(); };
  (async () => {
    try {
      await peers[0].setLocalDescription(await peers[0].createOffer());
      await remote(1, peers[0].localDescription);
      await peers[1].setLocalDescription(await peers[1].createAnswer());
      await remote(0, peers[1].localDescription);
    } catch (error) { errors.push(error.name); }
  })();
  for (const type of ['touchstart', 'touchmove', 'touchend', 'touchcancel']) {
    surface.addEventListener(type, event => {
      if (policy === 'none') event.preventDefault();
      const inverse = matrix().inverse(), size = dimensions();
      for (const touch of event.changedTouches) {
        const local = inverse.transformPoint(new DOMPoint(touch.clientX, touch.clientY));
        const down = type === 'touchstart';
        const valid = down ? !active.has(touch.identifier) : active.has(touch.identifier);
        if (down) active.add(touch.identifier);
        if (type === 'touchend' || type === 'touchcancel') active.delete(touch.identifier);
        const item = {sequence: ++generation, type, id: touch.identifier, trusted: event.isTrusted,
          valid, clientX: touch.clientX, clientY: touch.clientY,
          x: Math.round(local.x * 1920 / size.width), y: Math.round(local.y * 1080 / size.height)};
        bounded(records, item);
        if (channel.readyState === 'open') channel.send(JSON.stringify(item));
      }
    }, {passive: false});
  }
  const original = window.orientationCompatibilityProbe;
  window.orientationCompatibilityProbe = () => {
    const value = original();
    const m = matrix(), size = dimensions();
    value.control = {
      capability: {legacyTouch: 'ontouchstart' in window, maxTouchPoints: navigator.maxTouchPoints},
      connection: peers.map(peer => ({ice: peer.iceConnectionState, state: peer.connectionState})),
      channel: channel.readyState, sink: sink?.readyState, policy,
      records: records.slice(), received: received.slice(), active: [...active], errors: errors.slice(),
      drag: [.2, .8].map(x => { const p = m.transformPoint(new DOMPoint(size.width * x, size.height * .7));
        return {x: p.x, y: p.y}; }),
      expected: [{x:384,y:756},{x:1536,y:756}]
    };
    return value;
  };
  addEventListener('resize', paint);
  addEventListener('pagehide', () => { closed = true; channel.close(); sink?.close(); peers.forEach(peer => peer.close()); }, {once:true});
  paint();
})();

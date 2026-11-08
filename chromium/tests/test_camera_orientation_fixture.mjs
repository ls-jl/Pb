import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const html = readFileSync(new URL('./fixtures/camera-orientation.html', import.meta.url), 'utf8');
const script = html.slice(html.indexOf('<script>') + 8, html.indexOf('</script>'));
const calls = [];
const elements = new Map();
const listeners = new Map();
const timers = new Map();
let stopped = 0;
let requested = 0;
let resolveCapture;
const track = { stop() { ++stopped; }, getSettings() {
  return { width: 960, height: 720, frameRate: 30, deviceId: 'must-not-expose', groupId: 'must-not-expose' };
} };
const stream = { getTracks: () => [track], getVideoTracks: () => [track] };
function element(selector) {
  if (!elements.has(selector)) elements.set(selector, {
    readyState: 4, srcObject: null,
    play: async () => {}, pause() { calls.push(['pause']); },
    requestVideoFrameCallback(callback) { this.onFrame = callback; },
    getBoundingClientRect: () => ({ toJSON: () => ({ x: 0, y: 0, width: 192, height: 144 }) }),
    getContext: () => Object.fromEntries(['drawImage', 'save', 'translate', 'scale', 'restore'].map(
      name => [name, (...args) => calls.push([selector, name, ...args])])),
  });
  return elements.get(selector);
}
const window = {};
vm.runInNewContext(script, {
  window, innerWidth: 936, innerHeight: 236,
  document: { querySelector: element, getElementById: id => element('#' + id) },
  navigator: { mediaDevices: { getUserMedia(options) {
    ++requested;
    assert.equal(options.audio, false);
    assert.equal(options.video, true);
    return new Promise(resolve => { resolveCapture = resolve; });
  } } },
  getComputedStyle: () => ({ transform: 'none' }),
  setTimeout(callback, milliseconds) { timers.set(1, callback); assert.equal(milliseconds, 45000); return 1; },
  clearTimeout(id) { timers.delete(id); },
  addEventListener(name, callback) { listeners.set(name, callback); },
});
const probe = window.cameraOrientationProbe;
assert.equal(requested, 0, 'No automatic camera request');
await element('#start').onclick({ isTrusted: false });
assert.equal(requested, 0, 'A scripted click must not capture');
let pending = element('#start').onclick({ isTrusted: true });
assert.equal(probe().phase, 'pending');
await element('#start').onclick({ isTrusted: true });
assert.equal(requested, 1, 'Duplicate requests are bounded');
resolveCapture(stream); await pending;
assert.equal(probe().phase, 'live');
assert(!JSON.stringify(probe()).includes('must-not-expose'));
element('video').onFrame();
assert.equal(probe().frames, 1);
element('#freeze').onclick({ isTrusted: false });
assert.equal(probe().phase, 'live');
element('#freeze').onclick({ isTrusted: true });
assert.equal(probe().phase, 'frozen');
assert.equal(probe().transform, 'none');
assert.equal(calls.filter(c => c[0] === '#direct' && c[1] === 'drawImage').length, 1);
assert(calls.some(c => c[0] === '#mirror' && c[1] === 'scale' && c[2] === -1 && c[3] === 1));
assert(!calls.some(c => c[0] === '#direct' && ['scale', 'translate'].includes(c[1])));
listeners.get('pagehide')();
assert.equal(stopped, 1); assert.equal(timers.size, 0);
assert.equal(element('video').srcObject, null);
assert.equal(probe().phase, 'stopped');
pending = element('#start').onclick({ isTrusted: true });
listeners.get('pagehide')(); resolveCapture(stream); await pending;
assert.equal(stopped, 2, 'A late permission grant cannot resurrect capture');
assert.equal(probe().phase, 'stopped');
assert.equal(element('video').srcObject, null);
console.log('Camera orientation fixture lifecycle passes; mocked DOM, not pixel or device acceptance.');

// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const text = fs.readFileSync(new URL('fixtures/data-seat.html', import.meta.url), 'utf8');
const start = text.indexOf('async function firstPartyCookieState(write){');
const end = text.indexOf('\nfunction loadThirdParty(write){', start);
assert(start > 0 && end > start && text.indexOf('async function firstPartyCookieState(write){', start + 1) === -1);
const source = text.slice(start, end);
const clone = value => JSON.parse(JSON.stringify(value));
async function run({enabled = true, secure = true, extended = true, marker = 'base', write = false,
  origin = 'http://127.0.0.1:49153', replies = [], failed = false, cookie = ''} = {}) {
  const requests = [], state = {};
  const context = vm.createContext({networkCookies: enabled, isSecureContext: secure, extended,
    location: {origin}, document: {cookie}, marker, state, fetch: async (path, options) => {
      requests.push({path, ...clone(options)});
      assert(replies.length, 'Unexpected fixture request');
      const value = replies.shift();
      return {ok: !failed, json: async () => value};
    }});
  vm.runInContext(source, context);
  await context.firstPartyCookieState(write);
  assert.equal(replies.length, 0);
  return {requests, state: clone(state)};
}

assert.deepEqual(await run({enabled: false}), {requests: [], state: {}});
for (const marker of ['base', 'named', 'guest', 'blocked']) {
  const observed = {profile: marker, server: marker, set: null};
  const read = await run({marker, replies: [observed]});
  assert.deepEqual(read.state.firstParty, {...observed, attempted: false, attemptValue: null, serverAcknowledged: null, serverVisibleToScript: false});
  assert.deepEqual(read.requests, [{path: '/privacy-first-party-cookie', cache: 'no-store', credentials: 'include'}]);
  const written = await run({marker, write: true, replies: [{...observed, set: marker}, observed]});
  assert.deepEqual(written.state.firstParty, {...observed, attempted: true, attemptValue: marker, serverAcknowledged: marker, serverVisibleToScript: false});
  assert.deepEqual(written.requests.map(row => row.path), ['/privacy-first-party-cookie?set=' + marker, '/privacy-first-party-cookie']);
}
const empty = {profile: null, server: null, set: null};
const blocked = await run({marker: 'blocked', write: true, replies: [{...empty, set: 'blocked'}, empty]});
assert.deepEqual(blocked.state.firstParty, {...empty, attempted: true, attemptValue: 'blocked', serverAcknowledged: 'blocked', serverVisibleToScript: false});
const visible = await run({cookie: 'other=value; pen_server_probe=base', replies: [empty]});
assert.equal(visible.state.firstParty.serverVisibleToScript, true);
for (const options of [{secure: false}, {extended: false}, {origin: 'http://localhost:49153'}])
  await assert.rejects(run(options), /loopback Cookie fixture required/);
for (const value of [null, {}, {...empty, profile: 'secret'}, {...empty, extra: true}, {profile: null, server: null}])
  await assert.rejects(run({replies: [value]}), /Invalid Cookie observation/);
await assert.rejects(run({replies: [empty], failed: true}), /HTTP failure/);
await assert.rejects(run({replies: [{...empty, set: 'base'}]}), /setter was not acknowledged/);
await assert.rejects(run({write: true, replies: [{...empty, set: null}, empty]}), /setter was not acknowledged/);

// Execute the actual physical-write callback. An already matching DB marker
// must not certify work still waiting for its network/storage continuation.
const writeStart = text.indexOf("document.querySelector('button').onclick=async event=>{");
const writeEnd = text.indexOf('\n};', writeStart);
assert(writeStart > end && writeEnd > writeStart);
const writeSource = text.slice(writeStart, writeEnd + 3);
for (const failure of [false, true]) {
  let release;
  const pending = new Promise((resolve, reject) => { release = failure ? () => reject(Error('test write failure')) : resolve; });
  const state = {clicks: 0, completedWrites: 0, db: 'base', trusted: true, error: ''};
  const button = {};
  let site = 0, network = 0, child = 0;
  const context = vm.createContext({state, marker: 'base',
    document: {querySelector: () => button, cookie: ''},
    localStorage: {setItem: (key, value) => { assert.equal(key, 'pen-profile-probe'); assert.equal(value, 'base'); }},
    database: () => pending, siteState: async () => { ++site; },
    firstPartyCookieState: async () => { ++network; }, loadThirdParty: () => { ++child; }, show: () => {}});
  vm.runInContext(writeSource, context);
  const completed = button.onclick({isTrusted: true});
  assert.equal(state.db, 'base');
  assert.equal(state.clicks, 1);
  assert.equal(state.completedWrites, 0, 'Old matching value is not a new completed write');
  release();await completed;
  assert.equal(state.completedWrites, failure ? 0 : 1);
  assert.equal(Boolean(state.error), failure);
  assert.deepEqual([site, network, child], failure ? [0, 0, 0] : [1, 1, 1]);
}
{
  const releases = [], state = {clicks: 0, completedWrites: 0, db: 'base', trusted: true, error: ''};
  const button = {};
  const context = vm.createContext({state, marker: 'base', document: {querySelector: () => button, cookie: ''},
    localStorage: {setItem: () => {}}, database: () => new Promise(resolve => releases.push(resolve)),
    siteState: async () => {}, firstPartyCookieState: async () => {}, loadThirdParty: () => {}, show: () => {}});
  vm.runInContext(writeSource, context);
  const first = button.onclick({isTrusted: true}), second = button.onclick({isTrusted: true});
  assert.equal(state.clicks, 2);
  assert.equal(state.completedWrites, 0);
  releases[1]();await second;
  assert.equal(state.completedWrites, 1, 'One finished callback must not count another pending write');
  releases[0]();await first;
  assert.equal(state.completedWrites, 2);
}
console.log('First-party Cookie fixture: actual extracted helper, explicit activation, acknowledged writes and read-only follow-up passed; mocked fetch is not browser policy acceptance.');

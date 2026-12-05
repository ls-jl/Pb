import { test } from 'node:test'
import assert from 'node:assert/strict'
import { decodeState, searchRows } from '../state.mjs'

test('decodes only serialized literal data and parameterized return trees', () => {
  const state = decodeState('window.__pinia=(function(a,b,c){return {list:[{name:a,n:b,flag:c}],empty:null}})("中文",-3,!0);')
  assert.equal(state.list[0].name, '中文')
  assert.equal(state.list[0].n, -3)
  assert.equal(state.list[0].flag, true)
  assert.equal(Object.getPrototypeOf(state), null)
  assert.deepEqual(decodeState('window.__pinia=[1,void 0,false];'), [1, undefined, false])
})

test('never executes server programs, getters, accessors or prototype keys', () => {
  globalThis.pbUnsafeState = false
  for (const source of [
    'window.__pinia=(()=>{globalThis.pbUnsafeState=true;return {}})();',
    'window.__pinia=(function(){return fetch("https://example.com")})();',
    'window.__pinia=(function(a){return a})(globalThis.pbUnsafeState=true);',
    'window.__pinia={get name(){globalThis.pbUnsafeState=true}};',
    'window.__pinia={...window};', 'window.__pinia={__proto__:{}};',
    'window.__pinia={constructor:1};', 'window.__pinia={["name"]:1};',
    'window.__pinia=new Object();', 'window["__pinia"]={};',
    'window.__pinia={};globalThis.pbUnsafeState=true;',
    'window.__pinia=(function(a){return {name:a.toString()}})(1);',
    'window.__pinia=(async function(){return {}})();',
    'window.__pinia=(function*(){return {}})();',
    'window.__pinia=(function(a=1){return a})();',
    'window.__pinia=(function(a,a){return a})(1,2);',
  ]) assert.equal(decodeState(source), null, source)
  assert.equal(globalThis.pbUnsafeState, false)
  delete globalThis.pbUnsafeState
})

test('bounds serialized size, nesting and node count', () => {
  assert.equal(decodeState('window.__pinia="' + 'x'.repeat(512 * 1024) + '"'), null)
  assert.equal(decodeState('window.__pinia=' + '['.repeat(70) + '0' + ']'.repeat(70)), null)
  assert.equal(decodeState('window.__pinia=[' + '0,'.repeat(50001) + ']'), null)
  assert.equal(decodeState('broken syntax ('), null)
})

test('accepts actual large search dictionaries, still caps parameter count', () => {
  const source = size => 'window.__pinia=(function(' + Array.from({ length: size }, (_, i) => 'a' + i).join(',') +
    '){return {name:a0,last:a' + (size - 1) + '}})(' + Array.from({ length: size }, (_, i) => String(i)).join(',') + ')'
  assert.equal(decodeState(source(800)).last, 799)
  assert.equal(decodeState(source(2049)), null)
})

test('selects the current video page, never unrelated all-search recommendations', () => {
  const value = { searchResponse: { searchAllResponse: { result: [{ bvid: 'WRONG' }] } },
    searchTypeResponse: { searchTypeResponse: { page: 2, pagesize: 42, result: [{ bvid: 'CORRECT' }] } } }
  const source = 'window.__pinia=' + JSON.stringify(value)
  assert.equal(searchRows(source, 2)[0].bvid, 'CORRECT')
  assert.equal(searchRows(source, 1), null)
  delete value.searchTypeResponse
  assert.equal(searchRows('window.__pinia=' + JSON.stringify(value), 2), null)
})

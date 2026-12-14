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
// Actual fixture script, with DOM/network boundaries mocked; not an OOPIF test.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const html=fs.readFileSync(new URL('fixtures/input-seat.html',import.meta.url),'utf8');
const script=html.split('<script>')[1].split('</script>')[0];
function fixture(url) {
  const listeners={},field={replaceWith(frame){ this.frame=frame; }},status={};
  const controls={'#status':status,button:{},'#textInput':field,'#fullscreen':{}};
  const context={location:new URL(url),URL,URLSearchParams,JSON,
    addEventListener:(name,callback)=>listeners[name]=callback,
    document:{querySelector:name=>controls[name],body:{},
      createElement:tag=>{assert.equal(tag,'iframe');return {style:{},contentWindow:{}};}}};
  context.window=context;vm.runInNewContext(script,context);
  return {context,listeners,frame:field.frame};
}
for(const [parent,child] of [['127.0.0.1','localhost'],['192.168.100.110','192.168.100.110.nip.io']]) {
  const {context,listeners,frame}=fixture(`http://${parent}:49153/input-seat.html?iframe=1`);
  const url=new URL(frame.src);
  assert.equal(url.origin,`http://${child}:49153`);
  assert.equal(url.pathname,'/native-ime-seat-frame.html');
  assert.equal(url.searchParams.get('parent'),`http://${parent}:49153`);
  const message={kind:'ime-fixture',value:'synthetic',focused:true};
  listeners.message({source:{},origin:url.origin,data:message});assert.equal(context.iframeIme,undefined);
  listeners.message({source:frame.contentWindow,origin:'http://untrusted.invalid',data:message});assert.equal(context.iframeIme,undefined);
  listeners.message({source:frame.contentWindow,origin:url.origin,data:message});assert.equal(context.iframeIme,message);
}
assert.throws(()=>fixture('http://untrusted.invalid:49153/input-seat.html?iframe=1'),/Explicit LAN IPv4/);
console.log('Input fixture: loopback needs no public DNS, legacy LAN origin and postMessage source/origin guards preserved');

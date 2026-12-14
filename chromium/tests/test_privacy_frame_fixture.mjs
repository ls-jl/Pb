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
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const html=readFileSync(new URL('./fixtures/privacy-frame.html',import.meta.url),'utf8');
const source=html.match(/<script>([\s\S]*?)<\/script>/)[1];
for(const [attempt,initial,wanted] of [['0','fixture','blocked'],['1','fixture','blocked'],['1','','fixture']]){
  let cookie=initial?'pen_third_party_probe='+initial:'';
  const writes=[],messages=[];
  const document={get cookie(){return cookie;},set cookie(value){writes.push(value);cookie=value.split(';')[0];}};
  const search='?parent='+encodeURIComponent('http://127.0.0.1:49153')+'&attempt='+attempt+'&value='+wanted;
  await vm.runInNewContext(source,{
    document,URLSearchParams,isSecureContext:true,
    location:{origin:'http://localhost:49153',search},
    parent:{postMessage:(value,origin)=>{assert.equal(origin,'http://127.0.0.1:49153');messages.push(value);}},
    fetch:async(path,options)=>{
      assert.equal(path,'/privacy-cookie');assert.equal(options.credentials,'include');assert.equal(options.cache,'no-store');
      return {json:async()=>({sent:cookie==='pen_third_party_probe=fixture',blockedSent:cookie==='pen_third_party_probe=blocked'})};
    }
  });
  assert.equal(writes.length,attempt==='1'?1:0,'Read-only restoration must not recreate a Cookie');
  assert.equal(messages.length,1);
  const result=messages[0];
  assert.equal(result.attempted,attempt==='1');assert.equal(result.attemptValue,wanted);
  assert.equal(result.read,result.sent);assert.equal(result.blockedRead,result.blockedSent);
  if(attempt==='0'){assert.equal(result.read,true);assert.equal(result.blockedRead,false);}
}
console.log('Third-party fixture: read-only checks never write; both synthetic Cookie values and network observations stay distinct');

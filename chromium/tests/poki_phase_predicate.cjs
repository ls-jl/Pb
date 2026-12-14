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
// Parse named query predicates; never evaluate page code or preserve its body.
'use strict';
const fs=require('node:fs'),crypto=require('node:crypto'),acorn=require('acorn');
function fail(reason){const error=new Error();error.reason=reason;throw error;}
function hash(source){return crypto.createHash('sha256').update(source).digest('hex');}
let fingerprints={},currentQuery=null,unsupportedType=null,unsupportedMember=null;
function memberShape(node){
  const parts=[];let current=node;
  while(current?.type==='MemberExpression'){
    if(current.computed||current.property.type!=='Identifier'||parts.length>=5)return null;
    parts.unshift(current.property.name);current=current.object;
  }
  const root=current?.type==='ThisExpression'?'this':current?.type==='Identifier'?current.name:null;
  if(!root||![root,...parts].every(v=>/^[A-Za-z_$][A-Za-z0-9_$]{0,63}$/.test(v)&&
      !/password|token|secret|url|text|cookie/i.test(v)))return null;
  return {root,path:parts};
}
try {
  const buffer=Buffer.alloc(65537);let used=0;
  while(used<buffer.length){const n=fs.readSync(0,buffer,used,buffer.length-used,null);if(!n)break;used+=n;}
  if(used>65536)fail('input_limit');
  const envelope=JSON.parse(buffer.subarray(0,used).toString('utf8'));
  const wrapped=envelope&&Object.keys(envelope).sort().join(',')==='constants,queries';
  const input=wrapped?envelope.queries:envelope,constants=wrapped?envelope.constants:{};
  if(!constants||Array.isArray(constants)||typeof constants!=='object'||Object.keys(constants).length>32)
    fail('constant_inventory');
  for(const [key,value]of Object.entries(constants)){
    if(!/^MoveState\.[A-Z][A-Z0-9_]{0,63}$/.test(key)||!Number.isInteger(value)||value<0||value>64)
      fail('constant_binding');
  }
  const names=['getIsAliveAndActive','getIsDeathOrDying'];
  if(!input||Object.keys(input).sort().join(',')!==names.slice().sort().join(','))fail('query_inventory');
  const functions=new Map(),dependencies=new Map(),guards=new Set(),usedConstants={};
  const allowedGuards=new Set(['this.enabled','this._enabled','this._active',
    'this.entity.enabled','this.entity.enabledInHierarchy','this.entity.script.enabled']);
  function field(e){
    if(e.type==='ThisExpression')return 'this';
    if(e.type==='MemberExpression'&&!e.computed&&e.property.type==='Identifier'){
      const prefix=field(e.object);return prefix?prefix+'.'+e.property.name:null;
    }return null;
  }
  for(const name of names){
    const source=input[name];
    if(typeof source!=='string'||!source||Buffer.byteLength(source)>8192)fail('source_limit');
    fingerprints[name]=hash(source);
  }
  for(const name of names){
    currentQuery=name;
    const source=input[name];
    let node;
    try{node=acorn.parse('('+source+')',{ecmaVersion:9}).body[0].expression;}
    catch{
      const object=acorn.parse('({'+source+'})',{ecmaVersion:9}).body[0].expression;
      if(object.properties.length!==1||object.properties[0].kind!=='init')fail('function_shape');
      node=object.properties[0].value;
    }
    if(node.type!=='FunctionExpression'||node.params.length||node.async||node.generator)fail('function_shape');
    const locals=new Set(),calls=new Set();let nodes=0;
    function check(e){
      if(!e||++nodes>128)fail('ast_limit');
      if(e.type==='Literal'&&(typeof e.value==='boolean'||typeof e.value==='number'&&Number.isFinite(e.value)))return;
      if(e.type==='Identifier'&&locals.has(e.name))return;
      if(e.type==='MemberExpression'&&!e.computed&&e.object.type==='ThisExpression'&&e.property.name==='_moveState')return;
      if(e.type==='MemberExpression'&&allowedGuards.has(field(e))){guards.add(field(e));return;}
      if(e.type==='MemberExpression'){
        const shape=memberShape(e),key=shape?.root==='MoveState'&&shape.path.length===1?
          shape.root+'.'+shape.path[0]:null;
        if(key&&Object.hasOwn(constants,key)){usedConstants[key]=constants[key];return;}
      }
      if(e.type==='UnaryExpression'&&['!','+','-'].includes(e.operator)){check(e.argument);return;}
      if(e.type==='BinaryExpression'&&['===','!==','==','!=','<','>','<=','>='].includes(e.operator)||
         e.type==='LogicalExpression'&&['&&','||'].includes(e.operator)){check(e.left);check(e.right);return;}
      if(e.type==='ConditionalExpression'){check(e.test);check(e.consequent);check(e.alternate);return;}
      if(e.type==='CallExpression'&&!e.arguments.length&&e.callee.type==='MemberExpression'&&!e.callee.computed&&
          e.callee.object.type==='ThisExpression'&&names.includes(e.callee.property.name)){
        calls.add(e.callee.property.name);return;
      }
      unsupportedType=e.type;
      if(e.type==='MemberExpression')unsupportedMember=memberShape(e);
      fail('unsupported_expression');
    }
    const body=node.body.body;if(!body.length||body.length>8||body[body.length-1].type!=='ReturnStatement')fail('statement_shape');
    for(let i=0;i<body.length;++i){
      const s=body[i];
      if(s.type==='VariableDeclaration'&&i<body.length-1){
        for(const d of s.declarations){
          if(d.id.type!=='Identifier'||locals.has(d.id.name))fail('binding_shape');
          check(d.init);locals.add(d.id.name);
        }
      }else if(s.type==='ReturnStatement'&&i===body.length-1)check(s.argument);
      else fail('statement_shape');
    }
    functions.set(name,body);dependencies.set(name,calls);
  }
  function acyclic(name,seen){if(seen.has(name))fail('recursive_query');
    for(const next of dependencies.get(name))acyclic(next,new Set([...seen,name]));}
  for(const name of names)acyclic(name,new Set());
  if(guards.size>3)fail('guard_limit');
  function run(name,state,guardValues){
    const locals=new Map();
    function value(e){
      if(e.type==='Literal')return e.value;
      if(e.type==='Identifier')return locals.get(e.name);
      if(e.type==='MemberExpression'){
        if(field(e)==='this._moveState')return state;
        if(allowedGuards.has(field(e)))return guardValues[field(e)];
        const shape=memberShape(e);return usedConstants[shape.root+'.'+shape.path[0]];
      }
      if(e.type==='CallExpression')return run(e.callee.property.name,state,guardValues);
      if(e.type==='UnaryExpression'){const v=value(e.argument);return e.operator==='!'?!v:e.operator==='+'?+v:-v;}
      if(e.type==='ConditionalExpression')return value(e.test)?value(e.consequent):value(e.alternate);
      const a=value(e.left);
      if(e.type==='LogicalExpression')return e.operator==='&&'?a&&value(e.right):a||value(e.right);
      const b=value(e.right);
      switch(e.operator){case '===':return a===b;case '!==':return a!==b;case '==':return a==b;case '!=':return a!=b;
        case '<':return a<b;case '>':return a>b;case '<=':return a<=b;case '>=':return a>=b;default:fail('operator');}
    }
    for(const s of functions.get(name)){
      if(s.type==='VariableDeclaration')for(const d of s.declarations)locals.set(d.id.name,value(d.init));
      else return value(s.argument);
    }
  }
  const fields=[...guards].sort(),models=[];
  for(let bits=0;bits<2**fields.length;++bits){
    const values=Object.fromEntries(fields.map((key,i)=>[key,!!(bits&(1<<i))]));
    const active=[],death=[],overlap=[];
    for(let state=0;state<=64;++state){
      const a=run(names[0],state,values),d=run(names[1],state,values);
      if(typeof a!=='boolean'||typeof d!=='boolean')fail('non_boolean_query');
      if(a&&!d)active.push(state);if(d)death.push(state);if(a&&d)overlap.push(state);
    }
    models.push({guards:values,active_modes:active,death_modes:death,overlap_modes:overlap});
  }
  const result={status:fields.length?'proved_conditional':'proved_pure',kind:'pc-named-phase-predicates-v1',
    domain:[0,64],fingerprints,parser_version:acorn.version};
  if(Object.keys(usedConstants).length)result.constants=usedConstants;
  if(fields.length){result.guard_paths=fields;result.models=models;}
  else Object.assign(result,models[0]);
  process.stdout.write(JSON.stringify(result)+'\n');
} catch(error){
  process.stdout.write(JSON.stringify({status:'unsupported',reason:error.reason||'parse_or_input',
    fingerprints,query:currentQuery,unsupported_ast_type:unsupportedType,
    unsupported_member:unsupportedMember,parser_version:acorn.version})+'\n');process.exitCode=2;
}

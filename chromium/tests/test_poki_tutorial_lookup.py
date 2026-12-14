# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
import json
import subprocess
import unittest

from poki_game_sampler import CREATE_SAMPLER


class TutorialLookupTests(unittest.TestCase):
    def test_actual_iterative_lookup_matches_native_order_and_preserves_reentry_and_unknowns(self):
        program=r'''
const assert=require('node:assert/strict');globalThis.performance={now(){return 0}};
globalThis.document={hidden:false,hasFocus(){return true}};globalThis.innerWidth=936;globalThis.innerHeight=280;
const make=name=>({name,enabled:true,parent:null,children:[],findByName(target){
 if(this.name===target)return this;for(const child of this.children){const match=child.findByName(target);if(match)return match;}return null}});
const add=(parent,child)=>{parent.children.push(child);child.parent=parent;return child};
const remove=child=>{const list=child.parent.children;list.splice(list.indexOf(child),1);child.parent=null};
const root=make('Root'),entity=add(root,make('RunnerCharacter'));
class Runner {getIsAliveAndActive(){throw Error('query invoked')}getIsDeathOrDying(){throw Error('query invoked')}}
const r=new Runner();Object.assign(r,{enabled:true,entity,_moveState:2,_worldPosition:{x:0,y:0,z:0},
 _currentLane:0,_runnerDistance:10,_jumpActive:false,_duckActiveTimer:0,_laneChangeActive:false,_currentRunSpeed:12});
entity.script={enabled:true,runnerCharacter:r};
const controller=add(root,make('GameController'));controller.script={enabled:true,gameController:{enabled:true}};
for(const name of ['HomeUI','SaveMe','pnl_content (Game Over)'])add(root,make(name)).enabled=false;
const tutorial=add(root,make('RunnerTutorial'));tutorial.script={runnerTutorial:{_active:true}};
const canvas={getBoundingClientRect(){return {toJSON(){return {x:0,y:0,width:936,height:280}}}}};
const app={root,frame:1,timeScale:1,graphicsDevice:{canvas,width:936,height:280},systems:{collision:{store:{}}}};
globalThis.pc={Application:{getApplication(){return app}}};
const observe=eval(SOURCE);assert.throws(()=>observe.setTutorialLookup('verify'));
observe.setObserverDiagnostics(true);observe.setTutorialLookup('verify');
let row=observe();assert.equal(row.tutorial.active,true);assert.equal(row.observerBreakdown.lookup_match,true);
assert.equal(row.observerBreakdown.lookup_order,'native-first');
tutorial.script.runnerTutorial._active=false;
row=observe();assert.equal(row.tutorial.active,false);assert.equal(row.observerBreakdown.lookup_order,'iterative-first');
remove(tutorial);row=observe();assert.equal(row.tutorial.active,false);assert.equal(row.observerBreakdown.lookup_match,true);
const fresh=add(root,make('RunnerTutorial'));fresh.script={runnerTutorial:{_active:true}};
row=observe();assert.equal(row.tutorial.active,true);assert.equal(row.observerBreakdown.lookup_match,true);
// A new named entity with a missing component is still unknown, not absent.
remove(fresh);const incomplete=add(root,make('RunnerTutorial'));
row=observe();assert.equal(row.tutorial.active,null);assert.equal(row.observerBreakdown.lookup_match,true);
remove(incomplete);
const group=add(root,make('Group')),first=add(group,make('RunnerTutorial'));
first.script={runnerTutorial:{_active:false}};
const second=add(root,make('RunnerTutorial'));second.script={runnerTutorial:{_active:true}};
row=observe();assert.equal(row.tutorial.active,false);assert.equal(row.observerBreakdown.lookup_match,true);
// Different native semantics must fail verification, never silently fallback.
const original=root.findByName;root.findByName=name=>name==='RunnerTutorial'?second:original.call(root,name);
row=observe();assert.equal(row.observerBreakdown.lookup_match,false);assert.equal(row.tutorial.active,null);
root.findByName=original;
// Malformed/cyclic graphs terminate and cannot certify tutorial completion.
observe.setTutorialLookup('iterative');const cycle=make('Cycle');cycle.children=[cycle];root.children.unshift(cycle);
row=observe();assert.equal(row.observerBreakdown.lookup_complete,false);assert.equal(row.tutorial.active,null);
assert.equal(row.observerBreakdown.lookup_visited,65536);root.children.shift();
row=observe();assert.equal(row.observerBreakdown.lookup_complete,true);assert.equal(row.tutorial.active,false);
assert.equal(row.observerBreakdown.native_lookup_ms,null);
// Disabling diagnostics resets the experiment rather than changing normal reads.
observe.setObserverDiagnostics(false);assert(!('observerBreakdown' in observe()));
'''.replace('SOURCE',json.dumps(CREATE_SAMPLER))
        process=subprocess.run(['node','-e',program],capture_output=True,text=True,timeout=10)
        self.assertEqual(process.returncode,0,process.stderr)


if __name__=='__main__':unittest.main()

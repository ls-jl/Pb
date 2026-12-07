// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <memory>
#include <vector>
union Arg {int32_t i;uint32_t u;const char* s;void* o;int32_t h;};
struct Wl {
 enum Kind {Compositor,Subcompositor,Shm,Parent,Surface,Sub,Pool,Buffer,Region};
 struct Node {Kind kind;bool alive=true;std::vector<std::array<int,4>> rects;};
 Node compositor{Compositor,true,{}},subcompositor{Subcompositor,true,{}},shared{Shm,true,{}},parent{Parent,true,{}};
 int surfaceType=1,subType=2,poolType=3,bufferType=4,regionType=5;
 void* surface=&surfaceType;void* subsurface=&subType;void* shmPool=&poolType;
 void* buffer=&bufferType;void* region=&regionType;
 std::vector<std::unique_ptr<Node>> nodes;
 int creates=0,fail=0,destroys=0;bool failListen=false,attached=false,committed=false;
 std::vector<unsigned> subRequests;std::array<int,2> position{};
 std::vector<std::array<int,4>> input{{1,2,3,4}},opaque{{1,2,3,4}};
 void* make(void* owner,uint32_t opcode,Arg* args,void* type,uint32_t version) {
  auto* node=static_cast<Node*>(owner);assert(node && node->alive);
  Kind kind;
  if(type==surface){assert(node->kind==Compositor && opcode==0 && version==4);kind=Surface;}
  else if(type==subsurface){assert(node->kind==Subcompositor && opcode==1 && version==1);
   assert(static_cast<Node*>(args[1].o)->kind==Surface && args[2].o==&parent);kind=Sub;}
  else if(type==shmPool){assert(node->kind==Shm && opcode==0 && version==1);
   assert(args[1].h==7 && args[2].i==260);kind=Pool;}
  else if(type==buffer){assert(node->kind==Pool && opcode==0 && version==1);
   assert(!args[1].i && args[2].i==65 && args[3].i==1 && args[4].i==260 && !args[5].u);kind=Buffer;}
  else {assert(type==region && node->kind==Compositor && opcode==1 && version==1);kind=Region;}
  if(++creates==fail)return nullptr;
  nodes.emplace_back(new Node{kind,true,{}});return nodes.back().get();
 }
 int listen(void* object,void(**)(void),void* data) {
  assert(static_cast<Node*>(object)->kind==Buffer && !data);return failListen?-1:0;
 }
 void send(void* object,uint32_t opcode,Arg* args) {
  auto* node=static_cast<Node*>(object);assert(node && node->alive);
  if(node->kind==Region){assert(opcode==1);node->rects.push_back({args[0].i,args[1].i,args[2].i,args[3].i});}
  else if(node->kind==Sub){subRequests.push_back(opcode);
   if(opcode==1)position={args[0].i,args[1].i};
   else if(opcode==2)assert(args[0].o==&parent);else assert(opcode==5 && !args);
  } else {
   assert(node->kind==Surface);
   if(opcode==4||opcode==5){auto* r=static_cast<Node*>(args[0].o);assert(r && r->alive && r->kind==Region);
    (opcode==4?opaque:input)=r->rects;
   } else if(opcode==1){assert(static_cast<Node*>(args[0].o)->kind==Buffer);attached=true;}
   else if(opcode==2){assert(args[0].i==0 && args[1].i==0 && args[2].i==65 && args[3].i==1);}
   else {assert(opcode==6 && !args && attached);committed=true;}
  }
 }
 void dispose(void*& object,uint32_t opcode=0) {
  if(!object)return;
  auto* node=static_cast<Node*>(object);assert(node->alive);
  assert(opcode==(node->kind==Pool?1u:0u));node->alive=false;object=nullptr;++destroys;
 }
 void assertDrained(){assert(std::none_of(nodes.begin(),nodes.end(),[](const auto& n){return n->alive;}));}
};
PRODUCTION_REGIONS
PRODUCTION_SUBSURFACE
PRODUCTION_GUARD
PRODUCTION_RELEASE
PRODUCTION_CONFIGURE
int main() {
 for(int fail=0;fail<=6;++fail) {
  Wl a;a.fail=fail;CompositionGuard guard;
  bool ok=configureCompositionGuard(a,&a.compositor,&a.subcompositor,&a.shared,&a.parent,7,65,1,367,126,guard);
  assert(ok==(fail==0));
  if(ok){assert(a.input.empty() && a.opaque.empty() && a.attached && a.committed);
   assert((a.position==std::array<int,2>{367,126}));
   assert((a.subRequests==std::vector<unsigned>{1,2,5}));assert(!guard.pool);}
  guard.reset(a);a.assertDrained();int destroys=a.destroys;guard.reset(a);assert(a.destroys==destroys);
 }
 {Wl a;a.failListen=true;CompositionGuard guard;
  assert(!configureCompositionGuard(a,&a.compositor,&a.subcompositor,&a.shared,&a.parent,7,65,1,0,0,guard));
  assert(!a.attached && !a.committed);guard.reset(a);a.assertDrained();}
 for(auto size:{std::array<int,2>{0,1},{1,0},{2049,1},{2048,2}}){
  Wl a;CompositionGuard guard;
  assert(!configureCompositionGuard(a,&a.compositor,&a.subcompositor,&a.shared,&a.parent,7,size[0],size[1],0,0,guard));
  assert(!a.creates);guard.reset(a);a.assertDrained();
 }
}

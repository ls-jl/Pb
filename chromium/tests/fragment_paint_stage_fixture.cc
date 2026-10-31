#include <cassert>
#include <iostream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

/* PAINT_PHASE_ENUM */
struct PhysicalOffset {
  int value=0;
  PhysicalOffset operator+(PhysicalOffset other)const{return {value+other.value};}
};
struct PaintInfo {
  PaintPhase phase;
  PaintInfo ForDescendants()const{return *this;}
};
struct PhysicalFragment {
  int id;bool self,floating;
  bool IsBox()const{return true;}
  bool HasSelfPaintingLayer()const{return self;}
  bool IsFloating()const{return floating;}
};
struct PhysicalFragmentLink {
  const PhysicalFragment* fragment;
  PhysicalOffset offset;
  const PhysicalFragment& operator*()const{return *fragment;}
};
struct PhysicalBoxFragment:PhysicalFragment {
  std::vector<PhysicalFragmentLink> children;
  bool IsInlineFormattingContext()const{return false;}
  const auto& Children()const{return children;}
};
template<typename T>const T& To(const PhysicalFragment& f){return static_cast<const T&>(f);}
using Events=std::vector<std::tuple<int,int,int,int>>;
static Events events;
static int throw_id=-1;
static void record(int kind,int id,PaintPhase phase,PhysicalOffset offset) {
  events.emplace_back(kind,id,static_cast<int>(phase),offset.value);
  if(id==throw_id)throw std::runtime_error("boundary");
}
struct TraceState {bool enabled=false;int opens=0,closes=0,phase=-1;} traces;
struct Scope {
  bool enabled;
  Scope(const char* category,const char* name,const char* key,int phase):enabled(traces.enabled) {
    assert(std::string(category)=="disabled-by-default-blink.debug.layout");
    assert(std::string(name)=="Pen.FragmentBlockChildren"&&std::string(key)=="phase");
    if(enabled){++traces.opens;traces.phase=phase;}
  }
  ~Scope(){if(enabled)++traces.closes;}
};
#define TRACE_DISABLED_BY_DEFAULT(name) "disabled-by-default-" name
#define TRACE_EVENT(...) Scope scope(__VA_ARGS__)
#define DCHECK(value) assert(value)
#define DECLARE_PAINTER(Name) \
class Name { \
 public: \
  explicit Name(const PhysicalBoxFragment& box):box_fragment_(box){} \
  void PaintBlockChildren(const PaintInfo&,PhysicalOffset); \
  void PaintObject(const PaintInfo& info,PhysicalOffset offset){record(1,box_fragment_.id,info.phase,offset);} \
  void MaybePaintReplacedNormalFlowInline(const PhysicalFragment& f,const PaintInfo& info){record(0,f.id,info.phase,{});} \
  void PaintBlockChild(const PhysicalFragmentLink& f,const PaintInfo& info,const PaintInfo& descendants,PhysicalOffset offset){ \
    assert(info.phase==descendants.phase);record(2,(*f).id,info.phase,offset+f.offset); \
  } \
 private:const PhysicalBoxFragment& box_fragment_; \
};
DECLARE_PAINTER(BaselinePainter)
DECLARE_PAINTER(CandidatePainter)
/* BASELINE_METHOD */
/* CANDIDATE_METHOD */

int main() {
  unsigned cases=0;
  for(unsigned bits=0;bits<256;++bits) {
    std::vector<PhysicalBoxFragment> children;children.reserve(4);
    for(int i=0;i<4;++i)children.push_back({{i+1,bool(bits&(1u<<(i*2))),bool(bits&(1u<<(i*2+1)))},{}});
    PhysicalBoxFragment root{{0,false,false},{}};
    for(const auto& f:children)root.children.push_back({&f,{f.id*11}});
    for(PaintPhase phase:{PaintPhase::kForeground,PaintPhase::kTextClip,PaintPhase::kMask,PaintPhase::kDescendantBlockBackgroundsOnly}) {
      for(int fail=-1;fail<5;++fail)for(bool enabled:{false,true}) {
        throw_id=fail;events.clear();traces={false};bool old_threw=false,new_threw=false;
        try{BaselinePainter(root).PaintBlockChildren({phase},{7});}catch(const std::runtime_error&){old_threw=true;}
        Events old=events;events.clear();traces={enabled};
        try{CandidatePainter(root).PaintBlockChildren({phase},{7});}catch(const std::runtime_error&){new_threw=true;}
        assert(old==events&&old_threw==new_threw);
        if(enabled&&!traces.opens){std::cout<<"REQUIRED_SCOPE_MISSING\n";return 5;}
        assert(traces.opens==int(enabled)&&traces.closes==int(enabled));
        assert(!enabled||traces.phase==static_cast<int>(phase));
        ++cases;
      }
    }
  }
  std::cout<<"actual fragment-child method cases="<<cases<<"\n";
}

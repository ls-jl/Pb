#include <cassert>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

// Native storage, IDL conversion and Oilpan are boundaries. The iterator class
// below is extracted verbatim from pinned Chromium, not reimplemented here.
namespace webrtc {
struct RTCStats {
  std::string name;
  bool visible;
  const std::string& id() const { return name; }
};
}
struct Backing {
  static int live;
  std::vector<webrtc::RTCStats> rows;
  explicit Backing(unsigned size,unsigned mask) {
    ++live;
    for(unsigned i=0;i<size;++i)rows.push_back({std::to_string(i),bool(mask&(1u<<(i%8)))});
  }
  ~Backing(){--live;}
};
int Backing::live=0;
class RTCStatsReportPlatform {
 public:
  static int handles;
  explicit RTCStatsReportPlatform(std::shared_ptr<Backing> state):state_(std::move(state)){++handles;}
  ~RTCStatsReportPlatform(){--handles;}
  const webrtc::RTCStats* NextStats(){return index_<state_->rows.size()?&state_->rows[index_++]:nullptr;}
 private:
  std::shared_ptr<Backing> state_;
  size_t index_=0;
};
int RTCStatsReportPlatform::handles=0;
struct RTCStatsReport {};
struct ScriptState {bool expose=true;};
struct String {
  std::string value;
  static String FromUtf8(const std::string& value){return {value};}
};
struct RTCStats {std::string value;};
struct ScriptObject {
  std::string value;
  static ScriptObject From(ScriptState*,RTCStats* value){return {value->value};}
};
template<typename T>struct PairSyncIterable {
  struct IterationSource {
    virtual ~IterationSource()=default;
    virtual bool FetchNextItem(ScriptState*,String&,ScriptObject&)=0;
  };
};
bool ExposeHardwareCapabilityStats(ScriptState* state){return state->expose;}
static std::string fail_on;
RTCStats* RTCStatsToIDL(ScriptState*,const webrtc::RTCStats& value,bool expose) {
  if(value.name==fail_on)throw std::runtime_error("IDL boundary");
  static RTCStats result;
  if(!expose || !value.visible)return nullptr;
  result.value=value.name;return &result;
}

/* ACTUAL_ITERATOR */

static std::vector<std::string> consume(RTCStatsReportIterationSource& source,ScriptState& script) {
  String key;ScriptObject value;std::vector<std::string> rows;
  while(source.FetchNextItem(&script,key,value)) {
    assert(key.value==value.value);rows.push_back(key.value);
  }
  for(int i=0;i<3;++i)assert(!source.FetchNextItem(&script,key,value));
  return rows;
}

int main() {
  unsigned cases=0;
  for(unsigned mask=0;mask<256;++mask)for(unsigned size:{0u,1u,3u,17u})for(bool keep_owner:{false,true}) {
    auto owner=std::make_shared<Backing>(size,mask);
    std::weak_ptr<Backing> weak=owner;ScriptState script;
    std::vector<std::string> expected;
    for(const auto& value:owner->rows)if(value.visible)expected.push_back(value.name);
    RTCStatsReportIterationSource first(std::make_unique<RTCStatsReportPlatform>(owner));
    RTCStatsReportIterationSource second(std::make_unique<RTCStatsReportPlatform>(owner));
    if(!keep_owner)owner.reset();
    assert(consume(first,script)==expected);
    if(RTCStatsReportPlatform::handles!=1){std::cout<<"EXHAUSTED_HANDLE_RETAINED\n";return 6;}
    assert(!weak.expired());
    assert(consume(second,script)==expected);
    assert(RTCStatsReportPlatform::handles==0 && weak.expired()!=keep_owner);
    owner.reset();assert(weak.expired() && Backing::live==0);++cases;
  }
  // Early abandonment must keep a second, unexhausted handle usable.
  {
    auto owner=std::make_shared<Backing>(3,255);std::weak_ptr<Backing> weak=owner;
    auto early=std::make_unique<RTCStatsReportIterationSource>(std::make_unique<RTCStatsReportPlatform>(owner));
    RTCStatsReportIterationSource remaining(std::make_unique<RTCStatsReportPlatform>(owner));
    owner.reset();ScriptState script;String key;ScriptObject value;
    assert(early->FetchNextItem(&script,key,value) && key.value=="0");early.reset();
    assert(RTCStatsReportPlatform::handles==1 && !weak.expired());
    assert(consume(remaining,script)==std::vector<std::string>({"0","1","2"}));
    assert(weak.expired());
  }
  // Conversion failures are not successful exhaustion and may not release an
  // active cursor. Suppressed stats still need to drain before final release.
  for(bool expose:{false,true}) {
    auto owner=std::make_shared<Backing>(3,255);std::weak_ptr<Backing> weak=owner;
    RTCStatsReportIterationSource source(std::make_unique<RTCStatsReportPlatform>(owner));
    owner.reset();ScriptState script{expose};String key;ScriptObject value;fail_on="0";
    bool threw=false;try{source.FetchNextItem(&script,key,value);}catch(const std::runtime_error&){threw=true;}
    assert(threw && RTCStatsReportPlatform::handles==1 && !weak.expired());fail_on.clear();
    assert(consume(source,script)==(expose?std::vector<std::string>({"1","2"}):std::vector<std::string>{}));
    assert(weak.expired());
  }
  assert(Backing::live==0 && RTCStatsReportPlatform::handles==0);
  std::cout<<"actual RTCStats iterator: "<<cases<<" shared/exhausted/filtered cases; early/failure/idempotent release passed\n";
}

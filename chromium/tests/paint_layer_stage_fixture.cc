// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Compile the actual pinned painter methods against collection/trace boundaries.
#include <algorithm>
#include <cassert>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <tuple>
#include <vector>
#include <string_view>

using wtf_size_t = unsigned;
using PaintFlags = unsigned;
/* PAINT_PHASE_ENUM */
struct GraphicsContext {};
struct FragmentData {};
struct PhysicalBoxFragment {};
static bool trace_enabled=false,throw_fragment=false;
static unsigned scopes_closed=0,fragment_scope=0;
static std::vector<int> trace_phases;
static std::vector<std::tuple<int,unsigned,bool,unsigned>> visits;
struct TraceScope {
  bool active;
  template<typename Read> TraceScope(std::string_view category,std::string_view name,
                                    std::string_view label,Read read):active(trace_enabled) {
    assert(category=="disabled-by-default-blink.debug" && name=="Pen.PaintLayerPhase" && label=="phase");
    if(active)trace_phases.push_back(read());
  }
  ~TraceScope(){if(active)++scopes_closed;}
};
#define TRACE_DISABLED_BY_DEFAULT(value) "disabled-by-default-" value
#define TRACE_EVENT(category,name,label,value) TraceScope trace_scope(category,name,label,[&](){return value;})
#define DCHECK(value) assert(value)
struct ScopedDisplayItemFragment {
  ScopedDisplayItemFragment(GraphicsContext&,unsigned index){assert(!fragment_scope);fragment_scope=index;}
  ~ScopedDisplayItemFragment(){fragment_scope=0;}
};
struct Document {bool forced=false;bool InForcedColorsMode()const{return forced;}};
struct Object {Document document;bool multiple=false;std::vector<FragmentData> fragments;
  Document& GetDocument(){return document;}};
struct Box {std::vector<PhysicalBoxFragment> fragments;
  const PhysicalBoxFragment* GetPhysicalFragment(unsigned index)const{return &fragments.at(index);}};
struct Layer {
  Object object;Box box;bool physical=false,floats=false,outlines=false;
  Box* GetLayoutBoxWithBlockFragments(){return physical?&box:nullptr;}
  Object& GetLayoutObject(){return object;}
  bool NeedsPaintPhaseFloat()const{return floats;}
  bool NeedsPaintPhaseDescendantOutlines()const{return outlines;}
};
static bool CanPaintMultipleFragments(const Object& object){return object.multiple;}
static const std::vector<FragmentData>& FragmentDataIterator(const Object& object){return object.fragments;}
struct RuntimeEnabledFeatures {
  static bool checking;
  static bool PaintUnderInvalidationCheckingEnabled(){return checking;}
};
bool RuntimeEnabledFeatures::checking=false;
template<typename Derived> struct PainterBoundary {
  Layer& paint_layer_;
  explicit PainterBoundary(Layer& layer):paint_layer_(layer){}
  void PaintFragmentWithPhase(PaintPhase phase,const FragmentData&,unsigned index,
      const PhysicalBoxFragment* physical,GraphicsContext&,PaintFlags) {
    visits.emplace_back(static_cast<int>(phase),index,physical!=nullptr,fragment_scope);
    if(throw_fragment && index==1)throw std::runtime_error("fragment failure");
  }
};
struct BaselinePainter:PainterBoundary<BaselinePainter> {
  using PainterBoundary::PainterBoundary;
  void PaintWithPhase(PaintPhase,GraphicsContext&,PaintFlags);
  void PaintForegroundPhases(GraphicsContext&,PaintFlags);
};
struct CandidatePainter:PainterBoundary<CandidatePainter> {
  using PainterBoundary::PainterBoundary;
  void PaintWithPhase(PaintPhase,GraphicsContext&,PaintFlags);
  void PaintForegroundPhases(GraphicsContext&,PaintFlags);
};
/* BASELINE_METHODS */
/* CANDIDATE_METHODS */
int main() {
  GraphicsContext context;
  for(unsigned bits=0;bits<128;++bits) {
    Layer layer;
    layer.object.fragments.resize(bits&1?3:1);layer.box.fragments.resize(3);
    layer.physical=bits&2;layer.object.multiple=bits&4;layer.object.document.forced=bits&8;
    layer.floats=bits&16;layer.outlines=bits&32;RuntimeEnabledFeatures::checking=bits&64;
    visits.clear();trace_enabled=false;BaselinePainter(layer).PaintForegroundPhases(context,0);
    auto baseline=visits;
    for(bool enabled:{false,true}) {
      visits.clear();trace_phases.clear();scopes_closed=0;trace_enabled=enabled;
      CandidatePainter(layer).PaintForegroundPhases(context,0);
      assert(visits==baseline && fragment_scope==0);
      std::vector<int> expected;
      for(auto [phase,index,physical,scope]:baseline)if(expected.empty() || expected.back()!=phase)expected.push_back(phase);
      assert(trace_phases==(enabled?expected:std::vector<int>{}));
      assert(scopes_closed==trace_phases.size());
    }
  }
  Layer layer;layer.physical=true;layer.object.fragments.resize(3);layer.box.fragments.resize(3);
  trace_enabled=true;throw_fragment=true;trace_phases.clear();scopes_closed=0;
  try {CandidatePainter(layer).PaintWithPhase(PaintPhase::kForeground,context,0);assert(false);}
  catch(const std::runtime_error&) {assert(fragment_scope==0 && scopes_closed==1);}
  std::cout<<"actual painter:128 fragment/phase/cache-policy configurations, disabled tracing and exception cleanup passed\n";
}

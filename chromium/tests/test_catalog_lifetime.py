# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Production catalog selection/refresh lifecycle; HTTP and JSON boundaries mocked.

The real parser/package tests run separately against pinned Chromium libraries.
"""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
source=(ROOT/'chromium/embedder/pen_catalog.cc').read_text()
fixture=r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <deque>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <tuple>
#include <utility>
#include <vector>
struct GURL {std::string value;explicit GURL(std::string s={}):value(std::move(s)){};};
namespace base {
struct Epoch {uint64_t value=0;bool alive=true;};
template<class T>struct WeakPtr {
  T* owner;std::shared_ptr<Epoch> epoch;uint64_t value;
  explicit operator bool()const{return epoch->alive && epoch->value==value;}
  T* operator->()const{assert(bool(*this));return owner;}
};
template<class T>struct WeakPtrFactory {
  T* owner;std::shared_ptr<Epoch> epoch=std::make_shared<Epoch>();
  explicit WeakPtrFactory(T* p):owner(p){}~WeakPtrFactory(){epoch->alive=false;}
  void InvalidateWeakPtrs(){++epoch->value;}
  WeakPtr<T> GetWeakPtr(){return {owner,epoch,epoch->value};}
};
template<class F,class... Args>auto BindOnce(F function,Args... args) {
  return [function,bound=std::make_tuple(std::move(args)...)](auto... tail)mutable {
    return std::apply([&](auto... head){return std::invoke(function,std::move(head)...,std::move(tail)...);},std::move(bound));
  };
}
} // namespace base
namespace net {constexpr int OK=0;}
namespace pen::catalog {
constexpr size_t kJsonLimit=2097152;
struct Source {std::string id;GURL root;};
struct Entry {std::string id;GURL detail;};
struct Index {std::vector<Entry> entries;};
struct Detail {std::string id,value;};
GURL Resource(const GURL& root,const char* path){return GURL(root.value+path);}
std::optional<Index> ParseIndex(const GURL&,const std::string& text) {
  if(text=="bad")return {};
  return Index{{{"a",GURL("a.json")},{"b",GURL("b.json")}}};
}
std::optional<Detail> ParseDetail(const GURL&,const Entry& entry,const std::string& text) {
  return text=="bad"?std::nullopt:std::optional<Detail>(Detail{entry.id,text});
}
struct Network {
  using Reply=std::function<void(int,std::optional<std::string>)>;
  std::deque<Reply> pending;
  template<class F>void Fetch(const GURL&,const GURL&,size_t,F reply){pending.push_back(std::move(reply));}
  void Cancel(){pending.clear();}
  Reply Take(){assert(!pending.empty());auto reply=std::move(pending.front());pending.pop_front();return reply;}
  void Complete(std::string text,int code=0){auto reply=Take();reply(code,text);}
};
struct Catalog {
  Source source_;std::string selected_,error_;std::optional<Index> index_;std::optional<Detail> detail_;
  Network network_;bool stopped_=false,loading_=false,index_loading_=false,notification_pending_=false,image_busy_=false;
  uint64_t detail_generation_=0;size_t image_bytes_=0;unsigned notifications=0;
  std::map<std::string,int> images_;std::deque<std::string> image_lru_;std::set<std::string> image_failed_;std::deque<GURL> image_queue_;
  base::WeakPtrFactory<Catalog> weak_{this};
  void Changed(){++notifications;}
  void Select(Source,bool reload=false);void Open(std::string);void Stop();
};
PRODUCTION_SELECT
PRODUCTION_OPEN
PRODUCTION_STOP
}
int main() {
  using namespace pen::catalog;Catalog c;const Source one{"one",GURL("one/")},two{"two",GURL("two/")};
  c.Select(one);assert(c.loading_ && c.index_loading_ && c.network_.pending.size()==1);
  c.network_.Complete("index");assert(c.index_ && !c.loading_);
  c.Open("a");auto late_a=c.network_.Take();c.Open("b");
  late_a(0,"old-a");assert(!c.detail_ && c.loading_);
  c.network_.Complete("new-b");assert(c.detail_->id=="b" && c.detail_->value=="new-b");
  c.Open("a");auto missing_late=c.network_.Take();c.Open("missing");
  assert(c.error_=="store_not_found" && !c.loading_ && !c.detail_);
  missing_late(0,"old-a");assert(!c.detail_ && c.error_=="store_not_found");
  c.Open("a");c.network_.Complete("retained");
  c.Open("a");assert(c.detail_->value=="retained" && c.loading_);
  c.network_.Complete("bad");assert(c.detail_->value=="retained" && c.error_=="store_invalid_catalog");
  c.Select(one,true);assert(c.index_ && c.detail_->value=="retained" && c.index_loading_);
  c.network_.Complete("bad");assert(c.index_ && c.detail_->value=="retained" && !c.loading_ &&
      c.error_=="store_invalid_catalog" && c.network_.pending.empty());
  c.Select(one,true);c.Open("b");assert(c.network_.pending.size()==1 && c.loading_ && !c.detail_);
  c.network_.Complete("fresh-index");assert(c.network_.pending.size()==1 && c.loading_);
  c.network_.Complete("fresh-b");assert(c.detail_->id=="b" && c.detail_->value=="fresh-b");
  c.Select(one,true);auto old_index=c.network_.Take();c.Select(two);
  old_index(0,"old-index");assert(c.source_.id=="two" && !c.index_ && c.loading_);
  c.network_.Complete("new-index");c.Open("a");auto stopped=c.network_.Take();c.Stop();
  stopped(0,"late");assert(c.stopped_ && !c.detail_ && c.network_.pending.empty());
}
'''
for marker, signature in [('SELECT','void Catalog::Select('),('OPEN','void Catalog::Open('),('STOP','void Catalog::Stop(')]:
    fixture=fixture.replace('PRODUCTION_'+marker,method(source,signature))
with tempfile.TemporaryDirectory(prefix='pb-catalog-lifetime-') as folder:
    path=Path(folder)/'test.cc';binary=Path(folder)/'test';path.write_text(fixture)
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                    '-fno-pie','-no-pie',str(path),'-o',str(binary)],check=True,timeout=60)
    subprocess.run([str(binary)],check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production catalog lifetime: stale detail/index replies, source changes and retained refresh content passed; transport mocked')

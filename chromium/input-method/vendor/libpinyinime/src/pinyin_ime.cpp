// PenChat indexed decoder, adapted from libpinyinime's C API (MIT).
// Copyright 2026 PenChat contributors. Own additions: Apache-2.0.
#include "pinyin_ime.h"
#include "utf8.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <map>
#include <memory>
#include <string>
#include <vector>
namespace {
struct Syllable { std::string letters, numbers; };
struct Node { std::vector<std::pair<uint16_t,uint32_t>> edges; std::vector<uint32_t> words; };
struct Word { std::string text, spelling; double frequency, rank; bool learned=false; };
struct Candidate { std::string text, spelling; size_t consumed=0; double cost=0, penalty=0; unsigned pieces=1; bool corrected=false; };
std::string numbers(const std::string &s) {
  static const char keys[]="22233344455566677778889999";
  std::string out; for(char c:s)if(c>='a'&&c<='z')out+=keys[c-'a']; return out;
}
std::vector<std::string> split(const std::string &s) {
  std::vector<std::string> out; size_t a=0;
  while(a<s.size()){auto b=s.find('\'',a);if(b==std::string::npos)b=s.size();if(b==a)return {};out.push_back(s.substr(a,b-a));a=b+1;}return out;
}
}
struct pinyin_ime_t {
  std::vector<Syllable> syllables;
  std::map<std::string,uint16_t> syllableIds;
  std::vector<Node> nodes{1};
  std::vector<Word> words;
  std::vector<Candidate> candidates;
  std::vector<std::string> exact;
  std::string raw,result,segments;
  double total=1,normalizer=0;
  std::vector<uint32_t> dirtyNodes;
  mutable size_t emitted=0;
  void sortWords(uint32_t node){auto &v=nodes[node].words;std::sort(v.begin(),v.end(),[this](uint32_t a,uint32_t b){return words[a].rank!=words[b].rank?words[a].rank<words[b].rank:words[a].text<words[b].text;});}
  bool t9=false, correction=false;
  size_t correctionStates=0;
  uint16_t syllable(const std::string &s) {
    auto it=syllableIds.find(s);if(it!=syllableIds.end())return it->second;
    auto id=uint16_t(syllables.size());syllableIds[s]=id;syllables.push_back({s,numbers(s)});return id;
  }
  bool add(const std::string &py,const std::string &text,uint32_t frequency,bool learned=false) {
    const auto parts=split(py);if(parts.empty()||parts.size()!=utf8_to_wstring(text).size()||parts.size()>32)return false;
    for(const auto &s:parts)if(s.empty()||s.size()>6||s.find_first_not_of("abcdefghijklmnopqrstuvwxyz")!=std::string::npos||!syllableIds.count(s))return false;
    uint32_t node=0;
    for(const auto &s:parts){auto id=syllableIds[s];uint32_t child=0;for(auto edge:nodes[node].edges)if(edge.first==id){child=edge.second;break;}
      if(!child){child=uint32_t(nodes.size());nodes.emplace_back();nodes[node].edges.emplace_back(id,child);}node=child;}
    for(auto id:nodes[node].words)if(words[id].text==text){auto &w=words[id];if(learned){w.frequency=frequency;w.learned=true;}else{total+=frequency>w.frequency?frequency-w.frequency:0;w.frequency=std::max(w.frequency,double(frequency));}w.rank=-std::log(w.frequency+1)-(w.learned?16.0:0.0);if(learned)dirtyNodes.push_back(node);return true;}
    const auto id=uint32_t(words.size());words.push_back({text,py,double(frequency),-std::log(double(frequency)+1)-(learned?16.0:0.0),learned});nodes[node].words.push_back(id);if(!learned)total+=frequency;else dirtyNodes.push_back(node);return true;
  }
  double cost(const Word &w)const{return normalizer+w.rank;}
  void match(uint32_t node,size_t at,double penalty,std::vector<Candidate> &out,size_t &budget,unsigned depth=0,bool abbreviations=false)const {
    if(!budget||depth>32||out.size()>=2048||emitted>=16384)return;--budget;
    while(at<raw.size()&&raw[at]=='\'')++at;
    for(size_t index=0;index<std::min<size_t>(64,nodes[node].words.size());++index){auto id=nodes[node].words[index];const auto &w=words[id];if(out.size()<2048&&emitted<16384){out.push_back({w.text,w.spelling,at,cost(w),penalty,1});++emitted;}}
    if(at>=raw.size()||out.size()>4096)return;
    for(auto edge:nodes[node].edges){if(!budget)return;
      const auto &s=syllables[edge.first];const bool numeric=raw[at]>='2'&&raw[at]<='9';const auto &key=numeric?s.numbers:s.letters;
      size_t same=0;while(same<key.size()&&at+same<raw.size()&&raw[at+same]==key[same])++same;
      if(same==key.size())match(edge.second,at+same,penalty,out,budget,depth+1,abbreviations);
      // Explicit syllables in a nine-key filter must match exactly.
      if(abbreviations&&!t9&&!numeric){
        for(size_t n=1;n<std::min(key.size(),same+1);++n){
          if(at+n<raw.size()&&raw[at+n]=='\'')continue;
          match(edge.second,at+n,penalty+1.4*(key.size()-n),out,budget,depth+1,abbreviations);
        }
      }else if(numeric&&same&&same<key.size()&&at+same==raw.size()){
        // Incomplete final syllable: only its direct word endings, no suffix guessing.
        for(size_t index=0;index<std::min<size_t>(64,nodes[edge.second].words.size());++index){auto id=nodes[edge.second].words[index];const auto &w=words[id];if(out.size()<2048&&emitted<16384){out.push_back({w.text,w.spelling,raw.size(),cost(w),penalty+1.4*(key.size()-same),1});++emitted;}}
      }
    }
  }
  // QWERTY centre coordinates in half-key units, independent of display pixels.
  static bool adjacent(char a,char b) {
    const std::string rows[]={"qwertyuiop","asdfghjkl","zxcvbnm"};
    int ax=-100,ay=0,bx=100,by=0;
    for(int y=0;y<3;++y){auto x=rows[y].find(a);if(x!=std::string::npos){ax=int(x)*2+y;ay=y;}
      x=rows[y].find(b);if(x!=std::string::npos){bx=int(x)*2+y;by=y;}}
    return a!=b&&std::abs(ax-bx)<=2&&std::abs(ay-by)<=1;
  }
  bool correctionStep(size_t &budget) {
    if(!budget)return false;--budget;++correctionStates;return true;
  }
  void correctedWord(uint32_t node,size_t at,bool edited,std::vector<Candidate> &out) const {
    if(!edited||at<4||out.size()>=256)return;
    for(size_t i=0;i<std::min<size_t>(8,nodes[node].words.size());++i){const auto &w=words[nodes[node].words[i]];
      // A single character is only useful when it covers the entire raw input.
      if(w.spelling.find('\'')==std::string::npos&&at!=raw.size())continue;
      if(out.size()>=256)break;
      out.push_back({w.text,w.spelling,at,cost(w),3.0,1,true});
    }
  }
  void correctionEdge(uint32_t child,const std::string &key,size_t off,size_t at,bool edited,char pending,
                      std::vector<Candidate> &out,size_t &budget,unsigned depth) {
    if(!correctionStep(budget)||out.size()>=256)return;
    if(off==key.size()){correct(child,at,edited,pending,out,budget,depth+1);return;}
    if(pending){if(key[off]==pending)correctionEdge(child,key,off+1,at,true,0,out,budget,depth);return;}
    if(at<raw.size()&&raw[at]==key[off])correctionEdge(child,key,off+1,at+1,edited,0,out,budget,depth);
    if(edited||!budget)return;
    // Apostrophes are hard user boundaries, never editable or transposable.
    if(at<raw.size()&&raw[at]=='\'')return;
    if(at+1<raw.size()&&raw[at+1]!='\''&&raw[at]!=raw[at+1]&&key[off]==raw[at+1])
      correctionEdge(child,key,off+1,at+2,true,raw[at],out,budget,depth);
    if(at<raw.size()&&adjacent(raw[at],key[off]))correctionEdge(child,key,off+1,at+1,true,0,out,budget,depth);
    // Missing typed letter; or an extra typed letter. No recursive edit chaining.
    correctionEdge(child,key,off+1,at,true,0,out,budget,depth);
    if(at<raw.size())correctionEdge(child,key,off,at+1,true,0,out,budget,depth);
  }
  void correct(uint32_t node,size_t at,bool edited,char pending,std::vector<Candidate> &out,size_t &budget,unsigned depth=0) {
    if(depth>32||!correctionStep(budget)||out.size()>=256)return;
    if(at<raw.size()&&raw[at]=='\''){if(pending)return;++at;}
    if(!pending)correctedWord(node,at,edited,out);
    // Explore matching first letters before alternative initial letters. Every
    // attempted edge counts against the same deterministic per-query bound.
    for(int pass=0;pass<2&&budget;++pass)for(auto edge:nodes[node].edges){
      const auto &key=syllables[edge.first].letters;
      bool direct=(!pending&&at<raw.size()&&key[0]==raw[at])||(pending&&key[0]==pending);
      if(direct!=(pass==0))continue;
      correctionEdge(edge.second,key,0,at,edited,pending,out,budget,depth);
      if(!budget)break;
    }
  }
  void search() {
    std::sort(dirtyNodes.begin(),dirtyNodes.end());dirtyNodes.erase(std::unique(dirtyNodes.begin(),dirtyNodes.end()),dirtyNodes.end());
    for(auto node:dirtyNodes)sortWords(node);dirtyNodes.clear();emitted=0;
    normalizer=std::log(total+words.size())+1.5;
    candidates.clear();exact.clear();correctionStates=0;segments=raw;t9=raw.find_first_of("23456789")!=std::string::npos;
    if(raw.empty()||raw.size()>128)return;
    if(raw.find_first_not_of("abcdefghijklmnopqrstuvwxyz'23456789")!=std::string::npos)return;
    size_t budget=65536;
    std::vector<std::vector<Candidate>> matches(raw.size()+1),beam(raw.size()+1);
    match(0,0,0,matches[0],budget);candidates=matches[0];
    beam[0].push_back({"","",0,0,0,0});
    // A small Viterbi beam composes exact words into complete phrases. It does
    // not fabricate missing letters or learn these guesses before confirmation.
    for(size_t at=0;at<raw.size()&&budget;++at){
      if(beam[at].empty())continue;
      if(at)match(0,at,0,matches[at],budget);
      for(const auto &w:matches[at]){
        if(w.consumed<=at||w.penalty!=0)continue;
        for(const auto &prev:beam[at]){
          if(prev.pieces>=16||prev.text.size()+w.text.size()>96)continue;
          Candidate next{prev.text+w.text,prev.spelling+(prev.spelling.empty()?"":"'")+w.spelling,w.consumed,prev.cost+w.cost,0,prev.pieces+1};
          auto &b=beam[w.consumed];bool duplicate=false;for(auto &old:b)if(old.text==next.text){if(old.cost>next.cost)old=next;duplicate=true;break;}
          if(!duplicate)b.push_back(std::move(next));
          std::sort(b.begin(),b.end(),[](const Candidate&a,const Candidate&b){return a.cost<b.cost;});if(b.size()>4)b.resize(4);
        }
      }
    }
    for(const auto &c:beam.back())if(c.pieces>1)candidates.push_back(c);
    bool complete=false;for(const auto &c:candidates)if(c.consumed==raw.size()&&c.penalty==0){complete=true;break;}
    if((!complete||(raw.size()==1&&raw.find_first_of("aeo")==std::string::npos))&&!t9){std::vector<Candidate> fallback;match(0,0,0,fallback,budget,0,true);candidates.insert(candidates.end(),fallback.begin(),fallback.end());}
    // Also consider a small number of full-coverage corrections when the raw
    // spelling has a valid interpretation; keep its first two normal choices.
    const auto letters=raw.size()-std::count(raw.begin(),raw.end(),'\'');
    if(correction&&!t9&&letters>=4&&letters<=32){
      size_t correctionBudget=16384;std::vector<Candidate> extra;
      correct(0,0,false,0,extra,correctionBudget);
      std::sort(extra.begin(),extra.end(),[](const Candidate&a,const Candidate&b){
        if(a.consumed!=b.consumed)return a.consumed>b.consumed;
        return a.cost!=b.cost?a.cost<b.cost:a.text<b.text;});
      const size_t limit=complete?2:8;
      size_t added=0;for(auto &c:extra){if(complete&&c.consumed!=raw.size())continue;bool duplicate=false;for(auto &old:candidates)if(old.text==c.text){
          duplicate=true;if(c.consumed>old.consumed){old=std::move(c);++added;}break;}
        if(!duplicate){candidates.push_back(std::move(c));++added;}if(added==limit)break;}
    }
    std::sort(candidates.begin(),candidates.end(),[this](const Candidate&a,const Candidate&b){
      // Full normal/abbreviated candidates, corrections, then partial matches.
      const int acat=a.corrected?1:(a.consumed==raw.size()?0:2),bcat=b.corrected?1:(b.consumed==raw.size()?0:2);
      if(acat!=bcat)return acat<bcat;
      if(a.consumed!=b.consumed)return a.consumed>b.consumed;
      const double ac=a.cost+a.penalty,bc=b.cost+b.penalty;if(ac!=bc)return ac<bc;return a.text<b.text;
    });
    // Reserve two visible alternatives without displacing the first two full
    // normal candidates. Remaining normal choices retain their relative order.
    size_t full=0;while(full<candidates.size()&&!candidates[full].corrected&&candidates[full].consumed==raw.size())++full;
    size_t corrections=0;while(full+corrections<candidates.size()&&candidates[full+corrections].corrected)++corrections;
    if(full>2&&corrections)std::rotate(candidates.begin()+2,candidates.begin()+full,candidates.begin()+full+std::min<size_t>(2,corrections));
    std::vector<Candidate> unique;for(auto &c:candidates){bool seen=false;for(const auto &u:unique)if(u.text==c.text){seen=true;break;}if(!seen)unique.push_back(std::move(c));if(unique.size()==64)break;}candidates=std::move(unique);
    if(t9){size_t at=raw.find_first_of("23456789");const auto remaining=raw.substr(at);
      for(const auto &s:syllables)if(remaining.compare(0,s.numbers.size(),s.numbers)==0)exact.push_back(s.letters);
      std::sort(exact.begin(),exact.end(),[](const std::string&a,const std::string&b){return a.size()!=b.size()?a.size()>b.size():a<b;});}
  }
};
extern "C" {
pinyin_ime_t* pinyin_ime_init(const char *table,const char *dictionary) {
  if(!table||!dictionary)return nullptr;
  try {for(auto path:{table,dictionary}){std::ifstream bound(path,std::ios::binary|std::ios::ate);if(!bound||bound.tellg()<=0||bound.tellg()>6*1024*1024)return nullptr;}std::unique_ptr<pinyin_ime_t> e(new pinyin_ime_t);std::ifstream p(table);std::string line;
    while(std::getline(p,line)){const auto comma=line.find(',');if(comma==std::string::npos)continue;const auto py=line.substr(0,comma);if(py.empty()||py.size()>6||py.find_first_not_of("abcdefghijklmnopqrstuvwxyz")!=std::string::npos)return nullptr;
      e->syllable(py);if(e->syllables.size()>512)return nullptr;
      for(wchar_t c:utf8_to_wstring(line.substr(comma+1)))if(c>0x3000)e->add(py,wstring_to_utf8(std::wstring(1,c)),0);
    }
    if(e->syllables.empty())return nullptr;
    std::ifstream d(dictionary);std::string py,text;size_t count=0,loaded=0;uint32_t weight;
    while(d>>py){if(!(d>>count)||count>65536||py.size()>128)return nullptr;for(size_t i=0;i<count;++i){if(!(d>>text>>weight)||text.size()>128)return nullptr;e->add(py,text,weight);if(++loaded>250000)return nullptr;}}
    if(!d.eof()||!loaded)return nullptr;
    for(uint32_t i=0;i<e->nodes.size();++i){std::sort(e->nodes[i].edges.begin(),e->nodes[i].edges.end());e->sortWords(i);}
    return e.release();
  }catch(...){return nullptr;}
}
void pinyin_ime_destroy(pinyin_ime_t *e){delete e;}
void pinyin_ime_set_correction(pinyin_ime_t *e,int enabled){if(e)e->correction=enabled!=0;}
int pinyin_ime_candidate_corrected(pinyin_ime_t *e,uint32_t i){return e&&i<e->candidates.size()&&e->candidates[i].corrected;}
uint32_t pinyin_ime_correction_states(pinyin_ime_t *e){return e?uint32_t(e->correctionStates):0;}
int pinyin_ime_input(pinyin_ime_t *e,const char *raw){if(!e||!raw)return PINYIN_IME_ERR_INVALID_ARG;try{e->raw=raw;e->result.clear();e->search();return e->raw.size()<=128?PINYIN_IME_OK:PINYIN_IME_ERR_BAD_PINYIN;}catch(...){return PINYIN_IME_ERR_INVALID_ARG;}}
int pinyin_ime_get_candidate_count(pinyin_ime_t *e){return e?int(e->candidates.size()):0;}
const char* pinyin_ime_get_candidate(pinyin_ime_t *e,uint32_t i){return e&&i<e->candidates.size()?e->candidates[i].text.c_str():nullptr;}
const char* pinyin_ime_candidate_pinyin(pinyin_ime_t *e,uint32_t i){return e&&i<e->candidates.size()?e->candidates[i].spelling.c_str():nullptr;}
int pinyin_ime_candidate_consumed(pinyin_ime_t *e,uint32_t i){if(!e||i>=e->candidates.size())return -1;auto n=e->candidates[i].consumed;if(!e->t9)return int(n);return int(n-std::count(e->raw.begin(),e->raw.begin()+n,'\''));}
int pinyin_ime_user_word(pinyin_ime_t *e,const char *py,const char *word,uint32_t frequency){if(!e||!py||!word)return PINYIN_IME_ERR_INVALID_ARG;try{return e->add(py,word,frequency,true)?PINYIN_IME_OK:PINYIN_IME_ERR_INVALID_ARG;}catch(...){return PINYIN_IME_ERR_INVALID_ARG;}}
const char* pinyin_ime_get_segments(pinyin_ime_t *e){return e?e->segments.c_str():nullptr;}
const char* pinyin_ime_get_result(pinyin_ime_t *e){return e?e->result.c_str():nullptr;}
int pinyin_ime_is_finished(pinyin_ime_t *e){return !e||e->raw.empty();}
int pinyin_ime_get_k9_exact_count(pinyin_ime_t *e){return e?int(e->exact.size()):0;}
const char* pinyin_ime_get_k9_exact(pinyin_ime_t *e,uint32_t i){return e&&i<e->exact.size()?e->exact[i].c_str():nullptr;}
int pinyin_ime_select(pinyin_ime_t *e,uint32_t i){if(!e||i>=e->candidates.size())return PINYIN_IME_ERR_INDEX;auto c=e->candidates[i];e->raw.erase(0,c.consumed);auto result=e->result+c.text;e->search();e->result=result;return PINYIN_IME_OK;}
int pinyin_ime_select_k9_exact(pinyin_ime_t *e,uint32_t i){if(!e||i>=e->exact.size())return PINYIN_IME_ERR_INDEX;auto py=e->exact[i];auto a=e->raw.find_first_of("23456789");e->raw.replace(a,py.size(),py+"'");e->search();return PINYIN_IME_OK;}
int pinyin_ime_save(pinyin_ime_t*,const char*){return PINYIN_IME_ERR_IO;} // Read-only base resources.
}

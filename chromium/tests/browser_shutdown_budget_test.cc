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
#include "pen_browser_store.h"
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <iostream>
#include <mutex>
#include <sqlite3.h>
#include <thread>

int main(int argc, char** argv) {
  assert(argc==3);
  const std::string mode=argv[2];
  assert(mode=="released" || mode=="held" || mode=="ordinary");
  const bool release=mode!="held";
  std::mutex mutex;std::condition_variable changed;
  bool ready=false,start=false,entered=false;
  pen::BrowserStore* live=nullptr;
  bool selected=false,saved=false;
  std::thread worker([&] {
    pen::BrowserStore store;pen::BrowserSnapshot state;
    assert(store.Open(argv[1]) && store.Load(false,&state));
    int64_t profile=0;assert(store.CreateProfile("OTHER",&profile));
    pen::StoredTab tab;tab.id=1;tab.active=true;tab.url="https://example.test/original";
    assert(store.SaveSession(1,{tab},2,0));
    {
      std::unique_lock<std::mutex> lock(mutex);live=&store;ready=true;changed.notify_all();
      changed.wait(lock,[&]{return start;});entered=true;changed.notify_all();
    }
    selected=store.SelectProfile(profile,false);
    tab.title="final";
    saved=store.SaveSession(1,{tab},2,0);
  });
  std::unique_lock<std::mutex> lock(mutex);changed.wait(lock,[&]{return ready;});
  sqlite3* writer=nullptr;
  assert(sqlite3_open((std::string(argv[1])+"/browser.sqlite3").c_str(),&writer)==SQLITE_OK);
  assert(sqlite3_exec(writer,"BEGIN IMMEDIATE",nullptr,nullptr,nullptr)==SQLITE_OK);
  start=true;changed.notify_all();changed.wait(lock,[&]{return entered;});lock.unlock();
  std::this_thread::sleep_for(std::chrono::milliseconds(50));
  const auto began=std::chrono::steady_clock::now();
  assert(live);
  if(mode!="ordinary")live->BeginShutdown();
  if(release) {
    std::this_thread::sleep_for(std::chrono::milliseconds(mode=="ordinary"?1700:150));
    assert(sqlite3_exec(writer,"ROLLBACK",nullptr,nullptr,nullptr)==SQLITE_OK);
  } else {
    std::this_thread::sleep_for(std::chrono::milliseconds(500));
    live->BeginShutdown();  // A duplicate stop must not extend the deadline.
  }
  worker.join();
  const double elapsed=std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count();
  std::cerr<<"production SelectProfile + final SaveSession: "<<elapsed<<"s selected="<<selected<<" saved="<<saved<<'\n';
  if(!release)assert(sqlite3_exec(writer,"ROLLBACK",nullptr,nullptr,nullptr)==SQLITE_OK);
  assert(elapsed<(mode=="ordinary"?2.3:1.9) && "Queued SQLite busy waits exceeded their budget");
  assert(selected==release && saved==release);
  sqlite3_stmt* statement=nullptr;
  assert(sqlite3_prepare_v2(writer,"SELECT value FROM meta WHERE key='active_profile_id'",-1,&statement,nullptr)==SQLITE_OK);
  assert(sqlite3_step(statement)==SQLITE_ROW);
  assert(std::string(reinterpret_cast<const char*>(sqlite3_column_text(statement,0)))==(release?"2":"1"));
  sqlite3_finalize(statement);
  assert(sqlite3_prepare_v2(writer,"SELECT title FROM tabs WHERE profile_id=1",-1,&statement,nullptr)==SQLITE_OK);
  assert(sqlite3_step(statement)==SQLITE_ROW);
  assert(std::string(reinterpret_cast<const char*>(sqlite3_column_text(statement,0)))==(release?"final":""));
  sqlite3_finalize(statement);sqlite3_close(writer);
}

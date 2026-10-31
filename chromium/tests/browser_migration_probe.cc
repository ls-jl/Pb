// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Bounded metadata-only device probe. Never starts a WebContents or site data.
#include "pen_browser_store.h"
#include <cstdio>
#include <cstring>
#include <memory>
#include <sqlite3.h>
#include <vector>

static bool MatchingMetadata(const char* source, const std::string& target) {
  sqlite3 *original = nullptr, *copy = nullptr;
  const int flags = SQLITE_OPEN_READONLY | SQLITE_OPEN_NOFOLLOW;
  const int a = sqlite3_open_v2(source, &original, flags, nullptr);
  const int b = sqlite3_open_v2(target.c_str(), &copy, flags, nullptr);
  std::unique_ptr<sqlite3, decltype(&sqlite3_close)> owner(original, sqlite3_close), replica(copy, sqlite3_close);
  if (a != SQLITE_OK || b != SQLITE_OK) return false;
  for (const char* query : {
      "SELECT * FROM profiles ORDER BY id", "SELECT * FROM profile_settings ORDER BY profile_id,key",
      "SELECT * FROM tabs ORDER BY id", "SELECT * FROM tab_navigation ORDER BY tab_id,kind,position",
      "SELECT * FROM visits ORDER BY id", "SELECT * FROM bookmarks ORDER BY id",
      "SELECT key,value FROM meta WHERE key!='engine' ORDER BY key"}) {
    sqlite3_stmt *left = nullptr, *right = nullptr;
    const int x = sqlite3_prepare_v2(original, query, -1, &left, nullptr);
    const int y = sqlite3_prepare_v2(copy, query, -1, &right, nullptr);
    std::unique_ptr<sqlite3_stmt, decltype(&sqlite3_finalize)> lhs(left, sqlite3_finalize), rhs(right, sqlite3_finalize);
    if (x != SQLITE_OK || y != SQLITE_OK || sqlite3_column_count(left) != sqlite3_column_count(right)) return false;
    for (;;) {
      const int l = sqlite3_step(left), r = sqlite3_step(right);
      if (l != r) return false;
      if (l == SQLITE_DONE) break;
      if (l != SQLITE_ROW) return false;
      for (int column = 0; column < sqlite3_column_count(left); ++column) {
        if (sqlite3_column_type(left, column) != sqlite3_column_type(right, column)) return false;
        const auto* lv = sqlite3_column_blob(left, column);
        const auto* rv = sqlite3_column_blob(right, column);
        const int length = sqlite3_column_bytes(left, column);
        if (length != sqlite3_column_bytes(right, column) || (length && (!lv || !rv || std::memcmp(lv, rv, length)))) return false;
      }
    }
  }
  return true;
}

int main(int argc, char** argv) {
  if (argc != 3) return 2;
  pen::BrowserStore store;
  pen::BrowserSnapshot state;
  if (!store.Open(argv[2], argv[1]) || !store.Load(false, &state)) {
    std::fprintf(stderr, "Migration failed: %s\n", store.error().c_str());
    return 1;
  }
  if (!MatchingMetadata(argv[1], std::string(argv[2]) + "/browser.sqlite3")) {
    std::fprintf(stderr, "Migration metadata differs\n"); return 1;
  }
  std::vector<pen::StoredPage> history, bookmarks;
  if (!store.ListPages(state.profile.id, false, 0, 1000, &history) ||
      !store.ListPages(state.profile.id, true, 0, 1000, &bookmarks)) return 1;
  size_t back = 0, forward = 0;
  for (const auto& tab : state.tabs) { back += tab.back.size(); forward += tab.forward.size(); }
  // Counts only: no titles, URLs, names or authentication data in diagnostics.
  std::printf("{\"profiles\":%zu,\"active_profile\":%lld,\"tabs\":%zu,"
      "\"back\":%zu,\"forward\":%zu,\"settings\":%zu,\"history\":%zu,\"bookmarks\":%zu,\"metadata_equal\":true}\n",
      state.profiles.size(), static_cast<long long>(state.profile.id), state.tabs.size(),
      back, forward, state.profile.settings.size(), history.size(), bookmarks.size());
  return 0;
}

// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_PREFERENCES_H_
#define PEN_BROWSER_PREFERENCES_H_
#include <map>
#include <string>

namespace pen {
using Preferences = std::map<std::string, std::string>;
struct PreferenceEffects {
  bool global_ui = false;
  bool page = false;
  bool reload = false;
  bool toolbar = false;
  void Add(const std::string& key, bool global);
  PreferenceEffects Take();
};
std::string Preference(const Preferences&, const std::string& key);
bool PreferenceEnabled(const Preferences&, const std::string& key);
bool ValidPreference(const std::string& key, const std::string& value);
std::string AcceptLanguages(const Preferences&);
bool ValidSearchTemplate(const std::string&);
std::string UserUrl(const std::string& input, const Preferences&);
}  // namespace pen
#endif

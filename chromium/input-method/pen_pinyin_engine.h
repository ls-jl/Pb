// Copyright 2026 The Chromium Authors
// SPDX-License-Identifier: Apache-2.0
#ifndef PEN_INPUT_METHOD_PINYIN_ENGINE_H_
#define PEN_INPUT_METHOD_PINYIN_ENGINE_H_

#include <cstddef>
#include <memory>
#include <string>
#include <vector>

namespace pen {

struct Candidate {
  std::string text;
  std::string spelling;
  size_t consumed = 0;
  bool corrected = false;
};

struct Result {
  bool ok = false;
  std::string error;
  std::vector<Candidate> candidates;
  std::vector<std::string> exact;
};

// Synchronous, sequence-confined, and UI-independent. Use a background sequenced
// runner. An empty profile path disables learning (guest/password contexts).
class PinyinEngine {
 public:
  using Candidate = pen::Candidate;
  using Result = pen::Result;

  PinyinEngine(const std::string& resources_path,
               const std::string& private_profile_directory) noexcept;
  ~PinyinEngine();
  PinyinEngine(const PinyinEngine&) = delete;
  PinyinEngine& operator=(const PinyinEngine&) = delete;

  // fixed constrains a leading nine-key spelling; it is ignored for 26-key.
  Result Query(const std::string& raw, bool nine_key, bool correction = true,
               const std::string& fixed = "") noexcept;
  // Call ONLY after confirmed editing, never on selection, cancel, paste, OCR,
  // raw Enter, or secrets. Invalid/unconfirmed records are skipped. False means
  // disabled/unavailable storage, invalid batch bounds, or a failed publication.
  bool Learn(const std::vector<Candidate>& records,
             const std::string& confirmed_text) noexcept;

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
  bool initialization_failed_ = false;
};

}  // namespace pen
#endif  // PEN_INPUT_METHOD_PINYIN_ENGINE_H_

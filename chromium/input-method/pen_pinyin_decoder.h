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
#ifndef PEN_INPUT_METHOD_PINYIN_DECODER_H_
#define PEN_INPUT_METHOD_PINYIN_DECODER_H_

#include <array>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "pen_pinyin_engine.h"

namespace pen {

// Per-engine index. Build a fresh one before publishing a new profile.
class PinyinDecoder {
 public:
  PinyinDecoder();
  ~PinyinDecoder();
  PinyinDecoder(const PinyinDecoder&) = delete;
  PinyinDecoder& operator=(const PinyinDecoder&) = delete;

  static std::string Digits(std::string_view spelling);
  bool Load(const std::string& directory);
  bool AddUserWord(std::string_view spelling, std::string_view text,
                   uint32_t frequency);
  Result Decode(std::string_view input, bool nine_key, bool correction) const;

 private:
  struct Search;
  struct Syllable {
    std::string letters;
    std::string digits;
  };
  struct Node {
    uint32_t child = 0;
    uint32_t sibling = 0;
    uint32_t word = 0;
    uint16_t syllable = 0;
  };
  struct Word {
    uint32_t offset;
    uint32_t frequency;
    uint32_t next;
    uint8_t spelling_size;
    uint8_t text_size;
    bool learned;
  };

  uint32_t Intern(std::string_view spelling, size_t& depth);
  void Insert(uint32_t node, std::string_view spelling, std::string_view text,
              uint32_t frequency, bool learned);

  // Zero is the null link. The first layer of nodes uses syllable IDs
  // directly. Deeper nodes share prefixes; alternatives share a ranked list.
  std::array<std::vector<uint16_t>, 128> initials_;
  std::vector<Syllable> syllables_;
  std::vector<Node> nodes_;
  std::vector<Word> words_;
  std::string pool_;
};

}  // namespace pen
#endif  // PEN_INPUT_METHOD_PINYIN_DECODER_H_

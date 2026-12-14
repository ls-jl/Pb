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
#include "pen_pinyin_decoder.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <tuple>
#include <utility>

#if defined(PEN_CHROMIUM_DECODER)
#include "base/memory/raw_ref.h"
#else
#include <functional>
#endif

namespace pen {
namespace {
constexpr size_t kCandidateLimit = 48;
constexpr size_t kExactLimit = 64;
constexpr size_t kMaxSyllables = 32;
constexpr size_t kMaxInput = 128;

bool Read(const std::string& path, size_t limit, std::string& data) {
  std::ifstream file(path, std::ios::binary | std::ios::ate);
  const std::streamoff size = file.tellg();
  if (size <= 0 || size > static_cast<std::streamoff>(limit))
    return false;
  data.resize(static_cast<size_t>(size));
  return file.seekg(0) && file.read(data.data(), size) && data.back() == '\n';
}

std::string_view Take(std::string_view& input, char separator) {
  const size_t length = input.find(separator);
  const auto token = input.substr(0, length);
  input.remove_prefix(length == input.npos ? input.size() : length + 1);
  return token;
}

bool Number(std::string_view token, uint32_t& value) {
  if (token.empty() || token.size() > 9)
    return false;
  value = 0;
  for (char c : token) {
    if (c < '0' || c > '9')
      return false;
    value = value * 10 + static_cast<uint32_t>(c - '0');
  }
  return true;
}

// The shipped Rime tables use three-byte Han characters and ideographic
// zero. Private words, including supplementary characters, are checked by
// the engine separately.
bool Han(std::string_view text) {
  if (text.empty() || text.size() % 3)
    return false;
  while (!text.empty()) {
    const auto a = static_cast<uint8_t>(text[0]);
    const auto b = static_cast<uint8_t>(text[1]);
    const auto c = static_cast<uint8_t>(text[2]);
    if (((a < 0xe3 || a > 0xe9 || (a == 0xe3 && b < 0x90)) &&
         text.substr(0, 3) != "\xe3\x80\x87") ||
        (b & 0xc0) != 0x80 || (c & 0xc0) != 0x80)
      return false;
    text.remove_prefix(3);
  }
  return true;
}

bool OneEdit(std::string_view key, std::string_view typed) {
  while (!key.empty() && !typed.empty() && key.front() == typed.front()) {
    key.remove_prefix(1);
    typed.remove_prefix(1);
  }
  if (key.size() > typed.size())
    return key.substr(1) == typed;
  if (key.size() < typed.size())
    return typed.substr(1) == key;
  return !key.empty() &&
         (key.substr(1) == typed.substr(1) ||
          (key.size() >= 2 && key[0] == typed[1] && key[1] == typed[0] &&
           key.substr(2) == typed.substr(2)));
}
}  // namespace

PinyinDecoder::PinyinDecoder() = default;
PinyinDecoder::~PinyinDecoder() = default;

std::string PinyinDecoder::Digits(std::string_view spelling) {
  static constexpr std::string_view kKeys = "22233344455566677778889999";
  std::string result;
  for (char c : spelling) {
    if (c >= 'a' && c <= 'z')
      result += kKeys[c - 'a'];
  }
  return result;
}

uint32_t PinyinDecoder::Intern(std::string_view spelling, size_t& depth) {
  if (spelling.empty() || spelling.back() == '\'' || spelling.size() > kMaxInput)
    return 0;
  uint32_t parent = 0;
  depth = 0;
  while (!spelling.empty()) {
    const auto part = Take(spelling, '\'');
    if (++depth > kMaxSyllables || part.empty() || part.front() < 'a' ||
        part.front() > 'z')
      return 0;
    const auto& group = initials_[static_cast<size_t>(part.front())];
    auto it = std::lower_bound(group.begin(), group.end(), part,
        [this](uint16_t id, std::string_view key) {
          return syllables_[id].letters < key;
        });
    if (it == group.end() || syllables_[*it].letters != part)
      return 0;
    if (!parent) {
      parent = *it;
      continue;
    }
    // Sorted resource rows revisit the most recently inserted child first.
    uint32_t child = nodes_[parent].child;
    while (child && nodes_[child].syllable != *it)
      child = nodes_[child].sibling;
    if (!child) {
      child = static_cast<uint32_t>(nodes_.size());
      nodes_.push_back({0, nodes_[parent].child, 0, *it});
      nodes_[parent].child = child;
    }
    parent = child;
  }
  return parent;
}

void PinyinDecoder::Insert(uint32_t node, std::string_view spelling,
                           std::string_view text, uint32_t frequency,
                           bool learned) {
  // Keep only the visible part of each homophone list. Later entries
  // cannot affect a best path, and a large profile can share one spelling.
  uint32_t prev = 0;
  uint32_t current = nodes_[node].word;
  size_t rank = 0;
  while (current) {
    const Word& word = words_[current];
    if (learned != word.learned ? learned : frequency > word.frequency)
      break;
    if (++rank == kCandidateLimit)
      return;
    prev = current;
    current = word.next;
  }
  const auto id = static_cast<uint32_t>(words_.size());
  words_.push_back({static_cast<uint32_t>(pool_.size()), frequency, current,
                    static_cast<uint8_t>(spelling.size()),
                    static_cast<uint8_t>(text.size()), learned});
  pool_.append(spelling);
  pool_.append(text);
  if (prev)
    words_[prev].next = id;
  else
    nodes_[node].word = id;
}

bool PinyinDecoder::Load(const std::string& directory) {
  std::string alphabet;
  std::string dictionary;
  if (directory.empty() || directory.find('\0') != directory.npos ||
      !Read(directory + "/pinyin.txt", 128 * 1024, alphabet) ||
      !Read(directory + "/dictionary.data", 2 * 1024 * 1024, dictionary))
    return false;

  nodes_.reserve(48000);
  words_.reserve(66000);
  pool_.reserve(dictionary.size());
  syllables_.emplace_back();
  nodes_.emplace_back();
  words_.emplace_back();
  std::vector<std::string_view> characters(1);
  std::string_view table(alphabet);
  while (!table.empty()) {
    auto row = Take(table, '\n');
    const auto key = Take(row, ',');
    if (key.empty() || key.size() > 6 || Digits(key).size() != key.size() ||
        key <= syllables_.back().letters || !Han(row) || syllables_.size() > 512)
      return false;
    const auto id = static_cast<uint16_t>(syllables_.size());
    syllables_.push_back({std::string(key), Digits(key)});
    initials_[static_cast<size_t>(key.front())].push_back(id);
    initials_[static_cast<size_t>(syllables_.back().digits.front())].push_back(id);
    nodes_.push_back({0, 0, 0, id});
    characters.push_back(row);
  }

  std::string_view rows(dictionary);
  std::string_view previous;
  while (!rows.empty()) {
    auto row = Take(rows, '\n');
    const auto spelling = Take(row, ' ');
    size_t depth = 0;
    const uint32_t node = Intern(spelling, depth);
    uint32_t count = 0;
    if (!node || spelling <= previous || !Number(Take(row, ' '), count) ||
        !count || row.empty() || row.back() == ' ')
      return false;
    previous = spelling;
    const auto entries = row;
    for (uint32_t i = 0; i < count; ++i) {
      const auto word = Take(row, ' ');
      uint32_t weight = 0;
      if (word.size() != depth * 3 || !Han(word) ||
          !Number(Take(row, ' '), weight))
        return false;
      Insert(node, spelling, word, weight, false);
    }
    if (!row.empty())
      return false;
    if (depth == 1) {
      // Some alternate readings exist only in the syllable table.
      auto chars = characters[node];
      while (!chars.empty()) {
        const auto ch = chars.substr(0, 3);
        chars.remove_prefix(3);
        if (entries.find(ch) == entries.npos)
          Insert(node, spelling, ch, 0, false);
      }
    }
  }
  for (size_t id = 1; id < syllables_.size(); ++id) {
    if (!nodes_[id].word)
      return false;
  }
  return true;
}

bool PinyinDecoder::AddUserWord(std::string_view spelling,
                                std::string_view text, uint32_t frequency) {
  size_t depth = 0;
  const uint32_t node = Intern(spelling, depth);
  if (!node || text.empty() || text.size() > kMaxInput)
    return false;
  Insert(node, spelling, text, frequency, true);
  return true;
}

struct PinyinDecoder::Search {
  struct Path {
    double score = 0;
    size_t from = 0;
    uint32_t word = 0;
  };
  struct Choice {
    uint32_t word;
    size_t end;
    size_t incomplete;
    bool corrected;
  };

#if defined(PEN_CHROMIUM_DECODER)
  const raw_ref<const PinyinDecoder> index;
#else
  // The standalone host runner has no Chromium checkout.
  const std::reference_wrapper<const PinyinDecoder> index;
#endif
  const std::string_view input;
  const bool nine;
  std::array<Path, kMaxInput + 1> best{};
  std::array<size_t, kMaxInput + 1> raw{};
  std::array<size_t, kMaxInput + 1> fixed_end{};
  std::vector<Choice> choices;
  size_t first = 0;
  size_t start = 0;
  size_t budget = 0;

  Search(const PinyinDecoder& decoder, std::string_view keys, bool nine_key)
      : index(decoder), input(keys), nine(nine_key) {
    for (size_t i = 0; i < input.size(); ++i) {
      raw[i + 1] = raw[i] + (!nine || input[i] != '\'');
      if (nine && input[i] >= 'a' && (i == 0 || input[i - 1] == '\'')) {
        const auto part = input.substr(i, input.find('\'', i) - i);
        for (auto id : Initials(i)) {
          if (index.get().syllables_[id].letters == part)
            fixed_end[i] = i + part.size();
        }
      }
    }
    first = Skip(0);
  }

  const std::vector<uint16_t>& Initials(size_t at) const {
    return index.get().initials_[static_cast<size_t>(input[at])];
  }

  size_t Skip(size_t at) const {
    while (at < input.size() && input[at] == '\'')
      ++at;
    return at;
  }

  std::string_view Text(const Word& word) const {
    return std::string_view(index.get().pool_).substr(word.offset + word.spelling_size,
                                                word.text_size);
  }

  std::string_view Spelling(const Word& word) const {
    return std::string_view(index.get().pool_).substr(word.offset, word.spelling_size);
  }

  void Exact(Result& result) const {
    const size_t at = input.find_first_of("23456789");
    if (at == input.npos)
      return;
    const auto remaining = input.substr(at);
    for (uint16_t id : Initials(at)) {
      const auto& syllable = index.get().syllables_[id];
      if (remaining.substr(0, syllable.digits.size()) == syllable.digits &&
          result.exact.size() < kExactLimit)
        result.exact.push_back(syllable.letters);
    }
    std::stable_sort(result.exact.begin(), result.exact.end(),
                     [](const auto& a, const auto& b) {
                       return a.size() > b.size();
                     });
  }

  // A dictionary edge runs from start to end. Only its best homophone is
  // needed for sentence scoring; the first edge also supplies alternatives.
  void Advance(const Node& node, size_t end, size_t incomplete, bool typo) {
    end = Skip(end);
    if (node.word) {
      if (start == first && (!typo || raw[end] >= 4))
        choices.push_back({node.word, end, incomplete, typo});
      if (!typo && !incomplete) {
        const auto& word = index.get().words_[node.word];
        // Log frequencies with a per-word cost favor attested compounds
        // over a string of independently frequent single characters.
        const double score = best[start].score +
                             std::log2(1.0 + word.frequency) - 28.0;
        if (!best[end].word || score > best[end].score)
          best[end] = {score, start, node.word};
      }
    }
    if (end == input.size())
      return;
    for (auto id = node.child; id && budget; id = index.get().nodes_[id].sibling)
      Walk(index.get().nodes_[id], end, incomplete, typo);
  }

  void Walk(const Node& node, size_t at, size_t incomplete, bool typo) {
    --budget;
    const auto& syllable = index.get().syllables_[node.syllable];
    const bool digits = input[at] < 'a';
    const std::string_view key = digits ? syllable.digits : syllable.letters;
    if (input[at] != key.front())
      return;
    const auto rest = input.substr(at);
    if (rest.substr(0, key.size()) == key) {
      const size_t end = at + key.size();
      if (!fixed_end[at] || end == fixed_end[at])
        Advance(node, end, incomplete, typo);
      return;
    }
    if (typo || start != first || (nine && !digits))
      return;
    // Complete a trailing fragment, or consume the initial of a syllable
    // in an abbreviated phrase. Never abbreviate a fixed nine-key segment.
    if (key.substr(0, rest.size()) == rest) {
      Advance(node, input.size(), incomplete + 1, false);
    } else if (!digits && (node.child || rest[1] == '\'')) {
      Advance(node, at + 1, incomplete + 1, false);
      if (budget && key.size() > 2 && key[1] == 'h' && rest[1] == 'h')
        Advance(node, at + 2, incomplete + 1, false);
    }
  }

  // Follow an exact prefix, permitting one edit in one syllable of a
  // leading word. Continue down that branch with exact matching only.
  void Correct(const Node& node, size_t at) {
    --budget;
    const std::string_view key = index.get().syllables_[node.syllable].letters;
    const auto rest = input.substr(at);
    const auto typed = rest.substr(0, key.size());
    if (typed == key) {
      const size_t end = Skip(at + key.size());
      if (end < input.size()) {
        for (auto id = node.child; id && budget; id = index.get().nodes_[id].sibling)
          Correct(index.get().nodes_[id], end);
      }
      return;
    }
    for (size_t n = std::max<size_t>(1, key.size() - 1);
         n <= key.size() + 1 && n <= rest.size() && budget; ++n) {
      const auto part = rest.substr(0, n);
      if (part.find('\'') == part.npos && OneEdit(key, part))
        Advance(node, at + n, 0, true);
    }
  }

  void Compose(Result& result, size_t end) const {
    if (!best[end].word || best[end].from == first)
      return;
    Candidate sentence;
    sentence.consumed = raw[end];
    std::array<uint32_t, kMaxInput> reverse;
    size_t count = 0;
    while (end != first) {
      reverse[count++] = best[end].word;
      end = best[end].from;
    }
    while (count) {
      const Word& word = index.get().words_[reverse[--count]];
      if (!sentence.spelling.empty())
        sentence.spelling += '\'';
      sentence.spelling += Spelling(word);
      sentence.text += Text(word);
    }
    result.candidates.push_back(std::move(sentence));
  }

  void Collect(Result& result, size_t limit) {
    auto rank = [&](const Choice& c) {
      const auto& word = index.get().words_[c.word];
      const int tier = c.corrected ? 2 : c.incomplete ? 1 : 3;
      return std::make_tuple(!c.incomplete || c.end == input.size(), c.end, tier,
                             kMaxSyllables - c.incomplete, word.learned,
                             word.frequency, UINT32_MAX - c.word);
    };
    auto lower = [&](const Choice& a, const Choice& b) {
      return rank(a) < rank(b);
    };
    // Lazy merge: advance one list at a time, rather than materializing
    // every homophone of every compatible spelling.
    std::make_heap(choices.begin(), choices.end(), lower);
    auto& out = result.candidates;
    while (!choices.empty() && out.size() < limit) {
      std::pop_heap(choices.begin(), choices.end(), lower);
      auto& choice = choices.back();
      const Word& word = index.get().words_[choice.word];
      const auto text = Text(word);
      if (std::none_of(out.begin(), out.end(), [&](const Candidate& c) {
            return c.text == text;
          })) {
        out.push_back({std::string(text), std::string(Spelling(word)),
                       raw[choice.end], choice.corrected});
      }
      choice.word = word.next;
      if (choice.word)
        std::push_heap(choices.begin(), choices.end(), lower);
      else
        choices.pop_back();
    }
  }
};

Result PinyinDecoder::Decode(std::string_view input, bool nine_key,
                              bool correction) const {
  Result result{true, {}, {}, {}};
  Search search(*this, input, nine_key);
  if (nine_key)
    search.Exact(result);
  if (search.first == input.size())
    return result;
  result.candidates.reserve(kCandidateLimit);
  search.choices.reserve(32);
  for (size_t at = search.first; at < input.size(); ++at) {
    if (at != search.first && !search.best[at].word)
      continue;
    search.start = at;
    search.budget = 4096;
    for (uint16_t id : search.Initials(at)) {
      if (!search.budget)
        break;
      search.Walk(nodes_[id], at, 0, false);
    }
  }
  // A new unfinished syllable must not evict an already composed sentence.
  size_t matched = input.size();
  while (matched > search.first && !search.best[matched].word)
    --matched;
  search.Compose(result, matched);
  const auto& path = search.best[input.size()];
  const bool single = path.word && path.from == search.first &&
      search.Spelling(words_[path.word]).find('\'') == input.npos;
  if (correction && !nine_key && input.size() >= 4 && (!path.word || single)) {
    if (single)
      search.Collect(result, 2);
    search.start = search.first;
    search.budget = 8192;
    for (size_t id = 1; id < syllables_.size() && search.budget; ++id)
      search.Correct(nodes_[id], search.first);
  }
  search.Collect(result, kCandidateLimit);
  return result;
}

}  // namespace pen

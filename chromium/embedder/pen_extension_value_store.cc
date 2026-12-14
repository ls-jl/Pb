// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// EphemeralValueStoreFactory::DeleteValueStore
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

#include "pen_extension_value_store.h"

#include <map>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "base/files/file_path.h"
#include "base/json/json_writer.h"
#include "base/memory/ref_counted.h"
#include "base/synchronization/lock.h"
#include "base/thread_annotations.h"
#include "base/values.h"
#include "components/value_store/value_store.h"
#include "components/value_store/value_store_change.h"

namespace pen {
namespace {

struct StoreRecord : public base::RefCountedThreadSafe<StoreRecord> {
  base::Lock lock;
  base::DictValue values GUARDED_BY(lock);

 private:
  friend class base::RefCountedThreadSafe<StoreRecord>;
  ~StoreRecord() = default;
};

size_t ItemBytes(const std::string& key, const base::Value& value) {
  // Set validates JSON before committing, matching extension quota accounting.
  return key.size() + base::WriteJson(value).value_or("").size();
}

class EphemeralValueStore final : public value_store::ValueStore {
 public:
  EphemeralValueStore(scoped_refptr<value_store::ValueStoreFactory> owner,
                      scoped_refptr<StoreRecord> record)
      : owner_(std::move(owner)), record_(std::move(record)) {}

  size_t GetBytesInUse(const std::string& key) override {
    return GetBytesInUse(std::vector<std::string>{key});
  }

  size_t GetBytesInUse(const std::vector<std::string>& keys) override {
    base::AutoLock guard(record_->lock);
    size_t bytes = 0;
    for (const auto& key : keys) {
      if (const auto* value = record_->values.Find(key)) {
        bytes += ItemBytes(key, *value);
      }
    }
    return bytes;
  }

  size_t GetBytesInUse() override {
    base::AutoLock guard(record_->lock);
    size_t bytes = 0;
    for (const auto [key, value] : record_->values) {
      bytes += ItemBytes(key, value);
    }
    return bytes;
  }

  ReadResult GetKeys() override {
    base::AutoLock guard(record_->lock);
    base::DictValue keys;
    for (const auto [key, value] : record_->values) {
      keys.Set(key, base::Value());
    }
    return ReadResult(std::move(keys), Status());
  }

  ReadResult Get(const std::string& key) override {
    return Get(std::vector<std::string>{key});
  }

  ReadResult Get(const std::vector<std::string>& keys) override {
    base::AutoLock guard(record_->lock);
    base::DictValue values;
    for (const auto& key : keys) {
      if (const auto* value = record_->values.Find(key)) {
        values.Set(key, value->Clone());
      }
    }
    return ReadResult(std::move(values), Status());
  }

  ReadResult Get() override {
    base::AutoLock guard(record_->lock);
    return ReadResult(record_->values.Clone(), Status());
  }

  WriteResult Set(WriteOptions options,
                  const std::string& key,
                  const base::Value& value) override {
    base::DictValue values;
    values.Set(key, value.Clone());
    return Set(options, values);
  }

  WriteResult Set(WriteOptions options,
                  const base::DictValue& values) override {
    // Validate the entire batch before changing anything, including when the
    // StateStore frontend suppresses change generation. Quotas belong to the
    // caller's SettingsStorageQuotaEnforcer, not this backing store.
    for (const auto [key, value] : values) {
      if (!base::WriteJson(value)) {
        return WriteResult(
            Status(OTHER_ERROR, "Cannot serialize value to JSON"));
      }
    }

    base::AutoLock guard(record_->lock);
    value_store::ValueStoreChangeList changes;
    for (const auto [key, value] : values) {
      const base::Value* old_value = record_->values.Find(key);
      if (old_value && *old_value == value) {
        continue;
      }
      if (!(options & NO_GENERATE_CHANGES)) {
        changes.emplace_back(key,
                             old_value ? std::make_optional(old_value->Clone())
                                       : std::nullopt,
                             value.Clone());
      }
      record_->values.Set(key, value.Clone());
    }
    return WriteResult(std::move(changes), Status());
  }

  WriteResult Remove(const std::string& key) override {
    return Remove(std::vector<std::string>{key});
  }

  WriteResult Remove(const std::vector<std::string>& keys) override {
    base::AutoLock guard(record_->lock);
    value_store::ValueStoreChangeList changes;
    for (const auto& key : keys) {
      if (auto value = record_->values.Extract(key)) {
        changes.emplace_back(key, std::move(value), std::nullopt);
      }
    }
    return WriteResult(std::move(changes), Status());
  }

  WriteResult Clear() override {
    base::AutoLock guard(record_->lock);
    value_store::ValueStoreChangeList changes;
    for (const auto [key, value] : record_->values) {
      changes.emplace_back(key, value.Clone(), std::nullopt);
    }
    record_->values.clear();
    return WriteResult(std::move(changes), Status());
  }

 private:
  const scoped_refptr<value_store::ValueStoreFactory> owner_;
  const scoped_refptr<StoreRecord> record_;
};

class EphemeralValueStoreFactory final : public value_store::ValueStoreFactory {
 public:
  std::unique_ptr<value_store::ValueStore> CreateValueStore(
      const base::FilePath& directory,
      const std::string& uma_client_name) override {
    scoped_refptr<StoreRecord> record;
    {
      base::AutoLock guard(lock_);
      auto& slot = records_[directory];
      if (!slot) {
        slot = base::MakeRefCounted<StoreRecord>();
      }
      record = slot;
    }
    return std::make_unique<EphemeralValueStore>(base::WrapRefCounted(this),
                                                std::move(record));
  }

  void DeleteValueStore(const base::FilePath& directory) override {
    auto record = FindRecord(directory);
    if (record) {
      base::AutoLock guard(record->lock);
      // Keep the identity: old handles must never resurrect a deleted copy or
      // diverge from new handles opened for the same namespace.
      record->values.clear();
    }
  }

  bool HasValueStore(const base::FilePath& directory) override {
    auto record = FindRecord(directory);
    if (!record) {
      return false;
    }
    base::AutoLock guard(record->lock);
    return !record->values.empty();
  }

 private:
  ~EphemeralValueStoreFactory() override = default;

  scoped_refptr<StoreRecord> FindRecord(const base::FilePath& directory) {
    base::AutoLock guard(lock_);
    auto it = records_.find(directory);
    return it == records_.end() ? nullptr : it->second;
  }

  base::Lock lock_;
  std::map<base::FilePath, scoped_refptr<StoreRecord>> records_
      GUARDED_BY(lock_);
};

}  // namespace

scoped_refptr<value_store::ValueStoreFactory>
CreateEphemeralExtensionStoreFactory() {
  return base::MakeRefCounted<EphemeralValueStoreFactory>();
}

}  // namespace pen

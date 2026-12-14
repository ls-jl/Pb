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
#ifndef PEN_BROWSER_CATALOG_TRANSFER_H_
#define PEN_BROWSER_CATALOG_TRANSFER_H_
#include "pen_catalog_network.h"
#include "pen_download_file.h"
#include "pen_extension_catalog.h"
#include "services/network/public/cpp/simple_url_loader_stream_consumer.h"

namespace pen::catalog {
// One chunk in flight. Network is on UI; file writes and publication are on the
// existing download sequence. Destruction cancels networking; an IO barrier on
// that sequence is required before checkpointing the lease or exiting.
class Transfer final : public network::SimpleURLLoaderStreamConsumer {
 public:
  using Progress=base::RepeatingCallback<void(int64_t,std::string)>;
  using Done=base::OnceCallback<void(downloads::FileIdentity,std::string)>;
  Transfer(Network*,GURL root,Detail,std::shared_ptr<downloads::Lease>,
      scoped_refptr<base::SequencedTaskRunner>,std::string etag,Progress,Done);
  ~Transfer() override;
  void Start();
  void OnDataReceived(std::string_view,base::OnceClosure) override;
  void OnComplete(bool) override;
  void OnRetry(base::OnceClosure) override;
 private:
  void Finish(downloads::FileIdentity,std::string);
  raw_ptr<Network> network_;
  GURL root_;
  Detail detail_;
  std::shared_ptr<downloads::Lease> lease_;
  scoped_refptr<base::SequencedTaskRunner> io_;
  std::string etag_;
  int64_t offset_=0;
  bool response_valid_=false;
  Progress progress_;
  Done done_;
  std::unique_ptr<network::SimpleURLLoader> loader_;
  base::WeakPtrFactory<Transfer> weak_{this};
};
} // namespace pen::catalog
#endif

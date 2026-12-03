// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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

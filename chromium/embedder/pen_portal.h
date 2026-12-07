// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_PORTAL_H_
#define PEN_BROWSER_PORTAL_H_
#include <memory>
#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/memory/raw_ptr.h"
#include "base/timer/timer.h"
#include "components/captive_portal/core/captive_portal_detector.h"
#include "mojo/public/cpp/bindings/remote.h"
#include "services/network/public/cpp/network_connection_tracker.h"
#include "services/network/public/mojom/network_context.mojom.h"
#include "services/network/public/mojom/url_loader_factory.mojom.h"

namespace pen {
class Portal final : public network::NetworkConnectionTracker::NetworkConnectionObserver {
 public:
  enum class State { kUnknown,kChecking,kOnline,kLogin,kOffline,kDisabled };
  explicit Portal(base::RepeatingClosure changed);
  ~Portal() override;
  void SetEnabled(bool);
  void Check(bool manual=false);
  void Stop();
  State state() const {return state_;}
  const GURL& login_url() const {return login_url_;}
  uint64_t epoch() const {return epoch_;}
  void OnConnectionChanged(net::NetworkChangeNotifier::ConnectionType) override;
 private:
  void Complete(uint64_t,const captive_portal::CaptivePortalDetector::Results&);
  void ResetProbe();
  base::RepeatingClosure changed_;
  raw_ptr<network::NetworkConnectionTracker> tracker_=nullptr;
  mojo::Remote<network::mojom::NetworkContext> context_;
  mojo::Remote<network::mojom::URLLoaderFactory> factory_;
  std::unique_ptr<captive_portal::CaptivePortalDetector> detector_;
  base::OneShotTimer retry_;
  base::TimeTicks last_;
  GURL login_url_;
  State state_=State::kDisabled;
  uint64_t epoch_=0;
  bool enabled_=false,stopped_=false;
  base::WeakPtrFactory<Portal> weak_{this};
};
bool PortalLoginUrl(const GURL&);
}  // namespace pen
#endif

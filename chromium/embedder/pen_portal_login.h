// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_PORTAL_LOGIN_H_
#define PEN_BROWSER_PORTAL_LOGIN_H_
#include <memory>
#include "base/functional/callback.h"
class GURL;
namespace views {class Widget;}
namespace pen {
struct PortalRoute;
class PortalLogin final {
 public:
  PortalLogin(views::Widget* parent,bool dark,bool english,base::RepeatingClosure recheck);
  ~PortalLogin();
  bool Show(const GURL&, PortalRoute&);
  void Close();
  bool IsOpen() const;
 private:
  class Impl;
  std::unique_ptr<Impl> impl_;
};
}  // namespace pen
#endif

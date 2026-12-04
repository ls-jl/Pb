// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#pragma once
#include "BrowserFocusRequest.h"
#include "quickjs/quickjs.h"

namespace browser { namespace hostinput {
class ElementFocus {
public:
    ElementFocus();
    ~ElementFocus();
    bool available() const;
    FocusElement bind(JSValueConst element) const;
    FocusFacts observe(const FocusElement& element,const std::string& app) const;
private:
    struct Api;
    std::unique_ptr<Api> api_;
};
} }

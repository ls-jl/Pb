// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 browserPlayer 导出列表与 browser_init 接入，不含 JQuick 注册模板。
// Only browserPlayer export selection and browser_init integration, not JQuick boilerplate.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "jqutil_v2/jqutil.h"
#include "jsmodules/JSCModuleExtension.h"
#include "jquick_config.h"

using namespace JQUTIL_NS;

namespace browser {

extern void browser_init(JQModuleEnv* env);

static std::vector<std::string> exportList = {
    "browserPlayer"
};

static int module_init(JSContext *ctx, JSModuleDef *m)
{
    JQuick::sp<JQModuleEnv> env = JQModuleEnv::CreateModule(ctx, m, "browser");
    browser_init(env.get());
    env->setModuleExportDone(JS_UNDEFINED, exportList);
    return 0;
}

DEF_MODULE_LOAD_FUNC_EXPORT(browser, module_init, exportList)

}  // namespace browser

extern "C" JQUICK_EXPORT void custom_init_jsapis()
{
    registerCModuleLoader("browser", &browser::browser_module_load);
}

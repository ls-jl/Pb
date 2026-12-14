// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <stdarg.h>
#define main injector_main
#define ioctl test_ioctl
#define write test_write
#include "../../tools/diagnostics/evdev_touch_injector.c"
#undef main
#undef ioctl
#undef write
static unsigned int home_events;

int test_ioctl(int fd, unsigned long request, ...)
{
    va_list args;
    va_start(args, request);
    void *value = va_arg(args, void *);
    va_end(args);
    if (getenv("TOUCH_TEST_HOME")) {
        assert((fcntl(fd, F_GETFL) & O_ACCMODE) == O_WRONLY);
        if (_IOC_NR(request) == _IOC_NR(EVIOCGNAME(128))) {
            strcpy(value, getenv("TOUCH_TEST_HOME"));
        } else if (_IOC_NR(request) == _IOC_NR(EVIOCGBIT(EV_KEY, 128))) {
            unsigned long *keys = value;
            unsigned int bits = sizeof(unsigned long) * 8;
            if (!getenv("TOUCH_NO_HOME")) keys[KEY_HOME / bits] |= 1UL << (KEY_HOME % bits);
            if (getenv("TOUCH_HAS_POWER")) keys[KEY_POWER / bits] |= 1UL << (KEY_POWER % bits);
        } else assert(!"unexpected Home ioctl");
        return 0;
    }
    assert((fcntl(fd, F_GETFL) & O_ACCMODE) == O_RDONLY);
    if (getenv("TOUCH_INFO_FAIL")) { errno = EIO; return -1; }
    unsigned int code = _IOC_NR(request);
    if (code == _IOC_NR(EVIOCGNAME(128))) {
        strcpy(value, "hyn_\"ts");
    } else if (code == _IOC_NR(EVIOCGABS(ABS_MT_POSITION_X))) {
        *(struct input_absinfo *)value = (struct input_absinfo){.minimum=0, .maximum=567};
    } else if (code == _IOC_NR(EVIOCGABS(ABS_MT_POSITION_Y))) {
        *(struct input_absinfo *)value = (struct input_absinfo){.minimum=0, .maximum=1209};
    } else if (code == _IOC_NR(EVIOCGABS(ABS_MT_SLOT))) {
        *(struct input_absinfo *)value = (struct input_absinfo){.minimum=0,
            .maximum=getenv("TOUCH_INFO_OVERSIZED") ? 32 : 9};
    } else if (code == _IOC_NR(EVIOCGMTSLOTS(44))) {
        int *ids = value;
        assert(_IOC_SIZE(request) == 11 * sizeof(int));
        assert(ids[0] == ABS_MT_TRACKING_ID);
        for (int i = 1; i <= 10; ++i) ids[i] = -1;
        if (getenv("TOUCH_INFO_HELD")) ids[7] = 123;
    } else assert(!"unexpected diagnostic ioctl");
    return 0;
}

ssize_t test_write(int fd, const void *bytes, size_t count)
{
    (void)fd;
    if (getenv("TOUCH_TEST_HOME")) {
        const struct input_event *events = bytes;
        assert(count == 2 * sizeof(*events));
        assert(events[0].type == EV_KEY && events[0].code == KEY_HOME);
        assert(events[0].value == (home_events == 0 ? 1 : 0));
        assert(events[1].type == EV_SYN && events[1].code == SYN_REPORT);
        ++home_events;
        return count;
    }
    assert(!"read-only info emitted an input event");
    return -1;
}

int main(void)
{
    char *arguments[] = {"touch-info-test", "/dev/null", "info", NULL};
    if (getenv("TOUCH_TEST_HOME")) arguments[2] = "home";
    int result = injector_main(3, arguments);
    if (getenv("TOUCH_TEST_HOME")) assert(home_events == (result ? 0 : 2));
    return result;
}

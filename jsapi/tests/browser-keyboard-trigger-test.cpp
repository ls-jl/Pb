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
#include <cassert>
#include <cstdint>
#include <functional>
#include <set>
#include <string>
#include "pen_keyboard_edge_contacts.h"
using pen::KeyboardEdgeContacts;

namespace base {
inline long now = 100;
inline long Milliseconds(long value) { return value; }
struct TimeTicks {
    long value = 0;
    static TimeTicks Now() { return {now}; }
    bool is_null() const { return !value; }
    struct Delta { int64_t value; int64_t InMicroseconds() const { return value * 1000; } };
    Delta since_origin() const { return {value}; }
};
inline long operator-(TimeTicks a, TimeTicks b) { return a.value - b.value; }
}
namespace gfx {
struct Point {
    int px = 0, py = 0;
    int x() const { return px; }
    int y() const { return py; }
    Point OffsetFromOrigin() const { return *this; }
    int LengthSquared() const { return px * px + py * py; }
};
inline Point operator+(Point a, Point b) { return {a.x() + b.x(), a.y() + b.y()}; }
inline Point operator-(Point a, Point b) { return {a.x() - b.x(), a.y() - b.y()}; }
struct Rect {
    int x, y, w, h;
    int width() const { return w; }
    Point OffsetFromOrigin() const { return {x,y}; }
    bool Contains(Point p) const {
        return p.x() >= x && p.x() < x + w && p.y() >= y && p.y() < y + h;
    }
};
}
namespace content {
using FrameTreeNodeId = int;
}
namespace ui {
enum { EF_IS_SYNTHESIZED = 1 };
enum TextInputType { TEXT_INPUT_TYPE_NONE, TEXT_INPUT_TYPE_NULL, TEXT_INPUT_TYPE_TEXT,
    TEXT_INPUT_TYPE_NUMBER, TEXT_INPUT_TYPE_TELEPHONE };
enum TextInputMode { TEXT_INPUT_MODE_DEFAULT, TEXT_INPUT_MODE_NUMERIC, TEXT_INPUT_MODE_DECIMAL };
struct TextInputClient {
    TextInputType type = TEXT_INPUT_TYPE_TEXT;
    TextInputMode mode = TEXT_INPUT_MODE_DEFAULT;
    TextInputType GetTextInputType() { return type; }
    TextInputMode GetTextInputMode() { return mode; }
};
struct InputMethod {
    TextInputClient* client = nullptr;
    TextInputClient* GetTextInputClient() { return client; }
};
enum class EventType { kTouchPressed, kTouchMoved, kTouchReleased, kTouchCancelled,
    kMousePressed, kMouseReleased, kMouseDragged };
struct TouchEvent {
    EventType event;
    gfx::Point point;
    int contact = 1, bits = 0;
    int flags() { return bits; }
    EventType type() { return event; }
    gfx::Point root_location() { return point; }
    base::TimeTicks time_stamp() { return base::TimeTicks::Now(); }
    struct Pointer { int id; };
    Pointer pointer_details() { return {contact}; }
    void StopPropagation() {}
};
using MouseEvent = TouchEvent;
struct TouchSelectionMenuRunner {
    static inline bool running = false;
    static TouchSelectionMenuRunner* GetInstance() { static TouchSelectionMenuRunner value; return &value; }
    bool IsRunning() const { return running; }
};
}
namespace views {
struct TouchSelectionMenuRunnerViews {
    static bool IsPointInRunningMenu(gfx::Point point) {
        return ui::TouchSelectionMenuRunner::running && point.x() < 400;
    }
};
}
struct Widget {
    gfx::Rect GetWindowBoundsInScreen() { return {20, 30, 230, 400}; }
};
struct Timer {
    std::function<void()> callback;
    void Stop() { callback = nullptr; }
    template<class T> void Start(int, long delay, T* object, void (T::*method)()) {
        assert(delay == 80);
        callback = [object, method] { (object->*method)(); };
    }
    void Fire() { auto pending = callback; callback = nullptr; if (pending) pending(); }
};
#define FROM_HERE 0
struct LocalView {
    int handled = 0;
    gfx::Rect GetBoundsInScreen() const { return {150, 0, 100, 100}; }
    bool HandleTouch(ui::TouchEvent*) { ++handled; return true; }
    void SetTouchBlocked(bool) {}
    void CancelHeldKeys() {}
    bool ProtectedEdgeReady() const { return true; }
    void SetEdgeTapOnly(bool only) { edge_only = only; }
    bool edge_only = false;
};
class NativeKeyboard {
public:
    Widget widget;
    Widget* widget_ = &widget;
    ui::TextInputClient client;
    ui::InputMethod input{&client};
    ui::InputMethod* input_method_ = &input;
    std::string session_ = std::string(32, 'a'), id_;
    base::TimeTicks activated_;
    int64_t activation_release_us_ = 0;
    int evidence_retries_ = 0;
    int64_t activation_event_time_us_ = 0;
    uint64_t local_default_revision_ = 0, clipboard_read_epoch_ = 0;
    gfx::Point activation_point_;
    unsigned activation_ = 0, consumed_activation_ = 0;
    bool activation_pending_ = false;
    bool local_open_ = false;
    bool phone_ = false;
    bool key_contact_phone_ = false;
    LocalView* local_view_ = nullptr;
    KeyboardEdgeContacts edge_contacts_;
    gfx::Rect DockedInputBounds() const { return {130,-30,100,100}; }
    int PageToolsRightInset() const { return 12; }
    std::set<int> activation_contacts_;
    std::set<int> menu_contacts_;
    bool menu_mouse_contact_ = false;
    std::set<content::FrameTreeNodeId> retired_tap_frames_;
    Timer activation_timer_;
    int admitted = 0;
    void Activate(gfx::Point, base::TimeTicks);
    void CompleteTap(base::TimeTicks);
    void CancelTap();
    void RetireTapFrame(content::FrameTreeNodeId);
    void OnTouchEvent(ui::TouchEvent*);
    void OnMouseEvent(ui::MouseEvent*);
    void TryOpen();
    bool IsDockedOpen() const { return phone_ && local_open_; }
};

// Extracted production methods; TryOpen stops at backend dispatch.
#include "keyboard-trigger-impl.inc"

static void touch(NativeKeyboard& keyboard, ui::EventType kind, int x = 0,
    int contact = 1, int flags = 0)
{
    ui::TouchEvent event{kind, {x, 0}, contact, flags};
    keyboard.OnTouchEvent(&event);
}
static void settle(NativeKeyboard& keyboard, long delay = 80)
{
    base::now += delay;
    keyboard.activation_timer_.Fire();
}
int main()
{
    using ui::EventType;
    NativeKeyboard keyboard;
    keyboard.TryOpen();
    assert(keyboard.admitted == 0); // Script focus without a physical activation.
    keyboard.local_default_revision_ = 7;
    touch(keyboard, EventType::kTouchPressed);
    assert(keyboard.local_default_revision_ == 0 && keyboard.clipboard_read_epoch_ == 1);
    base::now += 100;
    keyboard.TryOpen();
    assert(keyboard.admitted == 0); // DOWN is not an activation.
    touch(keyboard, EventType::kTouchReleased);
    keyboard.TryOpen();
    assert(keyboard.admitted == 0);
    settle(keyboard);
    assert(keyboard.admitted == 1);
    assert(keyboard.activation_point_.x() == 20 && keyboard.activation_point_.y() == 30);
    keyboard.consumed_activation_ = keyboard.activation_;
    keyboard.TryOpen();
    assert(keyboard.admitted == 1);

    for (int failure = 0; failure < 9; ++failure) {
        NativeKeyboard blocked;
        touch(blocked, EventType::kTouchPressed);
        if (failure == 0) touch(blocked, EventType::kTouchMoved, 9);
        if (failure == 1) touch(blocked, EventType::kTouchPressed, 0, 2);
        if (failure == 2) touch(blocked, EventType::kTouchCancelled);
        touch(blocked, EventType::kTouchReleased);
        if (failure == 3) blocked.session_.clear();
        if (failure == 4) blocked.id_ = "already-active";
        if (failure == 5) blocked.input_method_ = nullptr;
        if (failure == 6) blocked.input.client = nullptr;
        if (failure == 7) blocked.client.type = ui::TEXT_INPUT_TYPE_NONE;
        settle(blocked, failure == 8 ? 1501 : 80);
        assert(blocked.admitted == 0);
    }
    NativeKeyboard synthetic;
    touch(synthetic, EventType::kTouchPressed, 0, 1, ui::EF_IS_SYNTHESIZED);
    touch(synthetic, EventType::kTouchReleased, 0, 1, ui::EF_IS_SYNTHESIZED);
    settle(synthetic);
    assert(synthetic.admitted == 0);
    NativeKeyboard mouse;
    ui::MouseEvent down{EventType::kMousePressed, {0, 0}};
    ui::MouseEvent up{EventType::kMouseReleased, {0, 0}};
    mouse.OnMouseEvent(&down); mouse.OnMouseEvent(&up); settle(mouse);
    assert(mouse.admitted == 1);
    NativeKeyboard local;
    local.local_open_ = true;
    touch(local, EventType::kTouchPressed);
    touch(local, EventType::kTouchReleased);
    local.OnMouseEvent(&down); local.OnMouseEvent(&up);
    settle(local);
    assert(local.activation_ == 0 && local.admitted == 0);

    LocalView keys;
    NativeKeyboard docked;
    docked.phone_ = true;
    docked.local_open_ = true;
    docked.local_view_ = &keys;
    docked.id_ = "previous-field";
    touch(docked, EventType::kTouchPressed, 150);
    touch(docked, EventType::kTouchMoved, 0);
    touch(docked, EventType::kTouchReleased);
    settle(docked);
    assert(keys.handled == 3 && !docked.key_contact_phone_);
    assert(docked.activation_ == 0 && docked.admitted == 0);
    touch(docked, EventType::kTouchPressed);
    touch(docked, EventType::kTouchReleased);
    settle(docked);
    assert(keys.handled == 3 && docked.admitted == 1);
    touch(docked, EventType::kTouchPressed, 222);
    assert(keys.edge_only);
    touch(docked, EventType::kTouchReleased, 222);
    assert(!keys.edge_only && keys.handled == 5);
    touch(docked, EventType::kTouchPressed, 222);
    touch(docked, EventType::kTouchMoved, 190);
    touch(docked, EventType::kTouchReleased, 190);
    assert(!keys.edge_only && keys.handled == 6 && docked.admitted == 1);

    assert(!Numeric(&mouse.client));
    for (auto mode : {ui::TEXT_INPUT_MODE_NUMERIC, ui::TEXT_INPUT_MODE_DECIMAL}) {
        mouse.client.mode = mode; assert(Numeric(&mouse.client));
    }
    mouse.client.mode = ui::TEXT_INPUT_MODE_DEFAULT;
    for (auto type : {ui::TEXT_INPUT_TYPE_NUMBER, ui::TEXT_INPUT_TYPE_TELEPHONE}) {
        mouse.client.type = type; assert(Numeric(&mouse.client));
    }
    mouse.client.type = ui::TEXT_INPUT_TYPE_NULL;
    assert(!Editable(&mouse.client));
}

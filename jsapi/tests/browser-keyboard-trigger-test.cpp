#include <cassert>
#include <cstdint>
#include <functional>
#include <set>
#include <string>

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
    int x = 0, y = 0;
    Point OffsetFromOrigin() const { return *this; }
    int LengthSquared() const { return x * x + y * y; }
};
inline Point operator+(Point a, Point b) { return {a.x + b.x, a.y + b.y}; }
inline Point operator-(Point a, Point b) { return {a.x - b.x, a.y - b.y}; }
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
}
struct Widget {
    gfx::Point GetWindowBoundsInScreen() { return {20, 30}; }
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
    bool HandleTouch(ui::TouchEvent*) { return false; }
    void SetTouchBlocked(bool) {}
    void CancelHeldKeys() {}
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
    base::TimeTicks activation_started_;
    int64_t activation_event_time_us_ = 0;
    gfx::Point activation_point_;
    unsigned activation_ = 0, consumed_activation_ = 0;
    bool activation_pending_ = false;
    bool local_open_ = false;
    LocalView* local_view_ = nullptr;
    std::set<int> activation_contacts_;
    Timer activation_timer_;
    int admitted = 0;
    void Activate(gfx::Point, base::TimeTicks);
    void CompleteTap();
    void CancelTap();
    void OnTouchEvent(ui::TouchEvent*);
    void OnMouseEvent(ui::MouseEvent*);
    void TryOpen();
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
    touch(keyboard, EventType::kTouchPressed);
    base::now += 100;
    keyboard.TryOpen();
    assert(keyboard.admitted == 0); // DOWN is not an activation.
    touch(keyboard, EventType::kTouchReleased);
    keyboard.TryOpen();
    assert(keyboard.admitted == 0);
    settle(keyboard);
    assert(keyboard.admitted == 1);
    assert(keyboard.activation_point_.x == 20 && keyboard.activation_point_.y == 30);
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

#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <limits.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/stat.h>
#include <sys/ioctl.h>

static int home_key(int fd)
{
    struct stat info;
    char name[128] = {0};
    unsigned long keys[KEY_CNT / (8 * sizeof(unsigned long)) + 1] = {0};
    const unsigned int bits = 8 * sizeof(unsigned long);
    if (fstat(fd, &info) || !S_ISCHR(info.st_mode)
        || ioctl(fd, EVIOCGNAME(sizeof(name)), name) < 0
        || (strcmp(name, "adc-keys") && strcmp(name, "gpio-keys"))
        || ioctl(fd, EVIOCGBIT(EV_KEY, sizeof(keys)), keys) < 0
        || !(keys[KEY_HOME / bits] & (1UL << (KEY_HOME % bits)))
        || (keys[KEY_POWER / bits] & (1UL << (KEY_POWER % bits))))
        return -1;
    struct input_event down[] = {{.type=EV_KEY,.code=KEY_HOME,.value=1}, {.type=EV_SYN,.code=SYN_REPORT}};
    struct input_event up[] = {{.type=EV_KEY,.code=KEY_HOME,.value=0}, {.type=EV_SYN,.code=SYN_REPORT}};
    int failed = write(fd, down, sizeof(down)) != (ssize_t)sizeof(down);
    if (!failed) {
        struct timespec delay = {.tv_sec=0,.tv_nsec=60000000};
        while (nanosleep(&delay,&delay) && errno==EINTR) {}
    }
    int released = write(fd, up, sizeof(up)) != (ssize_t)sizeof(up);
    return failed || released;
}

struct touch_info {
    char name[128];
    struct input_absinfo x, y, slots;
    int active;
};

static int query_touch(int fd, struct touch_info *value)
{
    struct stat info;
    memset(value, 0, sizeof(*value));
    int tracking[33] = {ABS_MT_TRACKING_ID};
    if (fstat(fd, &info) || !S_ISCHR(info.st_mode)
        || ioctl(fd, EVIOCGNAME(sizeof(value->name)), value->name) < 0
        || ioctl(fd, EVIOCGABS(ABS_MT_POSITION_X), &value->x)
        || ioctl(fd, EVIOCGABS(ABS_MT_POSITION_Y), &value->y)
        || ioctl(fd, EVIOCGABS(ABS_MT_SLOT), &value->slots)
        || value->slots.minimum != 0 || value->slots.maximum < 0 || value->slots.maximum >= 32
        || value->x.minimum >= value->x.maximum || value->y.minimum >= value->y.maximum
        || ioctl(fd, EVIOCGMTSLOTS((value->slots.maximum + 2) * sizeof(int)), tracking)) {
        fprintf(stderr, "cannot inspect multitouch device: %s\n", strerror(errno));
        return -1;
    }
    value->name[sizeof(value->name) - 1] = 0;
    for (int i = 1; i <= value->slots.maximum + 1; ++i) value->active += tracking[i] >= 0;
    return 0;
}

static int describe_touch(int fd)
{
    struct touch_info value;
    if (query_touch(fd, &value)) return -1;
    printf("{\"read_only\":true,\"name\":\"");
    for (const unsigned char *p = (const unsigned char *)value.name; *p; ++p) {
        if (*p == '"' || *p == '\\') printf("\\%c", *p);
        else if (*p < 32 || *p > 126) printf("\\u%04x", *p);
        else putchar(*p);
    }
    printf("\",\"x_min\":%d,\"x_max\":%d,\"y_min\":%d,\"y_max\":%d,"
        "\"slots\":%d,\"active_contacts\":%d}\n", value.x.minimum, value.x.maximum,
        value.y.minimum, value.y.maximum, value.slots.maximum + 1, value.active);
    return 0;
}

static int emit_event(int fd, uint16_t type, uint16_t code, int32_t value)
{
    struct input_event event = {
        .type = type,
        .code = code,
        .value = value,
    };

    if (write(fd, &event, sizeof(event)) == (ssize_t)sizeof(event))
        return 0;
    fprintf(stderr, "write type=%u code=%u value=%d failed: %s\n",
        type, code, value, strerror(errno));
    return -1;
}

static int sync_events(int fd)
{
    return emit_event(fd, EV_SYN, SYN_REPORT, 0);
}

static int touch_down(int fd, int x, int y)
{
    static int tracking_id = 20000;

    return emit_event(fd, EV_ABS, ABS_MT_SLOT, 0)
        || emit_event(fd, EV_ABS, ABS_MT_TRACKING_ID, tracking_id++)
        /* Force coordinates after opening a fresh reader; evdev suppresses
         * values identical to the device's last contact, even across restarts. */
        || emit_event(fd, EV_ABS, ABS_MT_POSITION_X, x > 0 ? x - 1 : x + 1)
        || emit_event(fd, EV_ABS, ABS_MT_POSITION_Y, y > 0 ? y - 1 : y + 1)
        || emit_event(fd, EV_ABS, ABS_MT_POSITION_X, x)
        || emit_event(fd, EV_ABS, ABS_MT_POSITION_Y, y)
        || emit_event(fd, EV_ABS, ABS_MT_TOUCH_MAJOR, 20)
        || emit_event(fd, EV_KEY, BTN_TOUCH, 1)
        || emit_event(fd, EV_KEY, BTN_TOOL_FINGER, 1)
        || sync_events(fd);
}

static int touch_move(int fd, int x, int y)
{
    return emit_event(fd, EV_ABS, ABS_MT_SLOT, 0)
        || emit_event(fd, EV_ABS, ABS_MT_POSITION_X, x)
        || emit_event(fd, EV_ABS, ABS_MT_POSITION_Y, y)
        || sync_events(fd);
}

static int touch_up(int fd)
{
    /* Restore the synthetic size as well as tracking state. Attempt every
     * release even if a preceding write fails. */
    int failed = emit_event(fd, EV_ABS, ABS_MT_SLOT, 0);
    failed |= emit_event(fd, EV_ABS, ABS_MT_TOUCH_MAJOR, 0);
    failed |= emit_event(fd, EV_ABS, ABS_MT_TRACKING_ID, -1);
    failed |= emit_event(fd, EV_KEY, BTN_TOUCH, 0);
    failed |= emit_event(fd, EV_KEY, BTN_TOOL_FINGER, 0);
    failed |= sync_events(fd);
    return failed;
}

static void sleep_milliseconds(int milliseconds)
{
    struct timespec delay = {
        .tv_sec = milliseconds / 1000,
        .tv_nsec = (long)(milliseconds % 1000) * 1000000L,
    };
    while (nanosleep(&delay, &delay) && errno == EINTR) {
    }
}

static int tap(int fd, int x, int y)
{
    if (touch_down(fd, x, y))
        return -1;
    sleep_milliseconds(60);
    return touch_up(fd);
}

static int admit_tap(int fd,const char *gate,int x,int y)
{
    int permission=open(gate,O_WRONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    struct stat st;
    if(permission<0 || fstat(permission,&st) || !S_ISREG(st.st_mode) || st.st_uid!=geteuid()
        || (st.st_mode&0777)!=0600 || st.st_size!=1) {
        if(permission>=0)close(permission);
        return -1;
    }
    int result=pwrite(permission,"1",1,0)==1?0:-1;
    close(permission);
    return result?result:tap(fd,x,y);
}

static int swipe(int fd, int x1, int y1, int x2, int y2, int steps, int duration_ms, int settle_ms)
{
    if (steps < 2)
        steps = 2;
    if (duration_ms < steps)
        duration_ms = steps;
    if (touch_down(fd, x1, y1))
        return -1;

    for (int step = 1; step <= steps; ++step) {
        sleep_milliseconds(duration_ms / steps);
        int x = x1 + (x2 - x1) * step / steps;
        int y = y1 + (y2 - y1) * step / steps;
        if (touch_move(fd, x, y))
            return -1;
    }
    sleep_milliseconds(settle_ms);
    return touch_up(fd);
}

static int pair(int fd, int x1, int y1, int x2, int y2)
{
    if (touch_down(fd, x1, y1)) return -1;
    int failed = emit_event(fd, EV_ABS, ABS_MT_SLOT, 1)
        || emit_event(fd, EV_ABS, ABS_MT_TRACKING_ID, 30000)
        || emit_event(fd, EV_ABS, ABS_MT_POSITION_X, x2 > 0 ? x2 - 1 : x2 + 1)
        || emit_event(fd, EV_ABS, ABS_MT_POSITION_Y, y2 > 0 ? y2 - 1 : y2 + 1)
        || emit_event(fd, EV_ABS, ABS_MT_POSITION_X, x2)
        || emit_event(fd, EV_ABS, ABS_MT_POSITION_Y, y2)
        || sync_events(fd);
    sleep_milliseconds(100);
    int released = emit_event(fd, EV_ABS, ABS_MT_SLOT, 1)
        || emit_event(fd, EV_ABS, ABS_MT_TRACKING_ID, -1) || sync_events(fd);
    int first_released = touch_up(fd);
    return failed || released || first_released;
}

static int read_private(const char *path, char *data, size_t capacity)
{
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    struct stat st;
    if (fd < 0) return -1;
    int count = -1;
    if (!fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid()
        && (st.st_mode & 0777) == 0600)
        count = (int)read(fd, data, capacity);
    close(fd);
    return count;
}

static int admitted(const char *gate, const char *session_file, const char *session)
{
    char permission[2], actual[34];
    if (strlen(session) != 32) return 0;
    for (int i = 0; i < 32; ++i)
        if (!((session[i] >= '0' && session[i] <= '9') || (session[i] >= 'a' && session[i] <= 'f'))) return 0;
    int size = read_private(session_file, actual, sizeof(actual));
    return read_private(gate, permission, sizeof(permission)) == 1 && permission[0] == '1'
        && (size == 32 || (size == 33 && actual[32] == '\n')) && !memcmp(actual, session, 32);
}

static uint64_t monotonic_ns(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now)) return 0;
    return (uint64_t)now.tv_sec * 1000000000ULL + (uint64_t)now.tv_nsec;
}

static volatile sig_atomic_t swipe_interrupted;
static void interrupt_swipe(int signal) { (void)signal; swipe_interrupted = 1; }

static int guarded_swipe(int fd, char **argv, uint64_t timing[4], int final_packet)
{
    int values[6];
    for (int i = 0; i < 6; ++i) {
        char *end;errno = 0;
        long value = strtol(argv[6+i], &end, 10);
        if (errno || !argv[6+i][0] || *end || value < INT_MIN || value > INT_MAX) return -1;
        values[i] = (int)value;
    }
    int steps = values[4], duration = values[5];
    if (steps < 2 || steps > 64 || duration < 32 || duration > 500 || duration < steps
        || (final_packet && (steps != 2 || duration > 160))
        || !admitted(argv[3], argv[4], argv[5])) return -1;
    struct touch_info info;
    if (query_touch(fd, &info) || info.active) return -1;
    for (int i = 0; i < 4; i += 2)
        if (values[i] < info.x.minimum || values[i] > info.x.maximum
            || values[i+1] < info.y.minimum || values[i+1] > info.y.maximum) return -1;
    struct sigaction action = {0}, old_int, old_term;
    action.sa_handler = interrupt_swipe;sigemptyset(&action.sa_mask);swipe_interrupted = 0;
    if (sigaction(SIGINT, &action, &old_int)) return -1;
    if (sigaction(SIGTERM, &action, &old_term)) { sigaction(SIGINT, &old_int, NULL);return -1; }
    int result = -1, attempted = 0;
    if (!swipe_interrupted && admitted(argv[3], argv[4], argv[5])) {
        timing[0] = monotonic_ns();
        if (timing[0]) {
            attempted = 1;result = touch_down(fd, values[0], values[1]);
            if (final_packet && !result) {
                sleep_milliseconds(duration);
                if (swipe_interrupted || !admitted(argv[3],argv[4],argv[5])) result = -1;
                else result = emit_event(fd,EV_ABS,ABS_MT_SLOT,0)
                    || emit_event(fd,EV_ABS,ABS_MT_POSITION_X,values[2])
                    || emit_event(fd,EV_ABS,ABS_MT_POSITION_Y,values[3]);
                /* No SYN here: touch_up publishes the final position and lift
                 * together, reproducing a controller's short last packet. */
            }
            for (int step = 1; !final_packet && !result && step <= steps; ++step) {
                sleep_milliseconds(duration / steps);
                if (swipe_interrupted || !admitted(argv[3], argv[4], argv[5])) { result = -1;break; }
                result = touch_move(fd, (int)(values[0] + ((int64_t)values[2]-values[0])*step/steps),
                    (int)(values[1] + ((int64_t)values[3]-values[1])*step/steps));
            }
        }
    }
    if (attempted) {
        if (touch_up(fd)) result = -1;
        timing[1] = monotonic_ns();
        if (timing[1] <= timing[0] || swipe_interrupted) result = -1;
    }
    sigaction(SIGTERM, &old_term, NULL);sigaction(SIGINT, &old_int, NULL);
    return result;
}

static int reverse_swipe(int fd, char **argv, uint64_t timing[4])
{
    int steps = atoi(argv[10]), duration = atoi(argv[11]);
    if (steps < 2 || steps > 64 || duration < 32 || duration > 500 || duration < steps) return -1;
    int points[4] = {atoi(argv[6]), atoi(argv[7]), atoi(argv[8]), atoi(argv[9])};
    for (int pass = 0; pass < 2; ++pass) {
        if (!admitted(argv[3], argv[4], argv[5])) return -1;
        int a = pass ? 2 : 0, b = pass ? 0 : 2;
        timing[pass * 2] = monotonic_ns();
        if (!timing[pass * 2]) return -1;
        if (swipe(fd, points[a], points[a+1], points[b], points[b+1], steps, duration, 0)) {
            touch_up(fd);
            return -1;
        }
        timing[pass * 2 + 1] = monotonic_ns();
        if (timing[pass * 2 + 1] <= timing[pass * 2]) return -1;
        if (!pass) sleep_milliseconds(5);
    }
    return 0;
}

int main(int argc, char** argv)
{
    int inspect = argc == 3 && !strcmp(argv[2], "info");
    int final_packet = argc == 12 && !strcmp(argv[2], "swipe-final-guarded");
    int guarded = argc == 12 && (!strcmp(argv[2], "swipe-guarded") || final_packet);
    int reverse = argc == 12 && (!strcmp(argv[2], "swipe-reverse") || !strcmp(argv[2], "swipe-reverse-timed"));
    int timed = reverse && !strcmp(argv[2], "swipe-reverse-timed");
    uint64_t timing[4] = {0};
    if (argc != 5 && argc != 6 && argc != 7 && argc != 9 && !reverse && !guarded && !(argc==3 && !strcmp(argv[2],"home")) && !inspect) {
        fprintf(stderr,
            "usage: %s DEVICE tap X Y\n"
            "       %s DEVICE double-tap X Y\n"
            "       %s DEVICE admit-tap GATE X Y\n"
            "       %s DEVICE hold X Y DURATION_MS\n"
            "       %s DEVICE swipe X1 Y1 X2 Y2 STEPS DURATION_MS\n"
            "       %s DEVICE drag X1 Y1 X2 Y2 STEPS DURATION_MS\n"
            "       %s DEVICE pair X1 Y1 X2 Y2\n"
            "       %s DEVICE swipe-reverse[-timed] GATE SESSION_FILE SESSION X1 Y1 X2 Y2 STEPS DURATION_MS\n"
            "       %s DEVICE swipe[-final]-guarded GATE SESSION_FILE SESSION X1 Y1 X2 Y2 STEPS DURATION_MS\n"
            "       %s VERIFIED_HOME_KEYS_DEVICE home\n"
            "       %s DEVICE info\n",
            argv[0], argv[0], argv[0], argv[0], argv[0], argv[0], argv[0], argv[0], argv[0], argv[0], argv[0]);
        return 2;
    }

    int fd = open(argv[1], (inspect ? O_RDONLY | O_NONBLOCK : O_WRONLY) | O_CLOEXEC);
    if (fd < 0) {
        fprintf(stderr, "open %s failed: %s\n", argv[1], strerror(errno));
        return 1;
    }

    int result;
    if (inspect)
        result = describe_touch(fd);
    else if (!strcmp(argv[2], "home") && argc == 3)
        result = home_key(fd);
    else if (!strcmp(argv[2], "tap") && argc == 5)
        result = tap(fd, atoi(argv[3]), atoi(argv[4]));
    else if (!strcmp(argv[2], "double-tap") && argc == 5) {
        result = tap(fd, atoi(argv[3]), atoi(argv[4]));
        if (!result) {
            sleep_milliseconds(80);
            result = tap(fd, atoi(argv[3]), atoi(argv[4]));
        }
    }
    else if (!strcmp(argv[2],"admit-tap") && argc==6)
        result=admit_tap(fd,argv[3],atoi(argv[4]),atoi(argv[5]));
    else if (!strcmp(argv[2], "hold") && argc == 6) {
        int duration = atoi(argv[5]);
        if (duration < 1 || duration > 5000) result = -1;
        else {
            result = touch_down(fd, atoi(argv[3]), atoi(argv[4]));
            if (!result) sleep_milliseconds(duration);
            int released = touch_up(fd);
            result = result || released;
        }
    }
    else if ((!strcmp(argv[2], "swipe") || !strcmp(argv[2], "drag")) && argc == 9)
        result = swipe(fd, atoi(argv[3]), atoi(argv[4]), atoi(argv[5]),
            atoi(argv[6]), atoi(argv[7]), atoi(argv[8]), !strcmp(argv[2], "drag") ? 250 : 0);
    else if (!strcmp(argv[2], "pair") && argc == 7)
        result = pair(fd, atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), atoi(argv[6]));
    else if (reverse)
        result = reverse_swipe(fd, argv, timing);
    else if (guarded)
        result = guarded_swipe(fd, argv, timing, final_packet);
    else {
        fprintf(stderr, "invalid command\n");
        result = -1;
    }

    close(fd);
    if (reverse) {
        printf("{\"reverse_swipe_status\":%d", result ? 1 : 0);
        if (timed)
            printf(",\"clock\":\"CLOCK_MONOTONIC\",\"windows_ns\":[[%llu,%llu],[%llu,%llu]]",
                (unsigned long long)timing[0], (unsigned long long)timing[1],
                (unsigned long long)timing[2], (unsigned long long)timing[3]);
        printf("}\n");
    }
    if (guarded)
        printf("{\"guarded_swipe_status\":%d,\"clock\":\"CLOCK_MONOTONIC\",\"window_ns\":[%llu,%llu]}\n",
            result ? 1 : 0, (unsigned long long)timing[0], (unsigned long long)timing[1]);
    return result ? 1 : 0;
}

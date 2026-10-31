/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "BrowserHostScene.h"
#include "../../chromium/platform/pen-host-scene-reader.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <sys/stat.h>

int main()
{
    using namespace browser::hostinput;
    const std::string session(32, 'a');
    Observation observation;
    observation.fresh = true; observation.observed = 1000;
    auto& facts = observation.facts;
    facts.supported = facts.complete = facts.foreground = facts.hint = true;
    facts.gesturesVerified = true;
    facts.width = 568; facts.height = 1210;
    facts.hintX = 194; facts.hintY = 1190; facts.hintWidth = 180; facts.hintHeight = 8;
    const int expected[][4] = {{194,1190,180,8}, {12,194,8,180}, {194,12,180,8}, {1190,194,8,180}};
    SceneConfig config;
    assert(config.edge == 20);
    {
        Observation meb = observation;
        meb.facts.hint = false; meb.facts.width = 960; meb.facts.height = 266;
        SceneConfig defaults;
        defaults.rotation = 270; defaults.width = 480; defaults.height = 960; defaults.x = 107;
        assert(makeScene(meb, session, true, defaults).state == PEN_HOST_CLEAR);
        meb.facts.gesturesVerified = false;
        assert(makeScene(meb, session, true, defaults).state == PEN_HOST_BLOCKED);
        meb.facts.gesturesVerified = true; defaults.edge = 0;
        assert(makeScene(meb, session, true, defaults).state == PEN_HOST_BLOCKED);
    }
    config.edge = 7;
    for (int r = 0; r < 4; ++r) {
        config.rotation = r * 90;
        config.width = r % 2 ? 1210 : 568; config.height = r % 2 ? 568 : 1210;
        auto scene = makeScene(observation, session, true, config);
        assert(scene.state == PEN_HOST_CLEAR && scene.count == 4 && scene.opacity_count == 1);
        assert(pen_host_scene_valid(&scene, session.c_str(), 1000001, config.width, config.height));
        const auto& rect = scene.reserved[0];
        assert(rect.x == expected[r][0] && rect.y == expected[r][1] &&
            rect.width == expected[r][2] && rect.height == expected[r][3]);
        assert(pen_host_rect_contains(&rect, rect.x, rect.y));
        assert(!pen_host_rect_contains(&rect, rect.x + rect.width, rect.y));
    }
    config.rotation = 180; config.width = 568; config.height = 1210;
    for (int fault = 0; fault < 10; ++fault) {
        Observation value = observation;
        SceneConfig invalid = config;
        if (fault == 0) value.fresh = false;
        if (fault == 1) value.facts.complete = false;
        // Diagnostic labels must not turn an incomplete scene into permission.
        value.facts.focusRendered = true;
        value.facts.focusType = "_ZTVN6falcon13FalconVWindowE";
        value.facts.windowTypes = value.facts.focusType;
        if (fault == 2) value.facts.foreground = false;
        if (fault == 3) value.facts.keyboard = true;
        if (fault == 4) value.facts.controlCenter = true;
        if (fault == 5) invalid.rotation = 45;
        if (fault == 6) invalid.edge = 0;
        if (fault == 7) invalid.x = 9999;
        if (fault == 9) value.facts.gesturesVerified = false;
        auto scene = makeScene(value, session, fault != 8, invalid);
        assert(scene.state == PEN_HOST_BLOCKED && !scene.count && !scene.opacity_count);
    }
    auto unsupported = observation; unsupported.facts.supported = false;
    assert(makeScene(unsupported, session, true, config).state == PEN_HOST_UNSUPPORTED);
    for (int window = 0; window < 2; ++window) {
        auto blockedUnsupported = unsupported;
        blockedUnsupported.facts.complete = false;
        blockedUnsupported.facts.keyboard = window == 0;
        blockedUnsupported.facts.controlCenter = window == 1;
        const auto blocked = makeScene(blockedUnsupported, session, true, config);
        assert(blocked.state == PEN_HOST_BLOCKED && !blocked.count && !blocked.opacity_count);
    }
    auto scene = makeScene(observation, session, true, config);
    assert(scene.reserved[1].height == 21 && scene.reserved[2].height == 21);
    assert(scene.reserved[3].width == 31);
    auto pageOwned = observation;
    pageOwned.facts.leftBackDisabled = true;
    auto released = makeScene(pageOwned, session, true, config);
    assert(released.count == 3 && released.opacity_count == 1);
    char path[] = "/tmp/host-scene-XXXXXX";
    int fd = mkstemp(path); assert(fd >= 0 && !fchmod(fd, 0600));
    assert(write(fd, &scene, sizeof(scene)) == sizeof(scene));
    struct pen_host_scene read{};
    assert(pen_host_scene_load(path, session.c_str(), 1000001, 568, 1210, &read));
    assert(!pen_host_scene_load(path, session.c_str(), 1500001, 568, 1210, &read));
    assert(!pen_host_scene_load(path, session.c_str(), 999999, 568, 1210, &read));
    assert(!pen_host_scene_load(path, std::string(32,'b').c_str(), 1000001, 568, 1210, &read));
    assert(!pen_host_scene_load(path, session.c_str(), 1000001, 1210, 568, &read));
    assert(!fchmod(fd, 0644));
    assert(!pen_host_scene_load(path, session.c_str(), 1000001, 568, 1210, &read));
    assert(!fchmod(fd, 0600));
    assert(write(fd, "x", 1) == 1);
    assert(!pen_host_scene_load(path, session.c_str(), 1000001, 568, 1210, &read));
    assert(!ftruncate(fd, sizeof(scene)));
    std::string link = std::string(path) + ".link";
    assert(!symlink(path, link.c_str()));
    assert(!pen_host_scene_load(link.c_str(), session.c_str(), 1000001, 568, 1210, &read));
    unlink(link.c_str()); close(fd); unlink(path);
    scene.opacity_count = 2;
    assert(!pen_host_scene_valid(&scene, session.c_str(), 1000001, 568, 1210));
    puts("Production host scene: four rotations, blocked/unsupported, exact owner/shape/freshness and private files passed");
}

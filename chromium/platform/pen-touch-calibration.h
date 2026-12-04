/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_TOUCH_CALIBRATION_H
#define PEN_TOUCH_CALIBRATION_H
#include "pen-evdev.h"
static inline bool pen_touch_calibrate_axis(int minimum, int maximum, int offset,
                                            int pixels, int *low, int *high)
{
    if (minimum >= maximum || pixels < 2) return false;
    if (!offset) { *low = minimum; *high = maximum; return true; }
    int64_t first = (int64_t)minimum + offset;
    int64_t last = first + pixels - 1;
    if (first < minimum || last > maximum || first >= last) return false;
    *low = (int)first; *high = (int)last;
    return true;
}
static inline bool pen_touch_calibration_apply(struct pen_touch_config *config, int offset_x, int offset_y,
                                               const struct input_absinfo *x, const struct input_absinfo *y)
{
    if (!config || !x || !y || config->width < 2 || config->height < 2 ||
        (config->rotation != 0 && config->rotation != 90 && config->rotation != 180 && config->rotation != 270)) return false;
    bool swapped = config->rotation == 90 || config->rotation == 270;
    return pen_touch_calibrate_axis(x->minimum, x->maximum, offset_x, swapped ? config->height : config->width, &config->xmin, &config->xmax)
        && pen_touch_calibrate_axis(y->minimum, y->maximum, offset_y, swapped ? config->width : config->height, &config->ymin, &config->ymax);
}
#endif

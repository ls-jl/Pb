/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
 * Sensor errors share the existing bounded packet channel, not SIGCHLD ownership.
 */
#ifndef PEN_ORIENTATION_SENSOR_PROTOCOL_H
#define PEN_ORIENTATION_SENSOR_PROTOCOL_H
#include "pen-orientation.h"
#define PEN_ORIENTATION_SAMPLE_ERROR UINT32_C(0x80000000)
static inline unsigned pen_orientation_sensor_for_exit(int code)
{
    return code==3?PEN_SENSOR_BUSY:code==4?PEN_SENSOR_CONTROL_FAILED:
        code==5?PEN_SENSOR_READ_FAILED:code==6?PEN_SENSOR_RESTORE_FAILED:PEN_SENSOR_HELPER_FAILED;
}
static inline unsigned pen_orientation_sample_error(const struct pen_orientation_sample *sample)
{
    if(!(sample->valid&PEN_ORIENTATION_SAMPLE_ERROR))return 0;
    unsigned status=sample->valid&~PEN_ORIENTATION_SAMPLE_ERROR;
    return status>=PEN_SENSOR_BUSY && status<=PEN_SENSOR_HELPER_FAILED?status:PEN_SENSOR_HELPER_FAILED;
}
#endif

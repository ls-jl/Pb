/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
/* AGPL section 7, Covered Pb Code only: LICENSES/Pb-Mali-Linking-Exception-1.0.txt */
/* ABI-name facade: --no-as-needed retains libmali.so.1 in DT_NEEDED.
 * EGL/GLES/GBM symbols resolve from that dependency, including dlsym(handle).
 * No vendor wrapper or hook code is used. */
static const char wrapper_notice[] __attribute__((used)) =
    "WPE4YDPv2 Mali ABI facade; Pb dual license (see LICENSE)";

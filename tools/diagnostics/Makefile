CC ?= cc
CXX ?= c++
CFLAGS ?= -O2 -Wall -Wextra
DRM_CFLAGS ?= $(shell pkg-config --cflags libdrm)
DRM_LIBS ?= -ldrm
EGL_CFLAGS ?= $(shell pkg-config --cflags egl glesv2 gbm)
EGL_LIBS ?= -lEGL -lGLESv2 -lgbm

TOOLS := \
	drm_fb_dump \
	dmabuf_dump \
	evdev_touch_injector \
	evdev_wake_key \
	pen_evdev_activity \
	pen-alsa-params \
	pen-alsa-capture-params \
	pen_video_capabilities \
	rga_rotate_probe \
	udp_flow_meta \
	udp_pcap_capture \
	udp_pcap_summary \
	uinput_touch_injector \
	video_overlay_probe \
	webrtc_sdp_answer_probe

.PHONY: all clean

all: $(TOOLS)

%: %.c
	$(CC) $(CFLAGS) $< -o $@

rga_rotate_probe: rga_rotate_probe.c
	$(CC) $(CFLAGS) $< -o $@ -ldrm -ldl

pen-alsa-params: pen-alsa-params.c
	$(CC) $(CFLAGS) $< -o $@ -lasound

pen-alsa-capture-params: pen-alsa-capture-params.c
	$(CC) $(CFLAGS) $< -o $@ -lasound

pen_kms_event_probe: pen_kms_event_probe.c ../../chromium/platform/pen-kms.c ../../chromium/platform/pen-kms.h
	$(CC) $(CPPFLAGS) $(CFLAGS) $(DRM_CFLAGS) $< -o $@ $(DRM_LIBS)

pen_primary_snapshot: pen_primary_snapshot.c
	$(CC) $(CPPFLAGS) $(CFLAGS) $(DRM_CFLAGS) $< -o $@ $(DRM_LIBS)

pen_perf_capability: pen_perf_capability.c
	$(CC) $(CPPFLAGS) $(CFLAGS) $< -o $@

pen_proc_resource_snapshot: pen_proc_resource_snapshot.c
	$(CC) $(CPPFLAGS) $(CFLAGS) -std=c11 $< -o $@

pen_egl_age_probe: pen_egl_age_probe.c pen_egl_age_logic.h ../../chromium/platform/pen-fence.h
	$(CC) $(CPPFLAGS) $(CFLAGS) -std=c11 $(DRM_CFLAGS) $(EGL_CFLAGS) $< -o $@ $(EGL_LIBS)

video_overlay_probe: video_overlay_probe.cpp
	$(CXX) $(CFLAGS) -std=c++11 $< -o $@ -ldrm

clean:
	rm -f $(TOOLS) pen_kms_event_probe pen_primary_snapshot pen_perf_capability pen_proc_resource_snapshot pen_egl_age_probe

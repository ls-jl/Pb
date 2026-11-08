#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT"

fail() {
    echo "check_repo: $*" >&2
    exit 1
}

require_file() {
    [ -f "$1" ] || fail "required file missing: $1"
}

reject_lfs_pointer() {
    if head -n 1 "$1" | grep -q 'git-lfs.github.com/spec'; then
        fail "LFS object is not materialized: $1"
    fi
}

dynamic_info() {
    if command -v readelf >/dev/null 2>&1; then
        readelf -d "$1"
    elif command -v objdump >/dev/null 2>&1; then
        objdump -p "$1"
    else
        fail 'readelf or objdump is required for ELF dependency checks'
    fi
}

echo '[1/8] JavaScript fixtures'
node scripts/test_keyboard_event.mjs
node scripts/test_keyboard_state.mjs
node scripts/test_keyboard_maxlength.mjs
node scripts/test_keyboard_cleanup.mjs
node scripts/test_keyboard_native_visibility.mjs
node scripts/test_keyboard_trigger.mjs
node scripts/test_display_resolver.mjs
node scripts/test_browser_lifecycle.mjs
node scripts/test_frame_hidden_return.mjs
node scripts/test_browser_foreground.mjs
node scripts/test_browser_foreground_ownership.mjs
node scripts/test_navigation.mjs
node scripts/test_page_lifecycle.mjs
node scripts/test_public_archive.mjs
python3 scripts/test_public_archive_policy.py
node scripts/test_build_environment.mjs
node scripts/test_native_source_inputs.mjs
node scripts/test_soname_normalization.mjs
node scripts/test_elf_abi.mjs
node scripts/test_frame_integrity.mjs
node scripts/test_gpu_tile_protocol.mjs
node scripts/test_evdev_protocol.mjs
node chromium/tests/test_compare_fixture.mjs
node chromium/tests/test_webgl_fixture.mjs
node chromium/tests/test_webgl_performance_fixture.mjs
node --test chromium/tests/test_webgl_vertex_bindings.mjs
node --test chromium/tests/test_webgl_resource_streaming.mjs
python3 chromium/tests/test_legacy_mali_barrier.py
python3 chromium/tests/test_build_support.py
python3 chromium/tests/touch_latency_test.py
c++ -std=c++11 -Wall -Wextra -Werror -Iwpe-drm \
    wpe-drm/tests/tile-prefetch-budget-test.cpp -o /tmp/wpe-tile-prefetch-budget-test
/tmp/wpe-tile-prefetch-budget-test
c++ -std=c++11 -Wall -Wextra -Werror \
    -Ijsapi/src/jsapi_browser \
    jsapi/src/jsapi_browser/BrowserFilesystem.cpp \
    jsapi/tests/browser-filesystem-test.cpp \
    -o /tmp/wpe-browser-filesystem-test
/tmp/wpe-browser-filesystem-test
c++ -std=c++11 -Wall -Wextra -Werror \
    -Ijsapi/src/jsapi_browser \
    jsapi/src/jsapi_browser/BrowserProcessIdentity.cpp \
    jsapi/tests/browser-process-identity-test.cpp \
    -o /tmp/wpe-browser-process-identity-test
/tmp/wpe-browser-process-identity-test
c++ -std=c++11 -Wall -Wextra -Werror \
    -Iwpe-drm wpe-drm/tests/video-release-queue-test.cpp \
    -o /tmp/wpe-video-release-queue-test
/tmp/wpe-video-release-queue-test
c++ -std=c++11 -Wall -Wextra -Werror -Iwpe-drm \
    wpe-drm/tests/video-wire-test.cpp -o /tmp/wpe-video-wire-test
/tmp/wpe-video-wire-test
c++ -std=c++11 -Wall -Wextra -Werror \
    -Iwpe-drm wpe-drm/tests/gpu-frame-validity-test.cpp \
    -o /tmp/wpe-gpu-frame-validity-test
/tmp/wpe-gpu-frame-validity-test
c++ -std=c++11 -Wall -Wextra -Werror -Iwpe-drm \
    $(pkg-config --cflags glib-2.0) wpe-drm/tests/rendering-fence-test.cpp \
    $(pkg-config --libs glib-2.0) -o /tmp/wpe-rendering-fence-test
/tmp/wpe-rendering-fence-test
c++ -std=c++11 -Wall -Wextra -Werror -Iwpe-drm \
    wpe-drm/tests/native-scroll-state-test.cpp -o /tmp/wpe-native-scroll-state-test
/tmp/wpe-native-scroll-state-test
c++ -std=c++11 -Wall -Wextra -Werror -Iwpe-drm \
    $(pkg-config --cflags glib-2.0) wpe-drm/tests/drm-ownership-test.cpp \
    $(pkg-config --libs glib-2.0) -o /tmp/wpe-drm-ownership-test
/tmp/wpe-drm-ownership-test
python3 chromium/tests/test_platform_gates.py
python3 chromium/tests/test_comparison_metrics.py
python3 chromium/tests/test_pen_memory_policy.py
python3 chromium/tests/test_memory_trace.py
python3 chromium/tests/test_keep_screen.py
python3 chromium/tests/test_production_embedder.py
python3 chromium/tests/test_tab_navigation.py
python3 chromium/tests/test_renderer_evidence.py
python3 chromium/tests/test_renderer_publication.py
python3 chromium/tests/test_browsing_data_completion.py
python3 chromium/tests/test_async_panel_replies.py
python3 chromium/tests/test_async_panel_trial.py
python3 chromium/tests/test_alpha_worker.py
python3 chromium/tests/test_supervisor_restart.py
python3 chromium/tests/test_gpu_session.py
python3 chromium/tests/test_native_gpu_owner.py
python3 chromium/tests/test_supervisor_finish.py
python3 chromium/tests/test_gpu_owner_removal_io.py
python3 chromium/tests/test_diagnostic_gpu_owner.py
python3 chromium/tests/test_diagnostic_gpu_runtime.py
python3 chromium/tests/test_diagnostic_gpu_packaging.py
python3 chromium/tests/test_pm_device_transaction.py
python3 chromium/tests/test_pm_browser_binding.py
python3 chromium/tests/test_browser_pm_supervisor.py
python3 chromium/tests/test_browser_pm_inputs.py
python3 chromium/tests/test_native_browser_pm_control.py
python3 chromium/tests/test_native_browser_pm_checks.py
python3 chromium/tests/test_native_browser_pm_transport.py
python3 chromium/tests/test_gpu_reset_sequence.py
python3 chromium/tests/test_reset_control_source_binding.py
python3 chromium/tests/test_gpu_fault_sequence.py
python3 chromium/tests/test_g17_compile_guards.py
python3 chromium/tests/test_context_fixture_marker.py
if [ -n "${PEN_G17_SOURCE:-}" ]; then
  python3 chromium/tests/test_gpu_devfreq_legacy.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_counter_terminal.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_fence_owner.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_context_drain.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_privileged.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_instrumentation.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_pm_drain.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_devfreq_publication.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_devfreq_client.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_devfreq_queue.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_devfreq_client.py --source-root "$PEN_G17_SOURCE" --refs
  python3 chromium/tests/test_g17_devfreq_lifecycle.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_reset_refs.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_reset_status.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_reset_fault.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_gpu_retired_callback.py --source-root "$PEN_G17_SOURCE"
  python3 chromium/tests/test_g17_counter_worker.py --source-root "$PEN_G17_SOURCE" --counter-terminal
fi
python3 chromium/tests/test_g17_stock_module_link.py
python3 chromium/tests/test_devfreq_helper_inspection.py
python3 chromium/tests/test_g17_kernel_build.py
python3 chromium/tests/test_stock_kernel_exports.py
python3 chromium/tests/test_mpp_encoder_candidate.py
python3 chromium/tests/test_mpp_idle.py
if [ -n "${PEN_MPP_SOURCE:-}" ]; then
  python3 chromium/tests/test_mpp_encoder_acquire.py --source-root "$PEN_MPP_SOURCE"
  python3 chromium/tests/test_mpp_encoder_probe.py --source-root "$PEN_MPP_SOURCE"
  python3 chromium/tests/test_mpp_encoder_power.py --source-root "$PEN_MPP_SOURCE"
  python3 chromium/tests/test_mpp_encoder_backend.py --source-root "$PEN_MPP_SOURCE"
  python3 chromium/tests/test_mpp_idle_client.py --source-root "$PEN_MPP_SOURCE"
  python3 chromium/tests/test_mpp_encoder_irq_probe.py --source-root "$PEN_MPP_SOURCE"
else
  printf '%s\n' 'MPP acquisition/probe/task/backend/idle-client/IRQ-publication actual-source checks skipped: set PEN_MPP_SOURCE to the pinned kernel checkout'
fi
python3 chromium/tests/test_gpu_supply_owner.py
python3 chromium/tests/test_gpu_supply_proxy.py
python3 chromium/tests/test_gpu_module_trial.py
python3 chromium/tests/test_stock_mali_trial.py
python3 chromium/tests/test_stock_gpu_browser_guard.py
python3 chromium/tests/test_gpu_owner_probe.py
python3 chromium/tests/test_gpu_platform_helper.py
python3 chromium/tests/test_gpu_domain.py
python3 chromium/tests/test_gpu_pmu.py
python3 chromium/tests/test_gpu_opps.py
python3 chromium/tests/test_gpu_thermal.py
python3 chromium/tests/test_gpu_thermal_client_failure.py
python3 chromium/tests/test_gpu_devfreq.py
python3 chromium/tests/test_pen_mali_pm.py
python3 chromium/tests/test_gpu_client_failure.py
python3 chromium/tests/test_g17_owned_resources.py
python3 chromium/tests/test_gpu_bootstrap.py
python3 chromium/tests/test_stock_platform_abi.py
python3 chromium/tests/test_stock_sync_abi.py
python3 chromium/tests/test_g17_source_bundle.py
python3 chromium/tests/test_g17_source_companion.py
python3 chromium/tests/test_g17_stock_source.py
python3 chromium/tests/test_remote_shell.py
python3 chromium/tests/test_browser_spawn.py
python3 chromium/tests/test_native_supervisor.py
python3 chromium/tests/test_native_supervisor.py --native-gpu-owner-only
python3 chromium/tests/test_native_stock_gpu_guard.py
python3 chromium/tests/test_supervisor_group_busy.py
python3 chromium/tests/test_native_stock_performance.py
python3 chromium/tests/test_native_stock_capture.py
python3 chromium/tests/test_native_stock_capture_checks.py
python3 chromium/tests/test_native_stock_capture_main.py
python3 chromium/tests/test_native_gpu_frame_integrity.py
python3 chromium/tests/test_native_gpu_frame_trial.py
python3 chromium/tests/test_native_gpu_frame_source_binding.py
python3 chromium/tests/test_native_stock_lifecycle.py
python3 chromium/tests/test_native_stock_media.py
python3 chromium/tests/test_native_input_activity.py
python3 chromium/tests/test_native_driver_search.py
python3 chromium/tests/test_session_lifetime.py
python3 chromium/tests/test_session_policy.py
python3 chromium/tests/test_ordinary_package_trial.py
python3 chromium/tests/test_ordinary_capture_checks.py
python3 chromium/tests/test_ordinary_capture_frame_checks.py
python3 chromium/tests/test_ordinary_ime_long_checks.py
python3 chromium/tests/test_ordinary_y07_long_ime.py
python3 chromium/tests/test_app_log_window.py
python3 chromium/tests/test_ordinary_capture_send_checks.py
python3 chromium/tests/test_ordinary_y07_send.py
python3 chromium/tests/test_ordinary_capture_send_gpu_loss.py
python3 chromium/tests/test_ordinary_capture_send_soak.py
python3 chromium/tests/test_alsa_capture_recovery.py
python3 chromium/tests/test_ordinary_capture_matrix.py
bash chromium/tests/test_primary_snapshot.sh
bash chromium/tests/test_visibility_copy_probe.sh
bash chromium/tests/test_gbm_copy_probe.sh
python3 chromium/tests/test_gbm_copy_trial.py
bash chromium/tests/test_copy_worker.sh
bash chromium/tests/test_alpha_client.sh
python3 chromium/tests/test_visibility_copy_trial.py
python3 chromium/tests/test_copy_worker_trial.py
python3 chromium/tests/test_visibility_copy_policy.py
python3 chromium/tests/test_visibility_reader_policy.py
python3 chromium/tests/test_native_primary_snapshot.py
python3 chromium/tests/test_ordinary_y07_ui_trial.py
python3 chromium/tests/test_native_compositor_loss_checks.py
python3 chromium/tests/test_second_sku_preflight.py
python3 chromium/tests/test_native_y07_keyboard_layout.py
python3 chromium/tests/test_native_ime_stale_checks.py
python3 chromium/tests/test_native_y07_ime_home_checks.py
python3 chromium/tests/test_ordinary_lifecycle_trial.py
python3 chromium/tests/test_ordinary_renderer_window.py
python3 chromium/tests/test_browser_shutdown_budget.py
python3 chromium/tests/test_session_exit_guard.py
python3 chromium/tests/test_toolbar_lifecycle.py
python3 chromium/tests/test_session_restore.py
python3 chromium/tests/test_cookie_key_fifo.py
python3 chromium/tests/test_profile_storage.py
python3 chromium/tests/test_native_profile_storage_trial.py
c++ -std=c++11 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -Ijsapi/src/jsapi_browser chromium/tests/session_policy_test.cc -o /tmp/pen-session-policy-test
/tmp/pen-session-policy-test
python3 chromium/tests/test_media_fixture_server.py
python3 chromium/tests/test_remote_rtc_signaling.py
python3 chromium/tests/test_remote_send_checks.py
node chromium/tests/test_remote_rtc_fixture.mjs
python3 chromium/tests/test_profile_trial_preflight.py
python3 chromium/tests/test_session_install_cleanup.py
python3 chromium/tests/test_native_profile_geometry.py
python3 chromium/tests/test_profile_input_observation.py
python3 chromium/tests/test_first_sku_chinese_keyboard.py
node chromium/tests/test_input_iframe_fixture.mjs
python3 chromium/tests/test_loopback_ime_preflight.py
python3 chromium/tests/test_native_profile_management_checks.py
python3 chromium/tests/test_native_profile_display.py
python3 chromium/tests/test_native_y07_profile_keyboard.py
python3 chromium/tests/test_native_migration_checks.py
python3 chromium/tests/test_native_settings_checks.py
python3 chromium/tests/test_native_settings_controls.py
python3 chromium/tests/test_native_gpu_restart_checks.py
python3 chromium/tests/test_native_gpu_loss_checks.py
python3 chromium/tests/test_native_stock_gpu_loss.py
python3 chromium/tests/test_gpu_reset_control.py
python3 chromium/tests/test_gpu_fault_control.py
python3 chromium/tests/test_diagnostic_gpu_fault.py
python3 chromium/tests/test_gpu_kernel_reset_fixture.py
python3 chromium/tests/test_native_gpu_kernel_reset.py
python3 chromium/tests/test_native_gpu_media_recovery.py
python3 chromium/tests/test_native_gpu_rtc_recovery.py
python3 chromium/tests/test_gpu_rtc_packets.py
node chromium/tests/test_gpu_rtc_fixture.mjs
python3 chromium/tests/test_mpp_context_recovery.py
python3 chromium/tests/test_rtc_mpp_recovery.py
python3 chromium/tests/test_rtc_mpp_encoder_recovery.py
node chromium/tests/test_gpu_recovery_fixture.mjs
python3 chromium/tests/test_perf_capability.py
python3 chromium/tests/test_fragment_paint_stage_source.py
python3 chromium/tests/test_fragment_paint_trace.py
python3 chromium/tests/test_guarded_swipe.py
python3 chromium/tests/test_evdev_activity.py
python3 chromium/tests/test_native_web_settings_checks.py
python3 chromium/tests/test_startup_fixture.py
python3 chromium/tests/test_native_startup_checks.py
python3 chromium/tests/test_cdp_client.py
python3 chromium/tests/test_native_performance_checks.py
python3 chromium/tests/test_native_menu_performance.py
python3 chromium/tests/test_native_menu_trace.py
python3 chromium/tests/test_native_memory_residency.py
python3 chromium/tests/test_native_physical_scroll.py
python3 chromium/tests/test_native_contact_timing.py
python3 chromium/tests/test_native_input_pipeline.py
python3 chromium/tests/test_native_scroll_stalls.py
python3 chromium/tests/test_native_pipeline_timing.py
python3 chromium/tests/test_native_swap_backpressure.py
python3 chromium/tests/test_shader_cache_checks.py
python3 chromium/tests/test_gpu_histogram_command.py
python3 chromium/tests/test_main_frame_timing.py
python3 chromium/tests/test_paint_cpu_budget.py
python3 chromium/tests/test_main_task_budget.py
python3 chromium/tests/test_cache_trace_processor.py
python3 chromium/tests/test_paint_cache_scan_source.py
python3 chromium/tests/test_pending_layer_matcher_source.py
python3 chromium/tests/test_paint_layer_stage_source.py
python3 chromium/tests/test_touch_time_source.py
python3 chromium/tests/test_input_queue_trace.py
python3 chromium/tests/test_alpha_gpu.py
python3 chromium/tests/test_visibility_gpu_policy.py
python3 chromium/tests/test_paint_layer_trace.py
python3 chromium/tests/test_paint_foreground_costs.py
python3 chromium/tests/test_wayland_begin_clock.py
python3 chromium/tests/test_begin_frame_identity.py
python3 chromium/tests/test_engine_build.py
python3 chromium/tests/test_runtime_cache.py
python3 chromium/tests/test_compare_native_performance.py
python3 chromium/tests/test_compare_dense_performance.py
python3 chromium/tests/test_native_stability_checks.py
python3 chromium/tests/test_native_latency_checks.py
python3 chromium/tests/test_native_ime_controls_checks.py
python3 chromium/tests/test_touch_diagnostics.py
python3 chromium/tests/test_touch_overrun_guard.py
cc -std=c11 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    chromium/tests/evdev_wake_key_test.c -o /tmp/pen-wake-key-test
/tmp/pen-wake-key-test
python3 chromium/tests/test_video_capabilities.py
python3 chromium/tests/test_capture_permissions.py
python3 chromium/tests/test_capture_permission_subscriptions.py
python3 chromium/tests/test_capture_permission_isolation.py
python3 chromium/tests/test_capture_host_probe.py
c++ -std=c++17 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    chromium/tests/capture_discovery_test.cc -o /tmp/pen-capture-discovery-test
/tmp/pen-capture-discovery-test
python3 chromium/tests/test_v4l2_camera_capabilities.py
python3 chromium/tests/test_v4l2_capture_payload.py
python3 chromium/tests/test_native_capture_audio_checks.py
python3 chromium/tests/test_native_capture_camera_checks.py
python3 chromium/tests/test_native_capture_av_checks.py
python3 chromium/tests/test_framework_state_probe.py
python3 chromium/tests/test_framework_y02.py
python3 chromium/tests/test_native_y02_scene.py
python3 chromium/tests/test_host_input_state.py
python3 chromium/tests/test_native_ime_limit_checks.py
python3 chromium/tests/test_native_library_checks.py
python3 chromium/tests/test_native_host_resources.py
python3 chromium/tests/test_runtime_distribution.py
python3 chromium/tests/test_package_gpu_default.py
python3 chromium/tests/test_mali_inputs.py
python3 chromium/tests/test_mali_development.py
python3 chromium/tests/test_privacy_http.py
python3 chromium/tests/test_device_privacy_fixture.py
python3 chromium/tests/test_media_fixture_route.py
python3 chromium/tests/test_media_activity_order.py
python3 chromium/tests/test_native_privacy_storage_checks.py
python3 chromium/tests/test_native_capture_denial_checks.py
node chromium/tests/test_capture_fixture.mjs
node chromium/tests/test_capture_permission_fixture.mjs
node chromium/tests/test_capture_ordinary_fixture.mjs
node chromium/tests/test_capture_frame_fixture.mjs
python3 chromium/tests/test_capture_frame_trial.py
node chromium/tests/test_capture_encode_fixture.mjs
node chromium/tests/test_privacy_frame_fixture.mjs
node chromium/tests/test_first_party_cookie_fixture.mjs
node chromium/tests/test_ime_controls_fixture.mjs
node chromium/tests/test_keyboard_close_probe.mjs
python3 chromium/tests/test_keyboard_close_probe_preflight.py
node chromium/tests/test_latency_fixture.mjs
python3 chromium/tests/test_vblank_probe.py
python3 chromium/tests/test_sync_file_peer.py
python3 chromium/tests/test_compare_sync_file_performance.py
cc -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    chromium/tests/pen-frame-metrics-test.c -o /tmp/pen-frame-metrics-test
/tmp/pen-frame-metrics-test
cc -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    chromium/tests/pen-frame-trace-test.c -o /tmp/pen-frame-trace-test
/tmp/pen-frame-trace-test
python3 chromium/tests/test_frame_trace_cli.py
python3 chromium/tests/test_native_frame_trace.py
cc -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    chromium/tests/pen-gate-trace-test.c -o /tmp/pen-gate-trace-test
/tmp/pen-gate-trace-test
python3 chromium/tests/test_native_gate_trace.py
python3 chromium/tests/test_native_alpha_trace.py
python3 chromium/tests/test_native_storage_checks.py
python3 chromium/tests/test_native_volume_checks.py
python3 chromium/tests/test_native_y07_volume_checks.py
python3 chromium/tests/test_mpp_evidence.py
python3 chromium/tests/test_native_media_transitions.py
node chromium/tests/test_media_transition_fixture.mjs
node chromium/tests/test_mse_fixture.mjs
python3 chromium/tests/test_native_mse_checks.py
python3 chromium/tests/test_mse_timeline.py
python3 chromium/tests/test_native_media_resources.py
python3 chromium/tests/test_native_rotated_media_checks.py
python3 chromium/tests/test_native_cpu_vpu_checks.py
python3 chromium/tests/test_native_media_cpu.py
python3 chromium/tests/test_direct_mpp.py
python3 chromium/tests/test_mpp_codec_probe.py
python3 chromium/tests/test_mpp_encoder.py
python3 chromium/tests/test_mpp_video_encoder_rates.py
python3 chromium/tests/test_mpp_video_encoder_worker.py
python3 chromium/tests/test_mpp_decoder_capabilities.py
python3 chromium/tests/test_mpp_decoder_initialize.py
python3 chromium/tests/test_native_webcodecs_controls.py
python3 chromium/tests/test_native_display_power.py
python3 chromium/tests/test_native_input_resync.py
node chromium/tests/test_display_power_fixture.mjs
node chromium/tests/test_webcodecs_controls_fixture.mjs
python3 chromium/tests/test_encoder_inputs.py
python3 chromium/tests/test_hevc_fixture.py
python3 chromium/tests/test_y02_hevc_preflight.py
python3 chromium/tests/test_host_hevc_sender.py
python3 chromium/tests/test_audio_clock_trace.py
python3 chromium/tests/test_webaudio_clock.py
python3 chromium/tests/test_webaudio_context_checks.py
python3 chromium/tests/test_device_fd.py
python3 chromium/tests/test_native_fd_snapshot.py
python3 chromium/tests/test_native_map_snapshot.py
python3 chromium/tests/test_native_resource_snapshot.py
python3 chromium/tests/test_native_thread_stacks.py
python3 chromium/tests/test_native_libc_stacks.py
python3 chromium/tests/test_repaint_window.py
python3 chromium/tests/test_damage_ownership.py
python3 chromium/tests/test_gl_damage_handoff.py
python3 chromium/tests/test_egl_age_probe.py
python3 chromium/tests/test_tile_raster_policy.py
python3 chromium/tests/test_webaudio_context_source.py
python3 chromium/tests/test_package_staging_cleanup.py
python3 chromium/tests/test_host_rtc_tools.py
node chromium/tests/test_hevc_rtc_fixture.mjs
node chromium/tests/test_hevc_chroma_fixture.mjs
python3 chromium/tests/test_hevc_chroma.py
python3 chromium/tests/test_native_pixmap_color_source.py
python3 chromium/tests/test_native_capture_encode_checks.py
python3 chromium/tests/test_native_capture_gpu_loss.py
python3 chromium/tests/test_capture_allocator_trace.py
python3 chromium/tests/test_capture_native_samples.py
python3 chromium/tests/test_native_rtc_stats_iterator_checks.py
node chromium/tests/test_rtc_stats_fixture.mjs
python3 chromium/tests/test_rtc_stats_iterator_source.py
python3 chromium/tests/test_source_patches.py
node scripts/test_native_encoder_fixture.mjs
python3 chromium/tests/test_audio_policy.py
python3 chromium/tests/test_audio_mixer_checks.py
python3 chromium/tests/test_direct_mpp_inputs.py
python3 chromium/tests/test_yuv_readback_policy.py
bash chromium/tests/test_cooperative_kms.sh
python3 chromium/tests/test_backend_acquire_fences.py
bash chromium/tests/test_capture_lease.sh
python3 chromium/tests/test_protocol_inputs.py
python3 chromium/tests/test_source_sync_trace.py
python3 chromium/tests/test_platform_build_inputs.py
python3 chromium/tests/test_rga_source.py
bash chromium/tests/test_rga_output.sh
python3 chromium/tests/test_rga_output_policy.py
python3 chromium/tests/test_gpu_probe_ownership.py
python3 chromium/tests/test_gbm_allocation_trace.py
python3 chromium/tests/test_gbm_config_probe.py
python3 chromium/tests/test_gbm_layout_probe.py
python3 chromium/tests/test_gbm_layout_trial.py
python3 chromium/tests/test_gbm_linear_fallback.py
bash chromium/tests/test_pen_shell.sh
python3 chromium/tests/test_pin_mapping.py
bash chromium/tests/test_evdev_seat.sh
python3 chromium/tests/test_cooperative_output.py
python3 chromium/tests/test_rotation_trial_geometry.py
node --test chromium/tests/test_rotation_webgl_completion.mjs
python3 chromium/tests/test_rotation_webgl_completion.py
python3 chromium/tests/test_rotation_owner_restore.py
python3 chromium/tests/test_retained_gpu_trial.py
python3 chromium/tests/test_engine_license_audit.py
python3 chromium/tests/test_engine_license_profile.py
python3 chromium/tests/test_engine_notice_bundle.py
python3 chromium/tests/test_rotation_fixture_cleanup.py
python3 chromium/tests/test_rotation_chrome_fixture.py
python3 chromium/tests/test_chrome_strings.py
python3 chromium/tests/test_chrome_control_theme.py
python3 chromium/tests/test_native_session_readiness.py
python3 chromium/tests/test_native_rotated_ime_checks.py
python3 chromium/tests/test_native_y07_rotated_ime.py
python3 chromium/tests/test_native_active_media_home.py
node chromium/tests/test_rotation_fixture.mjs

echo '[2/8] Shell syntax'
for script in wpe-drm/run.sh wpe-drm/runtime/*.sh scripts/*.sh chromium/platform/*.sh chromium/tests/*.sh; do
    case "$(head -n 1 "$script")" in
        *bash*) bash -n "$script" ;;
        *) sh -n "$script" ;;
    esac
done
sh scripts/test_memory_runtime.sh
sh scripts/test_gpu_profile.sh
while IFS= read -r patch; do
    case "$patch" in ''|'#'*) continue ;; esac
    require_file "wpe-drm/webkit-patches/$patch"
    git apply --numstat "wpe-drm/webkit-patches/$patch" >/dev/null \
        || fail "invalid WebKit patch syntax: $patch"
done < wpe-drm/webkit-patches/series

echo '[3/8] Chrome model test'
if ! command -v pkg-config >/dev/null 2>&1 || ! pkg-config --exists glib-2.0; then
    fail 'glib-2.0 development metadata is required for chrome model tests'
fi
cc -std=c11 -Wall -Wextra -Werror \
    $(pkg-config --cflags glib-2.0) \
    wpe-drm/browser-chrome-model.c wpe-drm/tests/browser-chrome-model-test.c \
    $(pkg-config --libs glib-2.0) \
    -o /tmp/wpe-browser-chrome-model-test
/tmp/wpe-browser-chrome-model-test
cc -std=c11 -Wall -Wextra -Werror -Iwpe-drm \
    $(pkg-config --cflags glib-2.0 gobject-2.0) \
    wpe-drm/browser-chrome-publisher.c wpe-drm/tests/browser-chrome-publisher-test.c \
    $(pkg-config --libs glib-2.0 gobject-2.0) -o /tmp/wpe-browser-chrome-publisher-test
/tmp/wpe-browser-chrome-publisher-test
cc -std=c11 -Wall -Wextra -Werror \
    $(pkg-config --cflags glib-2.0) \
    wpe-drm/browser-i18n.c wpe-drm/tests/browser-i18n-test.c \
    $(pkg-config --libs glib-2.0) \
    -o /tmp/wpe-browser-i18n-test
/tmp/wpe-browser-i18n-test
cc -std=c11 -Wall -Wextra -Werror \
    $(pkg-config --cflags glib-2.0) \
    wpe-drm/browser-navigation.c wpe-drm/tests/browser-navigation-test.c \
    $(pkg-config --libs glib-2.0) \
    -o /tmp/wpe-browser-navigation-test
/tmp/wpe-browser-navigation-test
cc -std=c11 -Wall -Wextra -Werror \
    $(pkg-config --cflags glib-2.0) \
    wpe-drm/browser-touch-gesture.c wpe-drm/tests/browser-touch-gesture-test.c \
    $(pkg-config --libs glib-2.0) -lm \
    -o /tmp/wpe-browser-touch-gesture-test
/tmp/wpe-browser-touch-gesture-test
cc -std=c11 -Wall -Wextra -Werror \
    $(pkg-config --cflags glib-2.0) \
    wpe-drm/browser-memory-policy.c wpe-drm/tests/browser-memory-policy-test.c \
    $(pkg-config --libs glib-2.0) \
    -o /tmp/wpe-browser-memory-policy-test
/tmp/wpe-browser-memory-policy-test

echo '[4/8] Profile database test'
if command -v pkg-config >/dev/null 2>&1 \
    && pkg-config --exists glib-2.0 sqlite3; then
    cc -std=c11 -Wall -Wextra -Werror \
        $(pkg-config --cflags glib-2.0 sqlite3) \
        wpe-drm/browser-profile-store.c wpe-drm/tests/browser-profile-store-test.c \
        $(pkg-config --libs glib-2.0 sqlite3) \
        -o /tmp/wpe-browser-profile-store-test
    /tmp/wpe-browser-profile-store-test
else
    fail 'glib-2.0/sqlite3 development metadata is required for profile tests'
fi

echo '[5/8] Optional legacy runtime completeness; native display tests'
case "${WPE_VALIDATE_LEGACY_RUNTIME:-0}" in
    0|1) ;;
    *) fail 'WPE_VALIDATE_LEGACY_RUNTIME must be 0 or 1' ;;
esac
if [ "${WPE_VALIDATE_LEGACY_RUNTIME:-0}" = 1 ]; then
for path in \
    assets/wpe-runtime/wpe-drm-minimal \
    assets/wpe-runtime/build-manifest.json \
    assets/wpe-runtime/lib/libWPEWebKit-2.0.so.1 \
    assets/wpe-runtime/lib/librga.so.2 \
    assets/wpe-runtime/lib/libavif.so.16 \
    assets/wpe-runtime/lib/libdav1d.so.7 \
    assets/wpe-runtime/lib/gstreamer-1.0/libgstinterleave.so \
    assets/wpe-runtime/lib/gstreamer-1.0/libgstdeinterlace.so \
    assets/wpe-runtime/lib/gstreamer-1.0/libgstalsa.so \
    assets/wpe-runtime/lib/gstreamer-1.0/libgstvolume.so \
    assets/wpe-runtime/lib/libasound.so.2 \
    assets/wpe-runtime/etc/ssl/certs/ca-certificates.crt \
    assets/wpe-runtime/libexec/wpe-webkit-2.0/WPEWebProcess \
    assets/wpe-runtime/libexec/wpe-webkit-2.0/WPENetworkProcess \
    assets/wpe-runtime/assets/fonts/miniapp/NotoSansSC-Regular.otf \
    libs/arm64-orange/libjsapi_browser.so; do
    require_file "$path"
    reject_lfs_pointer "$path"
done
dynamic_info assets/wpe-runtime/lib/libavif.so.16 \
    | grep -q 'NEEDED.*libdav1d.so.7' \
    || fail 'packaged AVIF decoder is not linked to the bundled dav1d runtime'
sh scripts/validate_gpu_runtime.sh optional
if [ -f assets/wpe-runtime/gpu/mali/lib/libmali.so.1 ]; then
    node scripts/test_mali_license.mjs
fi
webkit_entries=$(find assets/wpe-runtime/lib -maxdepth 1 \
    -name 'libWPEWebKit-2.0.so*' -print)
[ "$webkit_entries" = "assets/wpe-runtime/lib/libWPEWebKit-2.0.so.1" ] \
    && [ ! -L assets/wpe-runtime/lib/libWPEWebKit-2.0.so.1 ] \
    || fail 'runtime must contain exactly one regular libWPEWebKit-2.0.so.1'
dynamic_info assets/wpe-runtime/lib/libWPEWebKit-2.0.so.1 \
    | grep -q 'SONAME.*libWPEWebKit-2.0.so.1' \
    || fail 'WebKit ELF SONAME does not match the canonical package name'
[ ! -L assets/wpe-runtime/lib/librga.so.2 ] \
    || fail 'librga.so.2 must be the single regular packaged RGA library'
dynamic_info assets/wpe-runtime/lib/librga.so.2 \
    | grep -q 'SONAME.*librga.so.2' \
    || fail 'RGA ELF SONAME does not match the canonical package name'
for consumer in \
    assets/wpe-runtime/wpe-drm-minimal \
    assets/wpe-runtime/libexec/wpe-webkit-2.0/WPEWebProcess \
    assets/wpe-runtime/libexec/wpe-webkit-2.0/WPENetworkProcess; do
    dynamic_info "$consumer" | grep -q 'NEEDED.*libWPEWebKit-2.0.so.1' \
        || fail "$consumer does not depend on libWPEWebKit-2.0.so.1"
done
if [ -f 8001779591038449.1_0_0.amr ]; then
    sh scripts/verify_amr_runtime.sh
fi
node scripts/verify_build_manifests.mjs
else
    echo 'Source-only checkout: legacy WPE binaries are not distributed.'
    echo 'Validate assembled Chromium separately: npm run verify:runtime -- /absolute/runtime/path'
fi
c++ -std=c++11 -Wall -Wextra -Werror -c \
    jsapi/src/jsapi_browser/BrowserDisplayConfig.cpp \
    -o /tmp/wpe-browser-display-config.o
c++ -std=c++11 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -Ijsapi/src/jsapi_browser \
    jsapi/src/jsapi_browser/BrowserDisplayConfig.cpp jsapi/tests/browser_display_config_test.cpp \
    -o /tmp/wpe-browser-display-power-test
ASAN_OPTIONS=abort_on_error=1:handle_segv=0:detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 \
    timeout -s KILL 5 /tmp/wpe-browser-display-power-test

echo '[6/8] Generated-source policy'
[ ! -e assets/wpe-runtime/run.sh ] \
    || cmp -s wpe-drm/run.sh assets/wpe-runtime/run.sh \
    || fail 'assets/wpe-runtime/run.sh differs from wpe-drm/run.sh'
if [ -d assets/wpe-runtime/runtime ]; then
    for module in wpe-drm/runtime/*.sh; do
        generated="assets/wpe-runtime/runtime/$(basename "$module")"
        cmp -s "$module" "$generated" \
            || fail "generated runtime module differs from source: $module"
    done
fi

echo '[7/8] External fallback policy'
if rg -n '/userdisk/(wpe-drm2|wpe-cairo|mesa)' \
    src jsapi wpe-drm scripts --glob '!**/*.md'; then
    fail 'production source contains an external /userdisk runtime fallback'
fi
EVENT5_PATH='/dev/input/event''5'
if rg -n "$EVENT5_PATH" src jsapi wpe-drm scripts --glob '!**/*.md'; then
    fail 'production source contains the removed event5 touch fallback'
fi
if rg -n '/dev/input/by-path/hyn_ts' wpe-drm/run.sh; then
    fail 'production supervisor contains a hard-coded touch device fallback'
fi
if rg -n 'webkit_network_session_allow_tls_certificate_for_host' wpe-drm/wpe-drm-minimal.c; then
    fail 'launcher must not bypass TLS validation when the bundled CA exists'
fi
if ! rg -q 'Web process memory recovery stopped:.*auto_reload=0' \
    wpe-drm/wpe-drm-minimal.c; then
    fail 'memory-limit WebProcess termination must not auto-reload the failed page'
fi
if rg -n 'reason == WEBKIT_WEB_PROCESS_EXCEEDED_MEMORY_LIMIT.*schedule_web_process_reload' \
    wpe-drm/wpe-drm-minimal.c; then
    fail 'memory-limit recovery must require an explicit Retry/Home action'
fi
if rg -n '\.detach\(\)' jsapi/src/jsapi_browser --glob '*.{cpp,h}'; then
    fail 'JSAPI must not leave detached threads running across native module teardown'
fi
if rg -n '/home/parallels|qemu-x86_64|10\.211\.55\.4' scripts \
    --glob '*.sh' --glob '!check_repo.sh'; then
    fail 'build scripts contain a deprecated Parallels builder path'
fi

echo '[8/8] Patch series metadata'
require_file wpe-drm/webkit-patches/series
require_file wpe-drm/webkit-patches/revision
require_file wpe-drm/webkit-patches/inputs
while IFS= read -r patch; do
    case "$patch" in ''|'#'*) continue ;; esac
    require_file "wpe-drm/webkit-patches/$patch"
done < wpe-drm/webkit-patches/series
while IFS= read -r input; do
    case "$input" in ''|'#'*) continue ;; esac
    require_file "$input"
done < wpe-drm/webkit-patches/inputs
node - <<'NODE'
const fs = require('fs')
const mapping = JSON.parse(fs.readFileSync('wpe-drm/webkit-overlays.json'))
const series = fs.readFileSync('wpe-drm/webkit-patches/series', 'utf8').trim().split('\n')
for (const destination of Object.values(mapping).flat()) {
  for (const name of series) {
    const contents = fs.readFileSync(`wpe-drm/webkit-patches/${name}`, 'utf8')
    if (contents.includes(`+++ b/${destination}\n`)) {
      throw new Error(`Overlay has duplicate patch implementation: ${destination} in ${name}`)
    }
  }
}
console.log('single-source WebKit overlays: ok')
NODE

echo 'check_repo: all checks passed'

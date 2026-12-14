#!/bin/sh
# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT"

echo '[1/4] Chromium and MiniApp source regressions'
python3 -B scripts/license_headers.py --check
python3 -B scripts/test_license_headers.py
python3 -B scripts/test_legacy_headers.py
node scripts/test_app_identity.mjs
node scripts/test_periodic_table.mjs
python3 scripts/test_periodic_vector.py
python3 -B scripts/test_frontend.py --scratch /tmp
node scripts/test_keyboard_event.mjs
node scripts/test_keyboard_state.mjs
node scripts/test_keyboard_maxlength.mjs
node scripts/test_keyboard_cleanup.mjs
node scripts/test_keyboard_native_terminal.mjs
node scripts/test_keyboard_native_visibility.mjs
node scripts/test_keyboard_local_only.mjs
node scripts/test_keyboard_trigger.mjs
node scripts/test_display_resolver.mjs
node scripts/test_browser_lifecycle.mjs
node scripts/test_browser_entry.mjs
python3 chromium/tests/test_startup_preference.py
python3 chromium/tests/test_launch_ui.py
python3 chromium/tests/test_browser_bridge_context.py
node scripts/test_frame_hidden_return.mjs
node scripts/test_browser_foreground.mjs
node scripts/test_browser_foreground_ownership.mjs
node scripts/test_navigation.mjs
node scripts/test_page_lifecycle.mjs
node scripts/test_application_launch.mjs
node scripts/test_public_archive.mjs
python3 scripts/test_public_archive_policy.py
node scripts/test_build_environment.mjs
python3 chromium/tests/test_sdk_inputs.py
python3 chromium/tests/test_standalone_media.py
python3 chromium/tests/test_glibc231_abi.py
python3 chromium/tests/test_glibc229_libraries.py
node scripts/test_soname_normalization.mjs
node scripts/test_elf_abi.mjs
node scripts/test_frame_integrity.mjs
node chromium/tests/test_compare_fixture.mjs
node chromium/tests/test_webgl_fixture.mjs
node chromium/tests/test_webgl_performance_fixture.mjs
node --test chromium/tests/test_webgl_vertex_bindings.mjs
node --test chromium/tests/test_webgl_resource_streaming.mjs
node --test chromium/tests/test_final_motion_fixture.mjs
python3 chromium/tests/test_legacy_mali_barrier.py
python3 chromium/tests/test_webgl_sync_policy.py
python3 chromium/tests/test_mali_candidate.py
python3 chromium/tests/test_mali_experiment.py
python3 chromium/tests/test_native_runtime_marker.py
python3 chromium/tests/test_heap_lease.py
python3 chromium/tests/test_build_support.py
python3 chromium/tests/test_source_builder_contract.py
python3 chromium/tests/test_chrome_control_updates.py
python3 chromium/tests/test_uniform_ascii_layout.py
python3 chromium/tests/test_sparse_scroll.py
python3 chromium/tests/test_page_zoom_controls.py
python3 scripts/test_standalone_policy.py
python3 chromium/tests/test_package_launch.py
python3 chromium/tests/test_package_build_inputs.py
python3 chromium/tests/test_update_model.py
python3 chromium/tests/test_announcements.py
python3 chromium/tests/test_announcement_window.py
python3 chromium/tests/test_update_bridge.py
python3 chromium/tests/test_update_result.py
python3 chromium/tests/test_update_submit.py
python3 chromium/tests/test_update_elf.py
python3 chromium/tests/test_update_plane_release.py
node scripts/test_update_install.mjs
python3 chromium/tests/test_update_resume.py
python3 chromium/tests/test_update_body_window.py
python3 chromium/tests/test_update_sources.py
python3 chromium/tests/test_update_parallel_headers.py
python3 chromium/tests/test_update_download_sources.py
python3 chromium/tests/test_update_controller.py
python3 chromium/tests/run_pen_diagnostics_tests.py
python3 chromium/tests/test_update_archive.py
python3 chromium/tests/test_update_download_io.py
python3 chromium/tests/test_window_update.py
python3 chromium/tests/test_internal_page.py
python3 chromium/tests/test_pb_pages.py
python3 chromium/tests/test_internal_page_scroll.py
python3 chromium/tests/test_performance_policy.py
python3 chromium/tests/test_weston_supervised.py
python3 chromium/tests/test_runtime_call_audit.py
python3 chromium/tests/test_project_license.py
python3 chromium/tests/test_download_files.py
python3 chromium/tests/test_download_database.py
python3 chromium/tests/test_download_resume_lifetime.py
python3 chromium/tests/test_download_publication.py
python3 chromium/tests/test_profile_path.py
python3 chromium/tests/test_native_dialog_input.py
python3 chromium/tests/test_badging.py
python3 chromium/tests/test_upload_files.py
python3 chromium/tests/test_folder_chooser_lifetime.py
python3 chromium/tests/test_native_filename_encoding.py
python3 chromium/tests/test_catalog_lifetime.py
python3 chromium/tests/test_store_rows.py
python3 chromium/tests/test_download_rows.py
python3 chromium/tests/test_proxy.py
python3 chromium/tests/test_portal.py
python3 chromium/tests/test_installed_update_checks.py
python3 chromium/tests/test_gpu_stage.py
python3 chromium/tests/test_gpu_helper_inputs.py
python3 chromium/tests/test_gpu_launch_fixture.py
python3 chromium/tests/touch_latency_test.py
c++ -std=c++11 -Wall -Wextra -Werror \
    -Ijsapi/src/jsapi_browser \
    jsapi/src/jsapi_browser/BrowserFilesystem.cpp \
    jsapi/tests/browser-filesystem-test.cpp \
    -o /tmp/pen-browser-filesystem-test
/tmp/pen-browser-filesystem-test
c++ -std=c++11 -Wall -Wextra -Werror \
    -Ijsapi/src/jsapi_browser \
    jsapi/src/jsapi_browser/BrowserProcessIdentity.cpp \
    jsapi/tests/browser-process-identity-test.cpp \
    -o /tmp/pen-browser-process-identity-test
/tmp/pen-browser-process-identity-test
python3 chromium/tests/test_platform_gates.py
python3 chromium/tests/test_comparison_metrics.py
python3 chromium/tests/test_pen_memory_policy.py
python3 chromium/tests/test_pressure_recovery.py
python3 chromium/tests/test_generated_code_cache_policy.py
python3 chromium/tests/test_code_cache_fixture.py
python3 chromium/tests/test_memory_trace.py
python3 chromium/tests/test_keep_screen.py
python3 chromium/tests/test_pen_audio_routes.py
python3 chromium/tests/test_production_embedder.py
python3 chromium/tests/test_invisible_ime_scroll.py
python3 chromium/tests/test_pen_pinyin_engine.py --sanitizers
python3 chromium/tests/test_local_keyboard_layout.py
python3 chromium/tests/test_keyboard_edge_input.py
python3 chromium/tests/test_screen_safety.py
python3 chromium/tests/test_local_keyboard_controller.py
python3 chromium/tests/test_keyboard_performance.py
python3 chromium/tests/test_logical_text_runs.py
python3 chromium/tests/test_plain_text_run_positions.py
python3 chromium/tests/test_text_control_caret_reuse.py
python3 chromium/tests/test_local_keyboard_modes.py
python3 chromium/tests/test_local_keyboard_actions.py
python3 chromium/tests/test_local_keyboard_surface.py
python3 chromium/tests/test_selection_menu_expansion.py
python3 chromium/tests/test_local_keyboard_theme.py
python3 chromium/tests/test_local_keyboard_theme_view.py
python3 chromium/tests/test_local_keyboard_press.py
python3 chromium/tests/test_local_keyboard_touch_routing.py
python3 chromium/tests/test_local_keyboard_contacts.py
python3 chromium/tests/test_local_keyboard_preview.py
python3 chromium/tests/test_local_keyboard_candidates.py
python3 chromium/tests/test_local_keyboard_targeting.py
python3 chromium/tests/test_system_keyboard_handoff.py
python3 chromium/tests/test_address_edit_navigation.py
python3 chromium/tests/test_navigation_persistence.py
python3 chromium/tests/test_pinyin_inputs.py
python3 -B chromium/tests/test_runtime_assets.py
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
python3 chromium/tests/test_kernel_features.py
python3 chromium/tests/test_native_system_heap_owner.py
python3 chromium/tests/test_native_system_heap_guard.py
python3 chromium/tests/test_system_heap_inputs.py
python3 chromium/tests/test_system_heap_supervisor.py
python3 chromium/tests/test_boot_readback.py
python3 chromium/tests/test_gpu_owner_candidate.py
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
python3 chromium/tests/test_source_delivery_index.py
python3 chromium/tests/test_remote_shell.py
python3 chromium/tests/test_browser_spawn.py
python3 chromium/tests/test_native_supervisor.py
python3 chromium/tests/test_platform_startup.py
python3 chromium/tests/test_application_regressions.py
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
python3 chromium/tests/test_memory_safety.py
python3 chromium/tests/test_supervisor_memory_safety.py
python3 chromium/tests/test_session_swap.py
python3 chromium/tests/test_process_identity.py
python3 chromium/tests/test_inherited_null.py
python3 chromium/tests/test_preopened_entropy.py
python3 chromium/tests/test_gpu_upload_reclamation.py --sanitizers
python3 chromium/tests/test_gpu_upload_reclaim_policy.py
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
python3 chromium/tests/test_capsule.py
python3 chromium/tests/test_capsule_transparency.py
python3 chromium/tests/test_gesture_timing.py
python3 chromium/tests/test_run_log.py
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
python3 chromium/tests/test_game_experiment_window.py
python3 chromium/tests/test_poki_game_sampler.py
python3 chromium/tests/test_poki_physical_guidance.py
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
python3 chromium/tests/test_permission_toolbar.py
python3 chromium/tests/test_page_progress.py
python3 chromium/tests/test_capture_permission_requests.py
python3 chromium/tests/test_capture_renderer_preflight.py
python3 chromium/tests/test_capture_sessions_failure.py
python3 chromium/tests/test_capture_permission_subscriptions.py
python3 chromium/tests/test_capture_permission_isolation.py
python3 chromium/tests/test_capture_host_probe.py
c++ -std=c++17 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    chromium/tests/capture_discovery_test.cc -o /tmp/pen-capture-discovery-test
/tmp/pen-capture-discovery-test
python3 chromium/tests/test_v4l2_camera_capabilities.py
python3 chromium/tests/test_v4l2_capture_payload.py
python3 chromium/tests/test_camera_orientation_payload.py
python3 chromium/tests/test_camera_stream_mirror.py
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
python3 chromium/tests/test_gbm_native_api.py
python3 chromium/tests/test_pen_heap_limits.py
python3 chromium/tests/test_pen_heap_ownership.py
python3 chromium/tests/test_legacy419_heap.py
python3 chromium/tests/test_legacy_heap_inputs.py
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
node chromium/tests/test_camera_orientation_fixture.mjs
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
python3 chromium/tests/test_mpp_encoder_abi.py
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
python3 chromium/tests/test_kms_completion_policy.py
python3 chromium/tests/test_parent_surface_policy.py
python3 chromium/tests/test_strace_drm_atomic.py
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
python3 -B chromium/tests/test_ffmpeg_inputs.py
node scripts/test_native_encoder_fixture.mjs
python3 chromium/tests/test_audio_policy.py
python3 chromium/tests/test_stock_development_timeout.py
python3 chromium/tests/test_alsa_output_start.py
python3 chromium/tests/test_audio_null_stdin.py
python3 chromium/tests/test_audio_backend_factory.py
python3 chromium/tests/test_firmware_alsa_scope.py
python3 chromium/tests/test_audio_output_physical.py
python3 chromium/tests/test_mixer_open_retry.py
python3 chromium/tests/test_extensions.py
python3 chromium/tests/test_extension_package.py
python3 chromium/tests/test_extension_permission_grant.py
python3 chromium/tests/test_extension_frame_identity.py
python3 chromium/tests/test_extension_network_trial.py
python3 chromium/tests/fixtures/extensions/test_tab_query.py
python3 chromium/tests/test_guest_extension_retirement.py
python3 chromium/tests/test_extension_worker_policy.py
python3 chromium/tests/test_extension_ui_review.py
python3 chromium/tests/extension_runtime_trial.py --self-test
python3 chromium/tests/extension_browser_api_trial.py --self-test
python3 chromium/tests/test_run_audio_launch.py
python3 chromium/tests/test_audio_mixer_checks.py
python3 chromium/tests/test_direct_mpp_inputs.py
python3 chromium/tests/test_yuv_readback_policy.py
bash chromium/tests/test_cooperative_kms.sh
bash chromium/tests/test_platform_compat.sh
python3 chromium/tests/test_display_backend.py
python3 chromium/tests/test_backend_acquire_fences.py
python3 chromium/tests/test_backend_gbm_failure.py
python3 chromium/tests/test_output_fence.py
bash chromium/tests/test_capture_lease.sh
python3 chromium/tests/test_protocol_inputs.py
python3 chromium/tests/test_feedback_inputs.py
python3 chromium/tests/test_source_sync_trace.py
python3 chromium/tests/test_platform_build_inputs.py
python3 chromium/tests/test_rga_source.py
bash chromium/tests/test_rga_output.sh
python3 chromium/tests/test_rga_output_policy.py
python3 chromium/tests/test_gpu_probe_ownership.py
python3 chromium/tests/test_gpu_probe_diagnostics.py
python3 chromium/tests/test_gbm_allocation_trace.py
python3 chromium/tests/test_gbm_config_probe.py
python3 chromium/tests/test_gbm_layout_probe.py
python3 chromium/tests/test_gbm_layout_trial.py
python3 chromium/tests/test_gbm_linear_fallback.py
bash chromium/tests/test_pen_shell.sh
bash chromium/tests/test_orientation.sh
python3 chromium/tests/test_orientation_client.py
python3 chromium/tests/test_orientation_toggle.py
python3 chromium/tests/test_rotation_arrows.py
python3 chromium/tests/test_orientation_configure_redraw.py
python3 chromium/tests/test_pin_mapping.py
bash chromium/tests/test_evdev_seat.sh
bash chromium/tests/test_page_canvas.sh
python3 chromium/tests/test_page_canvas_view.py
python3 chromium/tests/test_page_safe_area.py
bash chromium/tests/test_evdev_resync.sh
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

echo '[2/4] Shell syntax'
for script in scripts/*.sh chromium/build-support/*.sh chromium/runtime/*.sh chromium/platform/*.sh chromium/tests/*.sh; do
    [ -f "$script" ] || continue
    case "$(head -n 1 "$script")" in
        *bash*) bash -n "$script" ;;
        *) sh -n "$script" ;;
    esac
done

echo '[3/4] Shared synchronization and gesture regressions'
bash scripts/test_shared_native.sh
bash scripts/test_touch_device.sh
bash scripts/test_browser_element_focus.sh
c++ -std=c++11 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-pie -no-pie \
    -Ijsapi/src/jsapi_browser \
    jsapi/src/jsapi_browser/BrowserDisplayConfig.cpp jsapi/tests/browser_display_config_test.cpp \
    -o /tmp/pen-browser-display-power-test
ASAN_OPTIONS=abort_on_error=1:handle_segv=0:detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 \
    timeout -s KILL 5 /tmp/pen-browser-display-power-test

echo '[4/4] Standalone source policy'
python3 -B scripts/generate_falcon_legal.py --check
node scripts/test_falcon_legal.mjs
python3 -B chromium/tests/test_internal_licenses.py
python3 -B chromium/tests/test_linked_notices.py
python3 -B scripts/test_codec_scope.py
python3 -B scripts/test_network_privacy.py
python3 -B scripts/test_source_delivery.py
python3 -B scripts/test_falcon_sdk.py
python3 -B scripts/test_contributor_rights.py
python3 -B scripts/test_sdk_host_abi.py
python3 -B scripts/test_sdk_candidate_objects.py
python3 -B scripts/test_contributor_disposition.py
python3 -B scripts/test_capsule_origin.py
python3 -B scripts/test_native_bsd_review.py
python3 -B scripts/test_browser_snapshot.py
python3 -B scripts/test_source_material_set.py
python3 -B chromium/tests/test_source_companion.py
python3 -B chromium/tests/test_linked_sources.py
python3 -B scripts/test_mali_combination.py
if python3 -B -c 'import apt_pkg' 2>/dev/null; then
    python3 -B chromium/tests/test_debian_sources.py
else
    echo 'Debian source collector fixtures skipped: python3-apt unavailable'
fi
if [ -e .git ]; then
    python3 -B scripts/generate_copyright_scope.py --check
    python3 -B scripts/test_copyright_scope.py
fi
python3 scripts/check_standalone.py
echo 'check_repo: all checks passed'

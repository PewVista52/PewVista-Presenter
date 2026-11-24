# IMPLEMENTATION_ROADMAP_NATIVE_V2.md

Status: planning document. No source code was written or changed to produce it.
Inputs: ARCHITECTURE_MASTER.md, DISPLAY_SYSTEM.md, NATIVE_DISPLAY_MIGRATION.md, NATIVE_RENDER_FAILURE_ANALYSIS.md, NATIVE_RENDER_ENGINE_V2.md.

Source references below were re-checked this session:
- `mirror.py:60` `SECONDARY_BACKEND_OBS`, `:67` `get_secondary_output_backend`, `:77` `save_secondary_output_backend`, `:261` `MirrorDisplayController`, `:1096` `render_preview_pil_image`, `:1430` `render_preview`, `:1443` `request_preview_render`, `:1601` `ensure_secondary_controller`, `:1910` `switch_output_backend`.
- `obs_secondary_display.py:2401` `_open_projector_if_needed`, `:2712` `push_state`, `:2862` `create_obs_secondary_mirror_window`.
- `tests/test_native_display.py:25` `test_backend_is_always_obs_and_save_keeps_password` (OBS-only behaviour; the file name is misleading).
- `tests/test_obs_secondary_display.py:396` `ObsProjectorMonitorTests`.

## 0. Scope Agreed For This Roadmap

| Requirement | Meaning used in this roadmap |
|---|---|
| Replace OBS for testing only | The native engine is used in the dev workspace to test the projector output. Operators keep OBS for live use until the owner decides otherwise. |
| Keep OBS as fallback | `obs` stays a selectable backend in every phase. |
| 720p only | Output is fixed at 1280x720. No resolution picker. |
| No audio | Video clips play silently. Clip audio stays on the OBS path. |
| Single monitor | The engine opens on one chosen monitor. Multi-window and multi-monitor spanning are out of scope. |
| Single process | The engine runs inside the PewVista process. No separate presenter process. This replaces the process split in NATIVE_RENDER_ENGINE_V2.md section 1 for the minimal version. |
| No GPU requirement | Only CPU and GDI or Tk drawing. No GPU path is built. |
| No Pillow rendering per frame | Pillow renders a slide once when its content changes. Video frames are not composed with Pillow. |
| No thread-per-render | One long-lived worker with a latest-wins slot. No new thread per render request. |

Phase names are the six in the request. They map to the phases in NATIVE_DISPLAY_MIGRATION.md section 6 as noted in each phase.

## 1. Phase Overview

| Phase | Name | Goal | Depends on | Risk | Complexity |
|---|---|---|---|---|---|
| 1 | Proof of concept | One fixed window on the chosen monitor at 1280x720, showing one static image | None | Medium | Low |
| 2 | Stable image rendering | Song and Bible text slides, set and clear, hot-plug safe | Phase 1 | Medium | Medium |
| 3 | Video rendering | Looping silent video background, frames presented on a timer, no restarts | Phase 2 | High | High |
| 4 | Overlay rendering | Overlays, watermark, hide/show, and the shared renderer contract | Phase 2 (Phase 3 for video overlays) | Medium | Medium |
| 5 | Performance validation | Measured CPU, RAM, and frame behaviour on the target PC | Phases 2–4 | Medium | Medium |
| 6 | OBS replacement testing | Side-by-side run against OBS with the owner's checklist; OBS still selectable | Phase 5 | Low–Medium | Medium |

## 2. Phase 1 – Proof of Concept

Goal: prove that a borderless 1280x720 window can be placed on the chosen monitor, shown, hidden and closed from inside PewVista without freezing the operator UI.

Work:
- Create the engine window on the monitor from `get_display_config()` bounds (same source as `_open_projector_if_needed`, `obs_secondary_display.py:2401`).
- Show one fixed test image that is generated once at start.
- Measure: window creation time, Tk loop latency while the window is open, and idle CPU.
- Use a separate throwaway script for the spike, not the main app, so release code is untouched.

Files affected:
- New: `native_display_engine.py` (proposed name; holds the engine only).
- New throwaway spike script (not shipped, deleted after the spike).
- None of the existing files are changed in this phase.

Classes affected:
- New: `NativeDisplayEngine` (window owner, no callbacks wired to `mirror.py` yet).

Functions affected:
- New only: window creation, monitor placement, show, hide, close.

Estimated risk: Medium. Main unknowns are DPI scaling and monitor order on the target PC.
Estimated complexity: Low (about 1–2 days of work).

Success metrics:
- Window appears on the chosen monitor at 1280x720 with no border, in 100% and 125% DPI scaling.
- Operator UI stays responsive (no UI call delayed more than 50 ms while the window is open; measured with the existing `perf_logging.log_timing`).
- Idle CPU of the engine under 2% on the Ryzen 3 3200U.
- Close releases the window; a second open works without restarting PewVista.

Exit: written measurements added to NATIVE_DISPLAY_MIGRATION.md section 6, Phase 0.

## 3. Phase 2 – Stable Image Rendering

Goal: show song and Bible slides correctly, switch between them, and clear them, with no per-frame Pillow work.

Work:
- Accept an already-rendered PIL image from the existing shared renderers (`overlay_layout.render_overlay_image`, `overlay_layout.render_bible_columns_overlay`). Do not change their signatures.
- Convert once to a Tk-ready image when the content changes. Keep one current image; do not regenerate on a timer.
- Use one latest-wins slot: a new request replaces a pending one; nothing queues up.
- Implement the callbacks that images need: `render`, `set_background`, `set_content`, `set_visible`, `close`, `is_alive`.
- Add a single-slot background cache limited to the current background only.

Files affected:
- `native_display_engine.py` (new).
- `mirror.py`: no change in this phase except through the backend seam from Phase 1 (see Section 9, item 1).
- `overlay_layout.py`: read-only reference. No change.

Classes affected:
- `NativeDisplayEngine` (extended).

Functions affected:
- `NativeDisplayEngine.render`, `set_background`, `set_content`, `set_visible`, `close`, `is_alive`, and the single worker's `_run` loop (names are proposals).
- Reference only: `overlay_layout.fit_overlay_layout` (1027), `render_overlay_image` (1184), `render_bible_columns_overlay` (1418).

Estimated risk: Medium. Layout must match the OBS output for the same slide.
Estimated complexity: Medium (about 3–5 days).

Success metrics:
- Same slide, same text fit, native vs OBS: compared as PNG at 1280x720, pixel difference within an agreed tolerance (owner to set; start at a small per-pixel tolerance).
- A slide change completes in under 100 ms on the target PC.
- Rapid slide changes (10 per second for 30 seconds) produce no backlog and no increase in memory.
- No new thread is created per slide change (checked by counting `threading.active_count()` before and after a 100-change run).

## 4. Phase 3 – Video Rendering

Goal: play a silent looping video background at 720p at a fixed presentation rate, without freezes, jumps, or restarts.

Work:
- Reuse `LoopingVideoReader` (`video_loop.py:43`) for decoding. It already scales inside ffmpeg (currently 480x270 preview size, so a 720p mode needs its own size setting, to be decided in Phase 3 design).
- Pull frames on one timer owned by the engine's single worker. Present on a fixed rate of 24 or 25 fps (owner to choose; 30 fps is the cap in NATIVE_RENDER_ENGINE_V2.md).
- Use the swap-at-loop-point approach in `video_loop.py` (`_swap_to_fresh_reader`, line 165). Do not restart the decoder on late frames; drop frames instead.
- Strip audio: ffmpeg is invoked without an audio stream (no-audio requirement).
- Keep at most one active and one standby ffmpeg child (as in `video_loop.py`, `_prewarm_worker`, line 130).

Files affected:
- `native_display_engine.py` (video path).
- `video_loop.py`: possible small change to accept a 720p target size. Must keep its current preview behaviour (used by `mirror.py:799-804`). Prefer a parameter with a default, not a change of the default.

Classes affected:
- `NativeDisplayEngine` (video path added).
- `LoopingVideoReader` (`video_loop.py:43`): one optional size parameter, if needed.

Functions affected:
- `LoopingVideoReader.frame_at_time` (222), `next_frame` (235), `close` (246): reused.
- `NativeDisplayEngine` video timer and frame-present method (names are proposals).

Estimated risk: High. Video was the main source of freezes in the old engine (see NATIVE_RENDER_FAILURE_ANALYSIS.md). The old engine restarted the pump after late frames.
Estimated complexity: High (about 1–2 weeks, including the measurements).

Success metrics:
- A 60-second loop plays without a freeze longer than 100 ms, measured by frame timestamps.
- No ffmpeg restart during a loop; the loop point swap happens without a black frame (checked by frame luminance).
- Measured frame drops on the target PC stay below 5% at 25 fps.
- Closing the engine leaves no ffmpeg process running (checked with a process count before and after).
- Engine RAM stays under the 600 MB working-set target from NATIVE_RENDER_ENGINE_V2.md section 6 at 720p.

Decision gate: if the 25 fps target fails on the target PC, lower the rate to 15 fps for backgrounds and record the result. Do not add a GPU path in this roadmap.

## 5. Phase 4 – Overlay Rendering

Goal: draw the song and Bible overlays, the scrolling overlay, and the watermark on top of the background, with the same visible result as OBS.

Work:
- Render each overlay once with the shared renderers when its content changes. Store it as one RGBA image in a small cache (byte cap, LRU). The cap is 64 MB, as in NATIVE_RENDER_ENGINE_V2.md section 6.
- Composite overlay onto the background once per change, not per video frame. For video backgrounds, the overlay is applied at present time with a single precomputed alpha blend only if the measurement in Phase 5 allows it; otherwise, present the overlay on a second transparent Tk layer (decision in Phase 4 design).
- Draw the watermark from `get_watermark_text()` (`licensing.py`) once into the overlay image. The OBS module already imports it (`obs_secondary_display.py:32`).
- Implement `set_overlay`, `set_hot_backgrounds`, and `warm_up` to match the callback contract in NATIVE_DISPLAY_MIGRATION.md section 1.
- Scrolling overlays: pre-render the scrolled strip once and move a window over it. Do not re-render per tick. (The old engine re-rendered on each `after` tick; see the failure analysis.)

Files affected:
- `native_display_engine.py` (overlay path, cache).
- `overlay_layout.py`: read-only. No change.
- `licensing.py`: read-only (`get_watermark_text`).

Classes affected:
- `NativeDisplayEngine` (overlay path).
- New small helper class for the overlay cache (name proposed: `OverlayCache`), in `native_display_engine.py`.

Functions affected:
- `NativeDisplayEngine.set_overlay`, `set_hot_backgrounds`, `warm_up` (proposed names).
- Reference only: `overlay_layout.render_sectioned_overlay_image`, `render_text_fields_overlay`, `render_scrolling_preview`.

Estimated risk: Medium. The watermark is a licence-related output, so it must not be missing.
Estimated complexity: Medium (about 1 week).

Success metrics:
- Each overlay type (plain song text, sectioned, Bible columns, scrolling) matches the OBS output at 1280x720 within the Phase 2 tolerance.
- Watermark visible on every native output; checked by pixel comparison of a known watermark area.
- Overlay cache stays under 64 MB during a 200-slide session.
- Changing one overlay does not re-render the background (checked with a render counter).

## 6. Phase 5 – Performance Validation

Goal: measure the engine against the targets in NATIVE_RENDER_ENGINE_V2.md sections 7 and 8, on the real low-spec PC, and decide go or no-go for Phase 6.

Work:
- Run the same five scripted scenarios on native and OBS with the same content:
  1. Static song slide for 5 minutes.
  2. Song slide change every 5 seconds for 5 minutes.
  3. Bible two-column slide for 5 minutes.
  4. Scrolling overlay for 5 minutes.
  5. Looping video background with overlay for 10 minutes.
- Run each with the installed PewVista running too (two instances side by side is the normal case on this PC).
- Record CPU per process, working set, frame timestamps, and any UI response delays over 50 ms.
- Do not touch the installed copy's processes, ports (4455), or data. Only the dev instance (port 4456) is measured.

Files affected:
- New measurement script under `scripts\` (name proposed), kept only if the owner wants it. Otherwise deleted after the run.
- `perf_logging.py`: reuse only.

Classes affected:
- None in the product code.

Functions affected:
- None in the product code.

Estimated risk: Medium. Results on this hardware decide whether the native path is worth keeping.
Estimated complexity: Medium (about 3–4 days, mostly test time).

Success metrics (proposals; owner confirms before the run):
- Native CPU of the engine process below 15% average on the Ryzen 3 3200U during scenario 5.
- Native working set below 600 MB at 720p.
- No frame gap above 100 ms during scenarios 1–5.
- Operator UI delay above 50 ms: zero occurrences in a 10-minute run.
- Native is no worse than OBS on CPU and frame gaps in scenarios 1–5. If it is worse, the roadmap stops at Phase 5.

Go/no-go: the owner reviews the table of results. Phase 6 starts only on a "go".

## 7. Phase 6 – OBS Replacement Testing

Goal: run the native engine as the projector output in the dev workspace for real services, with OBS still available as the fallback.

Work:
- Add a dev-only switch to choose `native` or `obs` in the Display settings. Default stays `obs`.
- Save the choice through `save_secondary_output_backend` (`mirror.py:77`), which must keep the OBS password in `obs_secondary_settings.json`.
- Run the owner's checklist: single monitor, unplug and replug the projector, DPI 100% and 125%, song text, sectioned overlay, Bible columns, scrolling overlay, video background, watermark, hide/show from the "Activate Secondary Screen" checkbox (`mirror_controller.enabled_var`, `mirror.py:300-301`).
- Record every failure in a table and fix or record it as a known limit.
- Operator UPDATE of OPERATING_MANUAL.txt is required in the same change if the switch is visible to users (repository rule).

Files affected:
- `mirror.py`: backend switch (`get_secondary_output_backend` line 67, `switch_output_backend` line 1910, `ensure_secondary_controller` line 1601).
- `main.py`: display settings wiring (around lines 3262–3290 and the controller creation near 3326). Read first, then a small change.
- `tests/test_native_display.py`: rewrite the OBS-only test at line 25 for the new contract (it currently asserts that `"native"` resolves to OBS).
- `tests/test_obs_secondary_display.py`: keep `ObsProjectorMonitorTests` (line 396) as the OBS regression set; add one native equivalent for hot-plug reopen.
- `run_reliability_checks.bat`: add the native test file to the release gate.
- `OPERATING_MANUAL.txt`: update if the switch is user-visible.

Classes affected:
- `MirrorDisplayController` (`mirror.py:261`): backend selection.
- `NativeDisplayEngine` (new behaviour exposed to the mirror).
- `ObsSecondaryDisplayController` (`obs_secondary_display.py:1247`): unchanged, fallback.

Functions affected:
- `get_secondary_output_backend`, `save_secondary_output_backend`, `switch_output_backend`, `ensure_secondary_controller`.
- Factory for the native output (proposed name `create_native_secondary_window`, modelled on `create_obs_secondary_mirror_window`, `obs_secondary_display.py:2862`).

Estimated risk: Low to medium. The fallback is already in place, so the real risk is the settings file and the operator flow.
Estimated complexity: Medium (about 1 week, mainly testing).

Success metrics:
- Full checklist passes with `native` selected, and every failure is either fixed or recorded with the owner's agreement.
- Switching `native` → `obs` → `native` works without restarting PewVista.
- `obs_secondary_settings.json` keeps the OBS password after every save (test case, one assertion).
- `run_reliability_checks.bat` passes.
- The installed copy is never touched during the test (checked by confirming its files and port 4455 are unchanged).

## 8. Files Summary

| File | Phases | Change type | Notes |
|---|---|---|---|
| `native_display_engine.py` (new) | 1–5 | New | All engine code. Proposed name. |
| `video_loop.py` | 3 | Small, optional | One size parameter with a default. Preview unchanged. |
| `mirror.py` | 6 | Medium | Backend selection only. Callback contract unchanged. |
| `main.py` | 6 | Small | Display settings wiring. |
| `obs_secondary_display.py` | — | None | Fallback. Reference only. |
| `overlay_layout.py` | — | None | Shared renderers. Signatures must not change. |
| `licensing.py` | 4 | None | `get_watermark_text` reused. |
| `perf_logging.py` | 5 | None | Reused for timing. |
| `tests/test_native_display.py` | 6 | Rewrite one test | Current test asserts OBS-only behaviour. |
| `tests/test_obs_secondary_display.py` | 6 | Add one test | Keep existing tests. |
| `run_reliability_checks.bat` | 6 | Small | Add the native test file. |
| `OPERATING_MANUAL.txt` | 6 | Documentation | Only if the switch is user-visible. |

## 9. Classes and Functions Summary

Classes:
- New: `NativeDisplayEngine` (`native_display_engine.py`), `OverlayCache` (helper, Phase 4).
- Changed: `MirrorDisplayController` (`mirror.py:261`) through backend selection only.
- Reused: `LoopingVideoReader` (`video_loop.py:43`), `ObsSecondaryDisplayController` (fallback, unchanged).

Functions:
- New (names proposed): `create_native_secondary_window`, `NativeDisplayEngine.render`, `set_background`, `set_overlay`, `set_content`, `set_hot_backgrounds`, `set_visible`, `warm_up`, `close`, `is_alive`, and the single worker loop.
- Changed: `get_secondary_output_backend` (`mirror.py:67`), `save_secondary_output_backend` (`mirror.py:77`), `ensure_secondary_controller` (`mirror.py:1601`), `switch_output_backend` (`mirror.py:1910`).
- Reused unchanged: `overlay_layout.render_overlay_image` (1184), `fit_overlay_layout` (1027), `render_bible_columns_overlay` (1418), `obs_secondary_display.create_obs_secondary_mirror_window` (2862), `_open_projector_if_needed` (2401, reference for monitor bounds).

Note on the existing test file: `tests/test_native_display.py` contains the OBS-only test at line 25. Its name suggests native tests exist. It does not. Renaming it is a decision for the owner, so it is not renamed in this roadmap.

## 10. Estimated Totals

| Item | Estimate |
|---|---|
| Overall risk | Medium. Video (Phase 3) is the main risk. |
| Overall complexity | Medium–High. Roughly 4–6 weeks of part-time work, including testing. |
| Fallback | OBS stays selectable through all six phases. |
| Hardest phase | Phase 3 (video at 720p with no audio on a 512 MB Vega 3 APU). |

Estimates are judgement-based. Phase 5 measurements replace them.

## 11. Open Decisions Before Phase 1

1. Tk `Toplevel` or PyQt6 for the window? Tk is recommended (no new dependency; the app is already Tk). A PyQt6 licence check is still needed if chosen.
2. Video frame rate: 25 fps or 15 fps as the fallback.
3. Phase 5 tolerance and sample sizes, as listed in Section 6.
4. Whether the measurement script in Phase 5 is kept or deleted.
5. What the "SEB secondary screen" note refers to (it is not mapped to code; confirm before Phase 6).
6. Whether to rename `tests/test_native_display.py` (currently OBS-only).

Next step: answer section 11, then start Phase 1 as a throwaway spike.

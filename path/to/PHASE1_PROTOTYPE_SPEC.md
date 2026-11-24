# PHASE1_PROTOTYPE_SPEC.md

Status: Proposal. No code exists yet. All numeric targets are proposals to be confirmed by measurement.

Sources:
- NATIVE_RENDER_ENGINE_V2.md (design baseline)
- NATIVE_RENDER_FAILURE_ANALYSIS.md (causes of the old engine's lag, buffering and pausing)
- IMPLEMENTATION_ROADMAP_NATIVE_V2.md (section 2, Phase 1)
- NATIVE_DISPLAY_MIGRATION.md (callback contract)

---

## 1. Purpose

Prove the native display architecture on the target hardware before any video work starts.

The prototype shows one static background image and one static block of lyrics on a second window at 720p. It runs in one process and does not replace OBS.

## 2. Scope

In scope:
- 720p output (1280 x 720), fixed size.
- Single monitor, chosen by the existing display selection.
- Static background image, drawn once per change.
- Static lyrics text, drawn once per change, on top of the background.
- Show, hide, close and reopen from the controller.
- Works at 100% and 125% Windows DPI scaling.

Out of scope:
- Video, GIF or any animated content.
- Audio of any kind.
- Replacing OBS in the live app. OBS stays the default and the only backend used in production.
- GPU-specific code. No OpenGL, Direct3D or Vulkan.
- Multiple monitors.
- Changes to `overlay_layout.py` rendering rules.

## 3. Required files

| File | Status | Purpose |
|---|---|---|
| `native_display_engine.py` (proposed name) | New | Phase 1 engine. Owns the window, the single render slot and the worker thread. |
| `tests/test_native_display_engine.py` (proposed name) | New | Unit tests for the slot logic and the callback contract. No window needed. |
| A throwaway spike script (proposed name `native_spike.py`, not shipped) | New, temporary | Opens the engine on a chosen monitor for manual DPI and placement checks. Deleted after Phase 1 passes. |

Read-only references (not changed in Phase 1):
- `mirror.py`: callback names and the backend factory location (`mirror.py:60`, `mirror.py:67`, `mirror.py:1601`).
- `obs_secondary_display.py`: projector bounds logic (`_open_projector_if_needed`, around line 2401).
- `overlay_layout.py`: `render_overlay_image` (around line 1184), reused later. Phase 1 may call it for lyrics only if it does not need changes.
- `main.py`: display bounds (`get_preview_size_for_bounds` around line 1363, `poll_display_bounds_changes` around line 4666).

Not changed in Phase 1:
- `mirror.py` backend selection. The roadmap says the backend seam is added in Phase 6. See section 9.
- `app_paths.py`, `windows_update.py`, licensing, and all installer or release files.

## 4. Required classes and functions (proposed names)

Classes:
- `NativeDisplayEngine`: the only public class. It implements the callback contract from NATIVE_DISPLAY_MIGRATION.md section 1 for the subset used in Phase 1: `set_background`, `set_content`, `set_visible`, `render`, `close`, `is_alive`, `warm_up`.
- `_RenderSlot`: holds the latest pending background and content. Each write replaces the previous one. It is not a queue.
- `_WindowHost`: owns the Tk `Toplevel`, its canvas and its placement on the chosen monitor.

Functions:
- `NativeDisplayEngine.set_background(path_or_image)`: loads and resizes the image to 1280 x 720 once, off the UI thread. Stores the result in the slot.
- `NativeDisplayEngine.set_content(lines, style)`: stores the lyrics text and style in the slot.
- `NativeDisplayEngine.render()`: asks the worker to rebuild the frame from the slot if the slot changed. It never starts a new thread.
- `NativeDisplayEngine.set_visible(flag)`: shows or hides the window without destroying it.
- `NativeDisplayEngine.close()`: stops the worker, destroys the window and releases the image references.
- `NativeDisplayEngine.is_alive()`: returns True while the worker and window exist.
- `_place_on_monitor(bounds)`: sets the window geometry once per monitor change. It must not be called per frame.

Names are proposals. Final names are fixed when the spike is written, and must match the callback contract used by `mirror.py`.

## 5. Design rules for Phase 1

These come from the failure analysis. Every rule below is a design choice never to repeat from the old engine:

1. One worker thread, created once at `warm_up` or on first use. No thread per render.
2. Latest-wins slot. A slow frame never builds a backlog.
3. The UI thread never does image decoding or resizing.
4. The background is decoded and resized to 720p once per change, then kept as a Tk image.
5. Lyrics are drawn once per content change, not per tick.
6. No `geometry()` call except on monitor change or first show.
7. No Pillow work per frame. Pillow is allowed only for the one-time background load and the lyrics raster.
8. No automatic quality step-down. The size is fixed at 720p.
9. Close must free the window and images, and must not leave the worker running.

## 6. Success criteria

All of these must pass on the target machine (Ryzen 3 3200U, Vega 3, 16 GB RAM).

| # | Criterion | Target | How measured |
|---|---|---|---|
| S1 | Window placed on the chosen monitor at 100% DPI | Correct bounds, no offset | Manual check with the spike |
| S2 | Window placed on the chosen monitor at 125% DPI | Correct bounds, no offset | Manual check with the spike |
| S3 | Background and lyrics visible at 720p | Both visible, text legible at 3 m | Manual check |
| S4 | Content change is applied | Visible within one frame of the change | Timestamp in log |
| S5 | UI call latency | Under 50 ms for `set_content` and `set_background` as called from the Tk thread | Timer around each call |
| S6 | No thread per render | Thread count stays constant across 100 content changes | Thread count before and after |
| S7 | Close and reopen | Window closes, reopens and shows the last content, with no leaked threads | Repeat 20 times, count threads and handles |
| S8 | Idle CPU | Under 2% with the window visible and no changes | Task Manager or `psutil`, 60 s sample |
| S9 | Working set | Under 250 MB with one 1920 x 1080 background loaded | `psutil` RSS after load |
| S10 | Tests | New unit tests pass; existing `run_reliability_checks.bat` still passes | Test run |

## 7. CPU target

- Idle, window visible, nothing changing: under 2% of total CPU.
- During a content change: under 10% for one second, then back to idle.
- Measured on the spike only. Not a shipped requirement until Phase 5.

## 8. RAM target

- Working set with one 1920 x 1080 background and lyrics: under 250 MB.
- No growth after 100 content changes (checked by a 100-change loop).
- The 600 MB working-set target in NATIVE_RENDER_ENGINE_V2.md section 6 applies from Phase 3 onward, not here.

These numbers are proposals. Record the real values in the Phase 1 result notes and revise if needed.

## 9. Open items to confirm before coding

1. Toolkit: this spec assumes Tk `Toplevel` (no new dependency). PyQt6 is not chosen. Its licence is unresolved.
2. Backend seam: the roadmap says `mirror.py` changes in Phase 6. This spec keeps `mirror.py` unchanged. The spike constructs `NativeDisplayEngine` directly, so no selector is needed.
3. Frame rate: NATIVE_RENDER_FAILURE_ANALYSIS.md proposes 30 fps. IMPLEMENTATION_ROADMAP_NATIVE_V2.md proposes 25 fps (fallback 15 fps). Phase 1 has no video, so this does not block Phase 1. Decide before Phase 3.
4. The "SEB secondary screen" note is not mapped to code. It must be explained before Phase 6.
5. `tests/test_native_display.py` asserts OBS-only behaviour and has a misleading name. Renaming it is not part of Phase 1. Ask first.
6. Whether OBS stays a permanent fallback. Recommended: yes. Not yet confirmed.

## 10. Rollback plan

Phase 1 changes only new files. Rollback is deletion:

1. Delete `native_display_engine.py`, the Phase 1 test file and the spike script.
2. Confirm `git status` shows no modified tracked files from Phase 1.
3. Run `run_reliability_checks.bat` to confirm the shipped app is unchanged.

Because `mirror.py` and the OBS path are not touched, the live app and its OBS fallback are unaffected even if Phase 1 fails.

If a later change touches `mirror.py`, its rollback is a single revert of that commit, and the OBS backend stays selected as the default.

## 11. Exit gate

Phase 1 is complete when S1 to S10 pass, the measured CPU and RAM values are recorded in this document, and the open items in section 9 are answered. Phase 2 (stable image rendering) starts only after that.

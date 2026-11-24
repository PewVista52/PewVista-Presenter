# NATIVE_DISPLAY_MIGRATION.md

Status: planning document. No source code was changed to produce it.
Scope: move the secondary (projector) output from OBS Studio to a native display engine inside PewVista.

## 1. Current and Target Architecture

Current (verified in source):

```
Operator UI (main.py, tabs)
  -> MirrorDisplayController (mirror.py:261)   builds previews, owns the secondary callbacks
     -> create_obs_secondary_mirror_window()   (obs_secondary_display.py:2862)
        -> ObsSecondaryDisplayController       (obs_secondary_display.py:1247)
           -> overlay PNG via overlay_layout.py (render_overlay_image, fit_overlay_layout)
           -> SecondaryStateServer (localhost HTTP, obs_secondary_display.py:884)
           -> obs-websocket -> OBS Studio browser source -> OBS projector window -> projector
```

Target:

```
Operator UI (main.py, tabs)
  -> MirrorDisplayController
     -> SecondaryOutput interface (new, same callback set)
        -> NativeDisplayEngine (new)  -> fullscreen Tk/PyQt window on the chosen monitor -> projector
```

Key fact that makes migration feasible: `mirror.py` talks to the secondary output only through a dict of callbacks returned by `create_obs_secondary_mirror_window` (`render`, `set_background`, `set_overlay`, `set_content`, `set_hot_backgrounds`, `set_visible`, `close`, `is_alive`, `state_poll_age`, `warm_up`). A native engine can implement the same callbacks, so `mirror.py` does not need a rewrite.

Current state of the backend switch:
- `SECONDARY_BACKEND_OBS = "obs"` is the only backend constant (`mirror.py:60`). `SECONDARY_BACKEND_LABELS` was removed as dead code.
- `get_secondary_output_backend()` always returns `"obs"` and ignores any saved value (`mirror.py:67-74`).
- `save_secondary_output_backend()` writes `output_backend` into `obs_secondary_settings.json` (`mirror.py:77-93`). This file also holds the OBS websocket password, so it must keep merging, not overwriting.
- `switch_output_backend()` ignores any value other than `"obs"` (`mirror.py:~1912-1919`).
- The built-in window was removed; the comment reads "The built-in (OBS-free) secondary window is disabled for now" (`mirror.py:61`).
- `tests/test_native_display.py` asserts that a legacy `"native"` value resolves to OBS. Any migration must change these tests on purpose.

## 2. Files Affected

| File | Lines (verified) | Role in migration | Change type |
|---|---|---|---|
| `mirror.py` | 1945 | Backend constants, `get_secondary_output_backend`, `save_secondary_output_backend`, `ensure_secondary_controller` (~1607), `switch_output_backend` (~1912), `render_preview` (1430), video preview via `LoopingVideoReader` (799-804) | Medium: add backend selection; keep callback contract |
| `obs_secondary_display.py` | 2905 | Reference behaviour to copy: overlay build (2620-2670), `push_state` (2712), `set_visible` (~2759), projector open/close (2401-2572), factory (2862) | Read-only reference; kept as fallback |
| `main.py` | 4746 | Display config passes `output_backend` (3262-3290); `MirrorDisplayController` construction (3326); preview sizing `get_preview_size_for_bounds` (1363); bounds polling `poll_display_bounds_changes` (4666) | Low-Medium: config wiring and monitor choice |
| `overlay_layout.py` | 1804 | Shared renderers: `fit_overlay_layout` (1027), `render_overlay_image` (1184), `render_bible_columns_overlay` (1418), `render_sectioned_overlay_image`, `render_text_fields_overlay`, `render_scrolling_preview` | High shared-risk: used by Library, Display, preview and OBS. Do not change signatures |
| `video_loop.py` | 264 | `LoopingVideoReader` (43) for video backgrounds | Reuse; native engine needs frame delivery |
| `perf_logging.py` | 160 | `log_timing`, `log_exception` | Reuse |
| `app_paths.py` | 220 | `get_app_data_path` for `obs_secondary_settings.json` | Reuse; do not change |
| `licensing.py` | 1482 | `get_watermark_text` is imported by the OBS module (obs line 32); the native engine must draw the same watermark | Reuse |
| `tests/test_native_display.py` | 95 | Backend-selection regression tests | Rewrite for new contract |
| `tests/test_obs_secondary_display.py` | 1966 | `ObsProjectorMonitorTests` (396+) for hot-plug reopen logic | Keep for OBS fallback; add native equivalents |
| `run_reliability_checks.bat` | — | Release gate that runs the reliability tests | Add native tests to gate |
| `OPERATING_MANUAL.txt` | — | Must be updated with any user-facing change (repository rule) | Documentation |
| `obs_secondary_settings.json` (data folder) | — | Holds `output_backend` and OBS password | Schema addition only; never drop the password |

Not affected: `display_bridge.py`, `data_transfer.py`, `secure_db.py`, `windows_update.py`, `auto_update.py`, `update_signing.py`, `tab_*.py` (apart from using the same display config).

## 3. Classes Affected

| Class | Location | Impact |
|---|---|---|
| `MirrorDisplayController` | `mirror.py:261` | Creates secondary output through `ensure_secondary_controller`; will select backend |
| `ObsSecondaryDisplayController` | `obs_secondary_display.py:1247` | Remains as fallback; reference for overlay state and projector rules |
| `SecondaryStateServer` | `obs_secondary_display.py:884` | Not needed by native engine; still used by OBS path |
| `LoopingVideoReader` | `video_loop.py:43` | Reused for native video backgrounds |
| New: `SecondaryOutput` (protocol) | to be created | Defines the callback set above |
| New: `NativeDisplayEngine` | to be created | Implements `SecondaryOutput` with a fullscreen window |

## 4. Functions Affected

Existing functions to change:
- `get_secondary_output_backend` (`mirror.py:67`): return the saved backend when it is valid; default stays `"obs"` until the switch-over phase.
- `save_secondary_output_backend` (`mirror.py:77`): accept `"native"` once it is supported.
- `switch_output_backend` (`mirror.py:~1912`): remove the OBS-only guard.
- `MirrorDisplayController.ensure_secondary_controller` (`mirror.py:~1607`): choose `create_obs_secondary_mirror_window` or the native factory.
- `main.py` display config builder (`main.py:~3262-3290`): keep `output_backend` and `get_display_config` contract.
- `ObsSecondaryDisplayController.set_visible` (`obs_secondary_display.py:~2759`) and `push_state` (`obs_secondary_display.py:2712`): reference only, no change planned.

Functions to reuse without signature change:
- `overlay_layout.fit_overlay_layout` (1027), `render_overlay_image` (1184), `render_bible_columns_overlay` (1418), `render_scrolling_preview`.
- `main.get_preview_size_for_bounds` (1363): single source for preview size; the native window should use the same bounds logic.

New functions to write:
- Native factory (for example `create_native_secondary_window`) with the same parameters as `create_obs_secondary_mirror_window` (`obs_secondary_display.py:2862-2877`).
- Monitor selection from `get_display_config()["preferred monitor"]` bounds (the same bounds used by `_open_projector_if_needed`, `obs_secondary_display.py:2401`).
- Window placement and fullscreen on the chosen monitor, with hot-plug reposition (mirrors `poll_display_bounds_changes`, `main.py:4666`).

## 5. Design Decisions To Make Before Coding

1. Window toolkit: Tk `Toplevel` (no new dependency) or PyQt6 (listed as an open option in project notes). Tk is the default recommendation because the app is already Tk and the render functions return PIL images. Decision needed from the owner.
2. Frame delivery: keep the current PNG-per-state model (render in PIL, show with `ImageTk.PhotoImage` on a Tk canvas) or stream frames. Start with the current model: it matches the existing renderer contract.
3. Video: reuse `LoopingVideoReader` (imageio + imageio-ffmpeg). Video decode on the Ryzen 3 3200U with 512 MB Vega 3 must be measured before the decision.
4. Watermark: the native engine must draw `get_watermark_text()` from `licensing.py` exactly as OBS does.
5. Settings: decide whether the backend key is a new value (`"native"`) or whether a separate boolean is used. Tests currently treat `"native"` as legacy OBS, so the rule must change in one place.

## 6. Migration Phases

Phase 0 - Decision and spike (no change to release)
- Confirm toolkit (Tk vs PyQt6) and frame model.
- Build a throwaway window that shows one fixed overlay on the projector monitor. Measure CPU/RAM on the target low-spec PC.
- Exit: written decision in this file, measured numbers.

Phase 1 - Interface extraction (behaviour unchanged)
- Define `SecondaryOutput` with the 10 callbacks listed in section 1.
- Wrap the existing OBS factory so `MirrorDisplayController` depends only on the interface.
- Exit: all existing tests pass; OBS output identical.

Phase 2 - Native engine behind a flag (default OBS)
- Implement `NativeDisplayEngine` with `render`, `set_background`, `set_overlay`, `set_content`, `set_visible`, `close`, `is_alive`, `warm_up`.
- Select it only when the saved backend is `"native"`. Default stays OBS.
- Exit: manual test on a dual-monitor setup in the dev workspace.

Phase 3 - Feature parity
- Song text, sectioned overlays, Bible columns, scrolling overlays, backgrounds (image and video), hot backgrounds, watermark, hide/show via `set_visible`.
- Monitor hot-plug reposition.
- Exit: parity checklist in section 7 passes.

Phase 4 - Operator opt-in and documentation
- Add the native choice to the Display tab/settings UI.
- Update `OPERATING_MANUAL.txt` in the same change.
- Exit: user can switch back to OBS without restart issues.

Phase 5 - Default switch and cleanup (only after user approval)
- Make native the default. Keep OBS code for at least one release as fallback.
- Remove OBS only after a full release cycle with no regressions.
- Exit: release gate passes; release only when the user explicitly asks.

## 7. Testing Plan

Automated (run with the project venv):
- `& "C:\PewVista Presenter\.venv\Scripts\python.exe" -m unittest discover -s tests`
- `run_reliability_checks.bat` (release gate).
- New tests (one case each, in existing files):
  - backend resolution: `"obs"`, `"native"`, invalid, missing file;
  - password preserved when saving backend;
  - interface contract: native and OBS factories expose the same callback keys;
  - monitor hot-plug reopens native window on the new monitor (mirror of `ObsProjectorMonitorTests`);
  - close releases the window and video reader (no lingering ffmpeg subprocess, per `video_loop.py` note at line 249).

Manual (dev workspace only; installed copy must not be touched):
- Single monitor, dual monitor, unplug/replug projector, DPI scaling 100% and 125%.
- Song: text fit at projector size; section changes; scroll overlay.
- Bible: two-column layout; long verses.
- Video background: loop without stutter; no frame jumps (see commit `7782ffb` "Fix secondary screen video jumping").
- Watermark visible.
- Hide/show from the "Activate Secondary Screen" checkbox (`mirror_controller.enabled_var`, `mirror.py:300-301`, `mirror.py:882`).
- CPU and memory on the low-spec PC with the installed PewVista running at the same time.

Parity checklist owner: user acceptance test on the real projector before Phase 5.

## 8. Risks

| Risk | Level | Mitigation |
|---|---|---|
| Low-end GPU (Vega 3, 512 MB) cannot handle full-screen video plus overlays | High | Phase 0 measurement; keep OBS fallback |
| `overlay_layout.py` signature or output change breaks Library, Display and OBS | High | Do not change shared renderers; add tests before Phase 2 |
| Native window placement differs by Windows DPI or monitor order | High | Use the same bounds source as `get_preview_size_for_bounds` (`main.py:1363`); test with DPI scaling |
| Two PewVista instances (installed and dev) fight for GPU/CPU or the same ports | Medium | Native engine uses no OBS port; still never touch installed copy's data or processes |
| Settings file loss drops OBS password | High | Keep the merge logic in `save_secondary_output_backend` |
| Watermark missing from native output (licence requirement) | High | Reuse `get_watermark_text()` and test it |
| Projector window falls behind other windows or loses focus | Medium | Use topmost/fullscreen behaviour tested on the real projector |
| Video thread leaks ffmpeg processes on close | Medium | Reuse `LoopingVideoReader` close logic; add a close test |
| Unresolved note: "the SEB secondary screen doesn't have an output screen yet" (user note, meaning not mapped to code) | Open | Confirm with the user what SEB refers to before Phase 2 |
| Feature gap: no native engine exists in the current source | Certain | The plan starts from the callback contract, not from existing code |

## 9. Rollback Strategy

- Backend switch: keep `obs` selectable at all times. Rolling back means saving `output_backend = "obs"` in `obs_secondary_settings.json` (merge-safe via `save_secondary_output_backend`). No code change is needed for the operator.
- Code rollback: the native engine is added behind the backend choice, so `git revert` of the native commits restores the current OBS-only behaviour. Phase 1 (interface extraction) must be a separate commit that can also be reverted.
- Release rollback: never publish a native build without the user's explicit instruction. If a release is published and fails, the previous release stays available on GitHub Releases; the release asset rule (exactly four uploaded files, six total with source archives) still applies.
- Data safety: `obs_secondary_settings.json` and anything under `Data\` are never removed by the migration. Updates keep the protected roots from `windows_update.py:25`.
- Isolation: the dev migration must never read, stop, or reconfigure the installed copy's OBS (port 4455, `%LOCALAPPDATA%\PewVista\...`) or data (`C:\ProgramData\The Light Ministries`).

## 10. Open Questions for the Owner

1. Tk or PyQt6 for the native window?
2. Keep OBS as a permanent fallback, or remove it after one release?
3. Is the "SEB secondary screen" output a separate target that must also be covered?
4. Acceptable minimum frame rate and CPU use on the target PC?

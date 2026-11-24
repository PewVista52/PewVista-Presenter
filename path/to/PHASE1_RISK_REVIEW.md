# PHASE1_RISK_REVIEW.md

Status: Review only. No code has been written. Probabilities and impacts are judgement-based estimates, not measurements.

Reviewed against:
- ARCHITECTURE_MASTER.md
- NATIVE_RENDER_ENGINE_V2.md
- IMPLEMENTATION_ROADMAP_NATIVE_V2.md (Phase 1, section 2)
- PHASE1_PROTOTYPE_SPEC.md (the stricter Phase 1 definition used here)
- Source checks: main.py (DPI setup, display bounds, close path), obs_secondary_display.py (`_select_monitor_index` at line 2365, `_open_projector_if_needed` around line 2401), mirror.py (backend functions around lines 60–77 and 1910)

## Scale and ranks

| Rank | Meaning |
|---|---|
| Critical | Could harm the installed copy, the OBS fallback, or user data. Must be closed before any spike runs. |
| High | Likely to block the Phase 1 exit gate or cause visible failure on the target PC. |
| Medium | Plausible; needs a specific check or mitigation during Phase 1. |
| Low | Unlikely or cosmetic; track only. |

Probability: Low / Medium / High. Impact: Low / Medium / High.

---

## 1. Assumptions in Phase 1

### A-01 Tk `Toplevel` can be placed on a chosen secondary monitor with correct bounds
- Description: The design assumes that a Tk window moved with `geometry()` lands exactly on the monitor's bounds. Tk's coordinate space depends on the process DPI awareness and on the window manager.
- Probability: Medium. Impact: High.
- Mitigation: Spike test S1 and S2 on 100% and 125% scaling, comparing the window's reported bounds with `GetMonitorInfoW` output. Stop Phase 1 if the offset is not zero.
- Rank: **High**

### A-02 `display_bounds` from main.py is current and in the same units as Tk geometry
- Description: The spec reuses the bounds that `main.py` and `obs_secondary_display.py` already compute. Those bounds come from `GetMonitorInfoW` (main.py around lines 1259–1351). The units are assumed to be physical pixels, which only holds if the process is per-monitor DPI aware.
- Probability: Medium. Impact: High.
- Mitigation: Do not reuse the bounds without a units check. Log the raw bounds and Tk's `winfo_rootx`/`winfo_width` in the spike.
- Rank: **High**

### A-03 A 720p static background and lyrics stay legible at 3 m
- Description: The spec assumes the chosen font and size are readable from the back of the church. Nothing in the repo measures this.
- Probability: Medium. Impact: Medium.
- Mitigation: Use the existing lyric font settings. Judge S3 with a real screen on the target PC. Do not assume a size.
- Rank: **Medium**

### A-04 Lyrics may reuse `overlay_layout.render_overlay_image` without change
- Description: The spec says Phase 1 "may call" `render_overlay_image` (around line 1184) for lyrics if it does not need changes. That function is shared by the OBS path. Its layout rules are not written for a fixed 720p canvas in a native window.
- Probability: Medium. Impact: Medium.
- Mitigation: Decide before coding. Either call it read-only with a 1280×720 target and confirm the output, or draw lyrics with Tk/Pillow directly. Do not edit `overlay_layout.py` in Phase 1.
- Rank: **Medium**

### A-05 OBS will not be needed while the spike runs
- Description: The spike is meant to run next to a live OBS on the same PC. The assumption that it never needs OBS is only true if no shared module is imported.
- Probability: Low. Impact: Medium.
- Mitigation: The spike and `native_display_engine.py` import only `tkinter` and Pillow. No import of `obs_secondary_display`, `mirror`, or `licensing`.
- Rank: **Low**

---

## 2. Hidden dependencies

### H-01 Importing `obs_secondary_display` pulls in OBS, licensing and other side effects
- Description: `obs_secondary_display.py` imports `licensing.get_watermark_text` (line 32) and other modules. Importing it to reuse `get_display_config` (lines 1262 and 1280) would run module-level code and bring those dependencies into the spike.
- Probability: High if the import is used. Impact: Medium.
- Mitigation: Read the bounds through a small helper or pass them in as arguments. Do not import `obs_secondary_display` from the engine.
- Rank: **Medium**

### H-02 The callback contract used by `mirror.py`
- Description: `mirror.py` calls `render`, `set_background`, `set_overlay`, `set_content`, `set_hot_backgrounds`, `set_visible`, `close`, `is_alive`, `state_poll_age`, and `warm_up` (NATIVE_DISPLAY_MIGRATION.md section 1). The spec implements a subset. If `mirror.py` calls a method the engine lacks, the spike fails at runtime, not at import.
- Probability: Medium. Impact: Medium.
- Mitigation: Add a test that checks each contract method exists and returns the expected type. Keep the spike out of `mirror.py` until Phase 6.
- Rank: **Medium**

### H-03 Pillow and Tk image support
- Description: Loading and resizing a background needs Pillow, and showing it needs Tk `PhotoImage`. Tk PNG support, the Pillow version in `.venv`, and `ImageTk` availability are all assumed.
- Probability: Low. Impact: Medium.
- Mitigation: Confirm `ImageTk` import and PNG and JPEG loading inside `.venv` before coding. This is a five-minute check.
- Rank: **Low**

### H-04 The DPI awareness call runs only inside `build_ui`
- Description: `main.py` (around lines 1276–1292) calls `SetProcessDpiAwareness(2)` inside `build_ui()`, before `tk.Tk()`. A standalone spike that does not run this code is DPI-unaware, which changes all coordinates.
- Probability: High for a standalone spike. Impact: High.
- Mitigation: The spike must set the same awareness before creating any Tk root, and log which mode is active. Do not rely on `main.py` running first.
- Rank: **High**

---

## 3. Likely failure points

### F-01 Tk called from a worker thread
- Description: Tkinter is not thread-safe. Creating `PhotoImage`, touching widgets, or calling `geometry()` from the worker can crash or hang. The spec's rule 4 (background kept as a Tk image) and rule 1 (one worker) make this easy to get wrong.
- Probability: Medium. Impact: High.
- Mitigation: Worker does only Pillow decode and resize and places results in the slot. All `PhotoImage` creation and widget calls go through the Tk thread, using `after` polling or a single UI-thread queue.
- Rank: **High**

### F-02 Close blocks the app during exit
- Description: `handle_app_close` (main.py around line 4713) waits on the engine's `close()`. If the worker is stuck decoding a large image, close can block the whole app. Spec S7 covers reopening, not a blocked close.
- Probability: Medium. Impact: High.
- Mitigation: `close()` joins the worker with a timeout (1 s, as in the V2 design) and then abandons it, marking it dead. Test close during a load.
- Rank: **High**

### F-03 Monitor disappears while the window is open
- Description: If the target monitor is unplugged or rearranged, the window can be placed off-screen or stay hidden. The poll that detects bounds changes runs only every 2 s (main.py around line 4666).
- Probability: Low. Impact: Medium.
- Mitigation: On bounds change, re-place the window from the new bounds. If the chosen monitor is missing, fall back to the primary monitor and log it.
- Rank: **Medium**

### F-04 Window steals focus or appears in the taskbar
- Description: A `Toplevel` on the presentation screen can take keyboard focus from the operator's control window, or show a taskbar entry the operator can click.
- Probability: Medium. Impact: Medium.
- Mitigation: Set the window to not accept focus where Tk allows it, skip the taskbar entry, and test with the operator window active. Record the result.
- Rank: **Medium**

### F-05 Background file missing, corrupt or very large
- Description: Backgrounds come from user-chosen paths (branding settings, `branding.json`). A missing file, unsupported format, or huge image can fail the load.
- Probability: Medium. Impact: Low.
- Mitigation: Catch load errors, keep the last good background, and log the path. Enforce a maximum decode size before opening the file.
- Rank: **Low**

### F-06 Font missing or different on the target PC
- Description: Lyric text depends on a font. A missing font falls back to a metric-different default, which can overflow the 720p box.
- Probability: Medium. Impact: Medium.
- Mitigation: Use the font names the app already uses. Test text wrap at 720p. Show a warning in the log if the font is not found.
- Rank: **Medium**

---

## 4. Places Phase 1 could accidentally hurt OBS

### O-01 The spike connects to an OBS WebSocket port or reads installed-copy data
- Description: The developer workspace uses port 4456 and `Data\`. The installed copy uses port 4455 and `C:\ProgramData\The Light Ministries`. A spike that imports the OBS client, or reads the shared data folder, could connect to the wrong instance or change its settings.
- Probability: Low. Impact: High. Violates the isolation rule in the project instructions.
- Mitigation: The engine and spike import only `tkinter` and Pillow. Add a grep check to the Phase 1 exit gate: no `obsws`, no port 4455, no `ProgramData` reference in the new files.
- Rank: **Critical**

### O-02 The spike window confuses OBS projector detection
- Description: `_has_visible_projector_windows` (in `obs_secondary_display.py`, near line 2420) decides whether a projector window is already open. If it matches windows by title or class, a spike window with a similar name could make OBS think its projector exists, or close it. This is unverified: I have not read that function's matching logic.
- Probability: Low. Impact: Medium.
- Mitigation: Read `_has_visible_projector_windows` before coding. Use a unique window title and class (for example `PewVistaNativeSpike`). Test with OBS projector open.
- Rank: **Medium**

### O-03 Spike writes shared OBS settings
- Description: `save_secondary_output_backend` (`mirror.py` line 77) writes `obs_secondary_settings.json`, which also holds the OBS WebSocket password. A spike that saves settings with a partial dict can erase the password.
- Probability: Low. Impact: High.
- Mitigation: The spike and engine must never write any settings file. Phase 1 must not call the backend save functions.
- Rank: **Medium**

### O-04 CPU and GPU contention with OBS during tests
- Description: The PC has a Ryzen 3 3200U (4 cores) and Vega 3 with 512 MB VRAM. Two OBS instances can run at once. A spike running a busy loop or a large Tk redraw can cause OBS to drop frames and make the CPU measurements unreliable.
- Probability: Medium. Impact: Medium.
- Mitigation: Run CPU tests with the installed copy closed, or record both processes separately. Use idle-loop limits (S8) and check the OBS side when testing.
- Rank: **Medium**

### O-05 Phase 1 edits `mirror.py` and changes the default backend
- Description: The spec keeps `mirror.py` unchanged, but a careless edit to the backend functions (lines 60–77, 1910) could change which backend is default. `tests/test_native_display.py:25` already asserts that `"native"` resolves to OBS.
- Probability: Low. Impact: High.
- Mitigation: Phase 1 adds new files only. The exit gate runs `run_reliability_checks.bat` and checks `git status` for tracked edits.
- Rank: **Medium**

---

## 5. Threading risks

### T-01 Race on the latest-wins slot
- Description: The worker reads the slot while the Tk thread writes it. Without one lock, a half-written background or content can be drawn.
- Probability: Medium. Impact: Medium.
- Mitigation: One `threading.Lock` around slot read and write. Store immutable values (tuples, frozen objects). Unit-test the slot without a window.
- Rank: **Medium**

### T-02 Thread leak across close and reopen
- Description: Each close and reopen can leave the worker alive if `close()` does not join or the worker never sees its stop flag.
- Probability: Medium. Impact: Medium.
- Mitigation: Spec S6 and S7 (thread count across 100 changes and 20 reopens). Use one worker that is created once and stopped by an event.
- Rank: **Medium**

### T-03 Decode on the UI thread
- Description: Spec rule 3 says the UI thread does no decoding. If a developer adds a convenience call, a large image blocks the Tk loop and makes `set_background` exceed 50 ms (S5).
- Probability: Medium. Impact: Medium.
- Mitigation: The engine's public calls only enqueue. A test measures the call time with a large image.
- Rank: **Medium**

### T-04 GIL contention between decode and the Tk loop
- Description: Pillow resize releases the GIL for part of its work, but Python code around it does not. Tk responsiveness can dip during a load.
- Probability: Low. Impact: Low.
- Mitigation: Load once per change, not per frame. Measure the Tk event latency during a load.
- Rank: **Low**

---

## 6. Memory risks

### M-01 Repeated PhotoImage creation without release
- Description: Each new `PhotoImage` is kept by Tk until released. If the engine creates one per content change and keeps references, memory grows.
- Probability: Medium. Impact: Medium.
- Mitigation: Keep exactly one current `PhotoImage` and delete the previous one after the new one is shown. Spec S9 checks working set after 100 changes.
- Rank: **Medium**

### M-02 Large source image decodes to a big in-memory buffer
- Description: A 6000×4000 photo decoded as RGBA is about 96 MB before resize. Keeping both the source and the resized copy doubles this.
- Probability: Medium. Impact: Medium.
- Mitigation: Use `Image.draft` or `thumbnail` before full decode when possible. Drop the source after resize. Reject files above a set size and log the path.
- Rank: **Medium**

### M-03 Working-set target is not checked against the Python and Tk baseline
- Description: The 250 MB target (S9) has not been measured against an empty Tk process on this PC. The baseline could already be most of the budget.
- Probability: Low. Impact: Medium.
- Mitigation: Record the baseline before loading any image. If the baseline alone is near the target, revise the target with a measured value.
- Rank: **Low**

---

## 7. DPI scaling risks

### D-01 Window coordinates are virtualized in a DPI-unaware process
- Description: If the spike process is not per-monitor aware, Windows scales its coordinates at 125%. The window lands in the wrong place or at the wrong size. This is the main cause of S1 and S2 failure. See H-04.
- Probability: High if not handled. Impact: High.
- Mitigation: Set DPI awareness before creating Tk. Log `GetDpiForWindow` and the Tk scaling value. Test at 100% and 125%.
- Rank: **High**

### D-02 Mixed pixel and logical units between modules
- Description: `printer.py` (around line 1166) uses `winfo_fpixels("1i")` for print DPI. `main.py` uses physical bounds. Reusing values across modules without checking units can offset the window.
- Probability: Medium. Impact: High.
- Mitigation: The engine uses one unit (physical pixels) and converts at the boundary only. Do not share values with `printer.py`.
- Rank: **High**

### D-03 Tk font scaling differs at 125%
- Description: Tk scales fonts by its own factor. Text sizes can look different from the OBS projector output, and wrap points move.
- Probability: Medium. Impact: Medium.
- Mitigation: Compare the wrap at 100% and 125% with the same text. Accept small differences only if the operator approves them.
- Rank: **Medium**

### D-04 Fixed 1280×720 window on a scaled monitor
- Description: If the window is sized in logical pixels in an unaware process, it becomes 1600×900 physical at 125%, which may not fit the screen.
- Probability: Medium. Impact: Medium.
- Mitigation: Covered by D-01 mitigation. S3 checks the window fits the monitor.
- Rank: **Medium**

---

## 8. Monitor detection risks

### MD-01 OBS monitor index is not the Windows monitor index
- Description: `_select_monitor_index` (obs_secondary_display.py line 2365) matches OBS monitors by bounds first, then by saved index, then falls back to the lowest valid index (or 0). OBS indices and Windows enumeration order can differ. The native spike has no OBS index, so it must choose by bounds only.
- Probability: Medium. Impact: High.
- Mitigation: The engine takes bounds from the caller and never uses an index. If bounds match no monitor, it refuses to open on the primary monitor and logs an error. Do not fall back to index 0 silently.
- Rank: **High**

### MD-02 Primary monitor opened by mistake
- Description: If the fallback picks the primary monitor, the lyrics appear on the operator's screen during a service.
- Probability: Medium. Impact: High.
- Mitigation: MD-01 mitigation. Add a test that bounds matching no monitor produce no window.
- Rank: **High**

### MD-03 Stale bounds for up to 2 s after a change
- Description: The bounds poll runs every 2 s (main.py around line 4666). A monitor change can leave the window placed for a previous layout for up to 2 s.
- Probability: Low. Impact: Low.
- Mitigation: Accept for Phase 1. Note it as a known limit.
- Rank: **Low**

### MD-04 Single monitor installs
- Description: With one monitor, the only candidate is the primary. The spike must not place a window over the operator screen by default.
- Probability: Low. Impact: Medium.
- Mitigation: Phase 1 needs a second monitor for S1 and S2. On a single-monitor PC, the spike refuses to open unless the user forces it.
- Rank: **Low**

---

## 9. Ranked summary

| Rank | ID | Risk | Probability | Impact |
|---|---|---|---|---|
| Critical | O-01 | Spike touches OBS port or installed-copy data | Low | High |
| High | A-01 | Tk window placement off by DPI or WM offset | Medium | High |
| High | A-02 | `display_bounds` units or staleness | Medium | High |
| High | H-04 | DPI awareness not set in standalone spike | High | High |
| High | F-01 | Tk called from worker thread | Medium | High |
| High | F-02 | Close blocks app exit | Medium | High |
| High | D-01 | Coordinates virtualized in unaware process | High | High |
| High | D-02 | Mixed pixel and logical units | Medium | High |
| High | MD-01 | OBS index mismatch or index-0 fallback | Medium | High |
| High | MD-02 | Lyrics shown on operator's primary screen | Medium | High |
| Medium | H-01 | Importing OBS module pulls in side effects | High | Medium |
| Medium | H-02 | Callback contract mismatch | Medium | Medium |
| Medium | A-04 | Reuse of `overlay_layout` not decided | Medium | Medium |
| Medium | A-03 | Legibility at 3 m | Medium | Medium |
| Medium | F-03 | Monitor removed while open | Low | Medium |
| Medium | F-04 | Focus steal or taskbar entry | Medium | Medium |
| Medium | F-06 | Missing font on target PC | Medium | Medium |
| Medium | O-02 | Projector detection confused by spike window | Low | Medium |
| Medium | O-03 | Spike writes shared settings and loses password | Low | High |
| Medium | O-04 | CPU and GPU contention with OBS | Medium | Medium |
| Medium | O-05 | `mirror.py` edit changes default backend | Low | High |
| Medium | T-01 | Race on latest-wins slot | Medium | Medium |
| Medium | T-02 | Thread leak across reopen | Medium | Medium |
| Medium | T-03 | Decode on UI thread | Medium | Medium |
| Medium | M-01 | PhotoImage not released | Medium | Medium |
| Medium | M-02 | Large source image memory peak | Medium | Medium |
| Medium | D-03 | Tk font scaling differs at 125% | Medium | Medium |
| Medium | D-04 | Fixed size on scaled monitor | Medium | Medium |
| Low | A-05 | Spike needs OBS | Low | Medium |
| Low | H-03 | Pillow or `ImageTk` unavailable | Low | Medium |
| Low | F-05 | Background file missing or corrupt | Medium | Low |
| Low | T-04 | GIL contention during load | Low | Low |
| Low | M-03 | Baseline memory unknown | Low | Medium |
| Low | MD-03 | Stale bounds for 2 s | Low | Low |
| Low | MD-04 | Single-monitor install | Low | Medium |

Count: 35 risks in total: 1 Critical, 9 High, 18 Medium, 7 Low (A 5, H 4, F 6, O 5, T 4, M 3, D 4, MD 4).

---

## 10. Pre-coding checks (must pass before any code is written)

1. Read `_has_visible_projector_windows` and confirm its matching rule (O-02).
2. Confirm `ImageTk` and PNG and JPEG loading in `.venv` (H-03).
3. Decide whether lyrics use `render_overlay_image` read-only or Tk/Pillow directly (A-04).
4. Decide the Tk versus PyQt6 question. The spec assumes Tk; PyQt6 licence is unresolved (spec section 9).
5. Confirm the DPI mode the spike will set before creating Tk (H-04, D-01).
6. Confirm the engine will import only `tkinter` and Pillow (O-01, H-01).

## 11. Unresolved items that affect this review

- Frame rate: 30 fps in NATIVE_RENDER_FAILURE_ANALYSIS.md versus 25 fps (fallback 15) in IMPLEMENTATION_ROADMAP_NATIVE_V2.md. Not a Phase 1 risk because Phase 1 has no video. Must be decided before Phase 3.
- "SEB secondary screen" note: no mapped code found. Must be explained before Phase 6.
- Whether OBS remains a permanent fallback: recommended yes, not yet confirmed.
- `tests/test_native_display.py` misleading name: rename needs approval first.
- A monitor-related grep over `*.py` timed out in this review, so the DPI and monitor findings rely on targeted reads of `main.py`, `obs_secondary_display.py`, and `printer.py`, not a full scan.
- All probabilities and impacts are judgement-based. No measurements exist yet. Phase 1 measurements (S1–S10) will replace them.

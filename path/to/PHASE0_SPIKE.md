# PHASE 0 SPIKE: Native Window Control Proof

Status: Proposal. No code written. Nothing built or tested.
Depends on: PHASE1_PROTOTYPE_SPEC.md, PHASE1_RISK_REVIEW.md, IMPLEMENTATION_ROADMAP_NATIVE_V2.md

## 1. Answer: Is Phase 1 too large?

Yes, as a single step. Phase 1 combines several unproven things into one gate:

- A new engine module and its public surface.
- A lyrics raster path, which touches the shared renderer (`overlay_layout.py`) or a new Tk/Pillow path (open item A-04).
- Slot logic for changes, show and hide, and a monitor-change path.
- Ten success criteria (S1 to S10), including thread counts over 100 changes and 20 reopens.

If any of the basic facts fail (DPI, monitor placement, Tk threading, close behaviour), Phase 1 would fail for reasons that are hard to separate. Phase 0 removes everything except one window and one image, so those basic facts are tested first.

## 2. Goal

Prove that a native window can be created, placed, moved, and closed reliably on the target PC, with no effect on OBS or on the installed copy.

## 3. Scope

In scope, only these four operations:

1. **Load** one image file from disk.
2. **Display** it full-screen-sized (1280x720 canvas) in one window.
3. **Move** the window between two positions on one chosen monitor (and back).
4. **Close** the window and exit cleanly.

Out of scope (hard exclusions):

- No OBS integration. No OBS WebSocket. No ports 4455 or 4456.
- No `mirror.py`, no `obs_secondary_display.py`, no `main.py` changes.
- No overlays, lyrics, or text rendering.
- No video, no GIF, no audio.
- No monitor-change polling. The monitor is chosen once at start.
- No settings or data file reads or writes. Nothing under `Data\` and nothing under `C:\ProgramData\The Light Ministries`.

## 4. Required files

| File | Change | Notes |
|---|---|---|
| `native_spike.py` (proposed name) | New, throwaway | Lives in the dev workspace root or a `spike\` folder. Not imported by the app. Not packaged. Not added to `publish_github_release.ps1` or any build script. |
| One test image (existing, read only) | None | Use a 1920x1080 JPEG or PNG from the existing bundled assets. Do not add new assets. |

No existing file is modified. No requirements change. The spike uses only the standard library and the Tk already bundled with the project's Python (`.venv`).

If Tk is unavailable or unusable for this (see open item 2 below), the spike may be repeated with PyQt6 as a second, separate spike. The two must not be mixed in one script.

## 5. Required classes and functions (proposed names)

One class and four operation functions. Nothing else.

- `SpikeWindow` (class): owns the Tk root, the Toplevel or root window, and the canvas. Methods: `show(image_path, monitor_bounds)`, `move_to(x, y)`, `close()`.
- `set_dpi_awareness()`: calls `SetProcessDpiAwareness(2)` and falls back to `SetProcessDPIAware()`, as `main.py` does at about lines 1276–1292. **Must run before the Tk root is created.** This matches risk H-04 and D-01 in PHASE1_RISK_REVIEW.md.
- `pick_monitor(index)`: reads monitor bounds with `EnumDisplayMonitors` / `GetMonitorInfoW` (same approach as `main.py` about 1259–1351). It returns logical bounds and an explicit "primary or not" flag. It never silently falls back to index 0 (risk MD-02).
- `load_image(path)`: opens with Pillow, resizes once to 1280x720, and returns a `PhotoImage`. Done once, not per frame.
- `main()`: runs the scripted sequence: open, show, wait 2 s, move, wait 2 s, move back, close.

No threads are created by the spike. All Tk calls run on the main thread (risk F-01).

## 6. Success criteria

All must pass on the target PC. Results are recorded in a short log, not a new document.

| ID | Criterion | Pass condition |
|---|---|---|
| P0-1 | DPI correct | At 100% and 125% Windows scaling, the window is 1280x720 logical pixels and the image is not blurred or offset. |
| P0-2 | Monitor placement | The window opens on the chosen monitor, not the primary one, when a non-primary monitor is selected. |
| P0-3 | Image loads | The image displays on first open with no exception. |
| P0-4 | Move | Two moves (to position A, then back to B) land within 2 px of the target. |
| P0-5 | Close | The window closes and the process exits with code 0 within 1 s. No hung process. |
| P0-6 | Repeat open and close | 20 open and close cycles in one process. The thread count is the same at the end as at the start. Working set does not grow by more than 20 MB. |
| P0-7 | No OBS impact | Before and after the run, OBS WebSocket ports 4455 and 4456 are unchanged and no OBS process is started or stopped. |
| P0-8 | No data impact | No file is created or changed under `Data\` or `C:\ProgramData\The Light Ministries`. `git status` shows only the spike file as new. |

Pass for Phase 0: all eight criteria. A failure on P0-1 or P0-2 means the Phase 1 design must change before any engine code is written.

## 7. CPU target

- Idle CPU under 2% averaged over 60 s after the window is shown (proposal).
- Measured with Task Manager or `Get-Process` CPU delta. Not inferred.

## 8. RAM target

- Working set under 150 MB with the 1920x1080 source image loaded (proposal).
- Measured after the first `show()`, and again after 20 cycles (P0-6).

These numbers are targets to measure, not measured values. Phase 1 (S8, S9) uses larger budgets.

## 9. Rollback

- Delete `native_spike.py` (and the `spike\` folder if created).
- `git status` must show no modified tracked files.
- No cleanup of OBS or the installed copy is needed, because the spike never touches them (P0-7).

## 10. Open items (need an answer before Phase 0 runs)

1. **Target monitor.** Which monitor is the projector on the target PC, and is it primary?
2. **Tk or PyQt6.** Phase 0 uses Tk (no new dependency). PyQt6 licensing is still unresolved. Confirm Tk is acceptable for the spike.
3. **"SEB secondary screen" note.** No matching code was found. Its meaning is needed before it can be ruled in or out.
4. **Test image.** Which existing bundled image to use for P0-3 and the RAM target.

## 11. Exit gate

- All P0 criteria pass, or the failure is written down with a proposed change to PHASE1_PROTOTYPE_SPEC.md.
- The spike script is deleted (rollback, section 9).
- The user approves moving to Phase 1 (see IMPLEMENTATION_ROADMAP_NATIVE_V2.md section 2).

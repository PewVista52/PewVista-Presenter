# PHASE 0 FINAL SPEC: Native Window Spike

Status: definitive specification. Supersedes PHASE0_SPIKE.md, PHASE0_MINIMUM_EXPERIMENT.md, PHASE0_IMPLEMENTATION_CHECKLIST.md, and PHASE1_RISK_REVIEW.md (Phase 0 sections). Once this file is approved, those four files are read-only.

Goal: prove that one native window can open on a chosen monitor, show one image, move to the projector monitor, refresh its image 20 times, and close cleanly. No OBS, no `mirror.py`, no overlays, no video, no audio, no threads.

All CPU, RAM, and timing values in this spec are proposals to be measured. They are not agreed limits until Phase 0 measurements exist.

---

## 1. Decisions (resolve every conflict in the source documents)

| # | Topic | Decision |
|---|---|---|
| D1 | Spike file location | `%TEMP%\pewvista_spike\pewvista_spike.py`. Outside the repository. Nothing is added to the repository. |
| D2 | GUI toolkit | Tkinter only. PyQt6 is out of scope for Phase 0 (licence unresolved). A switch needs a new spec. |
| D3 | Sequence | One order only: open → show → hold 2 s → move to projector → hold 10 s → refresh ×20 → move back to primary → close. |
| D4 | Refresh | Included as a required step (source documents disagreed). |
| D5 | 20-cycle leak test | In Phase 0. It is the refresh step (D4). Measured as P0-6. |
| D6 | PhotoImage count | At most one live `PhotoImage` at any moment. Refresh swaps by releasing the old one before creating the new one. (Resolves "one PhotoImage" versus "swap".) |
| D7 | Monitor selection | Explicit target bounds on the command line (`--target x,y,w,h`). No index. No fallback. Single-monitor PCs need `--allow-single-monitor`. |
| D8 | Opening monitor | The window is opened on the primary monitor by explicit flag (`--start-primary`), for test only, with nobody watching the projector. It is not a fallback. |
| D9 | Run matrix | R1: projector at 100%. R2: projector at 125%. R3: primary at 100%. Negative-origin layout: run R4 only if the PC has a monitor left of primary; otherwise record "not present". |
| D10 | Timing | Idle CPU sampled during the 10 s hold in step 6. |
| D11 | Working-set limit | 150 MB (proposal). If the empty-Tk baseline (step 2) is above 100 MB, the limit is revised with the measured value, recorded at gate G5. |
| D12 | Settings | The spike never reads or writes `Data\`, `obs_secondary_settings.json`, or any settings file. |

---

## 2. Pre-run gates (must be answered before step 1; no code runs until all pass)

| Gate | Question | Owner answer needed |
|---|---|---|
| G1 | Which monitor is the projector (bounds in physical pixels) and is it primary? | User, on the target PC |
| G2 | Approve Tkinter-only for Phase 0 (D2). | User |
| G3 | Test image: which bundled file, at least 1920×1080, read only? | User |
| G4 | Confirm `_has_visible_projector_windows` matching rule (risk O-02) and that the spike title `PewVistaNativeSpike` cannot match it. | Agent reads code, user confirms |
| G5 | Empty-Tk baseline working set recorded (risk M-03) and the limit in D11 confirmed or revised. | Agent measures, user approves |

The "SEB secondary screen" note is not a Phase 0 gate. It must be explained before Phase 6.

---

## 3. Required files

| File | Status | Rule |
|---|---|---|
| `%TEMP%\pewvista_spike\pewvista_spike.py` | New, throwaway | Only file created. Deleted at step 12. |
| `%TEMP%\pewvista_spike\samples\` | New | Holds CSV or log output from the PowerShell sampler. |
| Test image (G3) | Read only | Not copied, not modified. |
| Any tracked repository file | Not touched | Verified by `git status` (step 9). |

Imports allowed in the spike: `tkinter`, `PIL` (`Image`, `ImageTk`), `ctypes`, `argparse`, `time`, `os`, `sys`, `logging`.

Forbidden in the spike: `obs_secondary_display`, `mirror`, `overlay_layout`, `video_loop`, `printer`, `main`, `obsws`, `threading`, `multiprocessing`, `asyncio`, anything that reads `ProgramData` or port 4455/4456.

---

## 4. Required classes and functions

| Name | Responsibility |
|---|---|
| `set_dpi_awareness()` | Sets per-monitor DPI awareness before `tk.Tk()`. Falls back to system-aware. Logs which mode was set. |
| `enumerate_monitors()` | Windows monitor list in physical pixels: bounds, primary flag, enumeration index. Logs all. |
| `pick_monitor(bounds, monitors, allow_single)` | Returns the monitor whose bounds equal the target. Exits with error if none match. Refuses a single monitor unless `allow_single`. Never uses index 0. |
| `load_image(path)` | Opens with Pillow, resizes once to 1280×720, drops the source. Returns the resized image. Logs sizes and load time. Missing or corrupt file: clear error, exit. |
| `SpikeWindow` | `show(image)`, `move_to(bounds)`, `refresh(image)`, `close()`. Holds at most one `PhotoImage`. |
| `main()` | Parses args, runs the sequence in section 6. |

One thread only: the main thread. No `threading` module.

---

## 5. Required launch arguments

- `--target x,y,w,h`: projector bounds in physical pixels (from G1).
- `--image <path>`: test image (from G3).
- `--start-primary`: open on primary for the test (D8).
- `--allow-single-monitor`: allowed only on one-monitor PCs (D7).

---

## 6. Sequence (single order)

1. Open on primary (`--start-primary`) at 1280×720 physical. Show the image.
2. Log the empty-Tk baseline working set and the baseline RAM before the image is loaded (G5 input).
3. Hold 2 s.
4. Move to `--target` bounds (projector). Log the final geometry after `update()`.
5. Hold 10 s. Sample CPU, working set, and thread count from the PowerShell sampler during this hold (D10).
6. Refresh loop ×20: swap to the second pre-resized image, wait 500 ms, swap back. Each swap releases the old `PhotoImage` before creating the new one (D6). Time each swap.
7. Move back to primary.
8. Close: destroy the window, release the `PhotoImage`, exit.

Only step 4 needs the projector. Steps 1–3 and 7–8 run on primary.

---

## 7. Success criteria (one pass condition each)

| ID | Criterion | Pass condition |
|---|---|---|
| P0-1 | Open on target | After step 4, window geometry is 1280×720 physical and its origin is within 2 px of `--target`. |
| P0-2 | Image visible | Image shown is not blank. Operator confirms on the projector (R1–R3). |
| P0-3 | Move | Move to projector and back lands within 2 px of the requested bounds. |
| P0-4 | Refresh | All 20 swaps complete with no exception. At most one live `PhotoImage` at any time. |
| P0-5 | Close | Process exits within 2 s after step 8, with no leftover window. |
| P0-6 | Leak | Thread count is unchanged from step 2 to step 8. Working-set growth over the 20 swaps is under 20 MB. |
| P0-7 | Targets | Idle CPU under 2% over the 10 s hold. Working set at or below the D11 limit. Median swap under 50 ms. Worst swap under 100 ms. |
| P0-8 | Isolation | Static check finds none of the forbidden strings in section 3. `git status` shows no tracked change. Installed copy and ports 4455/4456 unchanged (listed, not connected). |

Targets in P0-7 are proposals. A miss is recorded as a measured value and triggers the repeat rule in section 9. It does not silently change the target.

---

## 8. Run matrix

| Run | Projector scale | Monitor | Required |
|---|---|---|---|
| R1 | 100% | Projector | Yes |
| R2 | 125% | Projector | Yes |
| R3 | 100% | Primary | Yes |
| R4 | Any | Monitor left of primary (negative origin) | Only if present on PC |

Each run records: Windows scale, monitor list, geometry at steps 1 and 4, all swap times, CPU, working set, thread count, and operator notes.

Before R2, record the Windows scaling change and restore it after the run. Do not leave the PC at 125% after testing.

---

## 9. Exit gate (step 14)

- **Go**: P0-1 to P0-8 pass in R1, R2, and R3 (and R4 if present).
- **Repeat**: one or more of P0-2 to P0-7 misses once. Fix within the spike only and rerun the failed run. A second miss on the same criterion means stop.
- **Stop**: P0-8 fails, any run touches the installed copy or ports, or a criterion misses twice. Go to rollback.

Go does not approve Phase 1. Phase 1 needs a separate approval after the measurements are reviewed.

---

## 10. Test and checks

- Run the existing suite unchanged: `& "C:\PewVista Presenter\.venv\Scripts\python.exe" -m unittest discover -s tests`. It must pass as it did before the spike. (No tracked file was changed, so this confirms the baseline.)
- Static check on the spike file for section 3 forbidden strings (P0-8).
- `git status` in `C:\PewVista Presenter`: clean before, clean after.

---

## 11. Rollback (step 13)

1. Close the spike window if still open (Task Manager, by its process ID only).
2. Delete `%TEMP%\pewvista_spike\`.
3. Restore Windows scaling if changed.
4. Confirm `git status` is unchanged and the installed copy and ports are unchanged.

No repository file is reverted, because none is changed.

---

## 12. Risk register (merged, one row per risk)

Rank counts: 1 Critical, 9 High, 18 Medium, 7 Low. Total 35.

| ID | Risk | Prob | Impact | Rank | Mitigation in Phase 0 |
|---|---|---|---|---|---|
| O-01 | Spike touches OBS port or installed-copy data | Low | High | Critical | Forbidden imports (section 3); P0-8 |
| A-01 | Tk placement off by DPI or WM offset | Medium | High | High | D5 of set_dpi_awareness; P0-1, P0-3 |
| A-02 | `display_bounds` units or staleness | Medium | High | High | Physical pixels only; bounds passed in, not polled |
| H-04 | DPI awareness not set in standalone spike | High | High | High | Step order: DPI before Tk |
| F-01 | Tk called from worker thread | Medium | High | High | One thread (section 4) |
| F-02 | Close blocks exit | Medium | High | High | P0-5 |
| D-01 | Coordinates virtualized in unaware process | High | High | High | set_dpi_awareness; R2 |
| D-02 | Mixed pixel and logical units | Medium | High | High | Physical only; no sharing with `printer.py` |
| MD-01 | Index mismatch or index-0 fallback | Medium | High | High | Bounds only (D7) |
| MD-02 | Lyrics on operator's primary screen | Medium | High | High | D8: explicit flag; projector only in step 4 |
| H-01 | Importing OBS module pulls side effects | High | Medium | Medium | Forbidden imports; P0-8 |
| H-02 | Callback contract mismatch | Medium | Medium | Medium | Out of Phase 0 (Phase 1 concern) |
| A-04 | Reuse of `overlay_layout` not decided | Medium | Medium | Medium | Not used in Phase 0 |
| A-03 | Legibility at 3 m | Medium | Medium | Medium | Operator check in P0-2 |
| F-03 | Monitor removed while open | Low | Medium | Medium | Recorded in run notes; not tested in Phase 0 |
| F-04 | Focus steal or taskbar entry | Medium | Medium | Medium | Observed in each run |
| F-06 | Missing font on target PC | Medium | Medium | Medium | Default Tk font; recorded |
| O-02 | Projector detection confused by spike window | Low | Medium | Medium | G4; unique title |
| O-03 | Spike writes shared settings | Low | High | Medium | D12; P0-8 |
| O-04 | CPU and GPU contention with OBS | Medium | Medium | Medium | Run with OBS closed; note OBS state in baseline |
| O-05 | `mirror.py` edit changes default backend | Low | High | Medium | No `mirror.py` edit; `git status` |
| T-01 | Race on latest-wins slot | Medium | Medium | Medium | No threads (section 4) |
| T-02 | Thread leak across reopen | Medium | Medium | Medium | P0-6 |
| T-03 | Decode on UI thread | Medium | Medium | Medium | Load before show; timed in step 2 |
| M-01 | PhotoImage not released | Medium | Medium | Medium | D6; P0-6 |
| M-02 | Large source memory peak | Medium | Medium | Medium | Source dropped after resize (section 4) |
| D-03 | Tk font scaling differs at 125% | Medium | Medium | Medium | Operator compares in R2 |
| D-04 | Fixed size on scaled monitor | Medium | Medium | Medium | P0-1 checks fit at 125% |
| A-05 | Spike needs OBS | Low | Medium | Low | Spike does not import OBS |
| H-03 | Pillow or `ImageTk` unavailable | Low | Medium | Low | Step 1 check |
| F-05 | Background file missing or corrupt | Medium | Low | Low | `load_image` clear error |
| T-04 | GIL contention during load | Low | Low | Low | No threads |
| M-03 | Baseline memory unknown | Low | Medium | Low | G5; step 2 |
| MD-03 | Stale bounds for 2 s | Low | Low | Low | Not relevant (bounds passed in) |
| MD-04 | Single-monitor install | Low | Medium | Low | D7 `--allow-single-monitor` |

Note: M-03 is ranked Low, as in the risk review, but its effect on the working-set limit is handled by G5.

---

## 13. Ordered steps (for execution tracking)

| Step | Action | Depends on | Verify |
|---|---|---|---|
| 0 | Clear gates G1–G5 (section 2) | none | Answers written in this file |
| 1 | Check `.venv` Python, Tk, Pillow, `ImageTk`, PNG and JPEG load | 0 | Versions recorded |
| 2 | Record machine baseline: scaling, monitors, primary, empty-Tk working set, OBS and installed-copy state (listed only) | 1 | Baseline written; `git status` clean |
| 3 | Read `_has_visible_projector_windows`, `main.py` DPI setup, `mirror.py` backend functions (read only) | 2 | G4 note written |
| 4 | Write spike file to `%TEMP%\pewvista_spike\` | 3 | Static check passes (P0-8) |
| 5 | Implement `set_dpi_awareness` and `enumerate_monitors` | 4 | Log shows mode and monitors |
| 6 | Implement `pick_monitor` and `load_image` | 5 | Bad target exits; missing file errors cleanly |
| 7 | Implement `SpikeWindow` and `main` | 6 | Sequence in section 6 runs on R3 |
| 8 | Run R1, R2, R3 (and R4 if present) | 7 | Criteria P0-1 to P0-7 recorded per run |
| 9 | Run P0-8 checks and `git status` | 8 | Clean |
| 10 | Run the existing unittest suite | 9 | Passes as before |
| 11 | Apply exit gate (section 9) | 10 | Go, Repeat, or Stop recorded |
| 12 | Rollback: delete `%TEMP%\pewvista_spike\`, restore scaling | 11 | Folder gone; `git status` unchanged |

Steps 5 and 6 are sequential here, because the spike is one small file written by one agent. There is no parallel work in Phase 0.

---

## 14. Open items after this spec (not Phase 0 blockers)

- Video frame rate: 25 fps (roadmap) versus 30 fps (failure analysis). Decide before Phase 3.
- "SEB secondary screen" note. Explain before Phase 6.
- OBS as a permanent fallback: recommended, not confirmed. Confirm before Phase 6.
- Rename of `tests\test_native_display.py` (misleading name): needs approval; not in Phase 0.
- Whether `main.py` DPI mode 2 conflicts with OBS projector placement: read before Phase 1 (G4 covers only the projector matching rule).

---

## 15. What a Go result proves

A native Tk window can be placed on an explicitly chosen monitor at 100% and 125%, show a fixed-size image, move, refresh 20 times without a growing thread count or a growing working set, and close cleanly, with no OBS, settings, or installed-copy contact. It does not prove video, overlays, audio, lyrics rendering, or performance on the projector under load. Those belong to Phase 1 and later.

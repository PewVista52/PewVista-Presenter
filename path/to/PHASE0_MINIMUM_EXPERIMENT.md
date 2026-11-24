# PHASE 0 MINIMUM EXPERIMENT: Native Window Proof

Status: Proposal. No code written. Nothing built, run, or measured.
Depends on: PHASE0_SPIKE.md, PHASE0_IMPLEMENTATION_CHECKLIST.md, PHASE1_RISK_REVIEW.md, NATIVE_DISPLAY_MIGRATION.md

## 1. Question

What is the smallest experiment that proves a native window can:

1. Open
2. Show an image
3. Move to the projector monitor
4. Refresh the image
5. Close

Excluded: OBS, `mirror.py`, overlays, video, audio, threads, `main.py`, settings, and any file under `Data\` or `C:\ProgramData\The Light Ministries`.

## 2. Gap in the existing Phase 0 spec

PHASE0_SPIKE.md covers open, show, move, and close. It has no refresh operation. Refresh is the step most likely to show the old-engine failure (per-update decode and full-size `PhotoImage` rebuild), so it is added here as operation 4. PHASE0_SPIKE.md section 3 should get the same change once this experiment passes.

## 3. Shape of the experiment

One throwaway Python script, run once per configuration, using the project `.venv` Python. The script:

- Lives in `%TEMP%\pewvista_spike\`, not in the repository. This keeps `git status` clean (P0-8) and makes rollback a folder delete.
- Uses only the standard library, Tk, and Pillow (already in `.venv`; confirm in the first step below).
- Runs every step on the main thread, sequenced with Tk's `after()` timer. No threads, no subprocesses.
- Writes one log line per step to a file in the same `%TEMP%` folder: step name, timestamp in ms, measured value, pass or fail.

A second process, a PowerShell sampler, runs alongside and writes one CSV row per second: CPU seconds, working set, thread count. It is the only source for CPU and RAM numbers. The script does not measure itself.

## 4. Steps inside one run

Before any Tk call, the script must:

- Set process DPI awareness (`SetProcessDpiAwareness(2)`, fall back to `SetProcessDPIAware()`), the same order as `main.py` about lines 1276 to 1292. Log which mode succeeded.
- Enumerate monitors with `EnumDisplayMonitors` and `GetMonitorInfoW`. Log each monitor's bounds, work area, primary flag, and index. Use the monitor given on the command line. If none is given, stop. Never fall back to index 0.
- Load both test images with Pillow, resize each once to 1280x720, and convert to Tk `PhotoImage`. Log the decode time. Keep both references alive.

Then the five operations:

| Step | Action | What is measured | Pass condition |
|---|---|---|---|
| 1. Open | Create the root, place it on the target monitor at its origin, show it. Wait until mapped. | Time from `deiconify` to mapped (ms). Tk-reported `winfo_rootx`, `winfo_rooty`, `winfo_width`, `winfo_height`. | Size is 1280x720. Origin is within 2 px of the monitor origin. |
| 2. Show image | Create the canvas with image A. Update idle tasks. | Time to first image draw (ms). | Image A is visible. No exception. |
| 3. Move | Move to origin plus (100, 100), then back to origin. Hold 10 s after the final move so the sampler records idle CPU. | Reported position after each move, compared with target. | Both moves within 2 px. |
| 4. Refresh | Swap the canvas item between preloaded images A and B, 20 times, 500 ms apart. Time each swap, from the `itemconfig` call until `update_idletasks` returns. | Median and worst swap time (ms). Visible result checked by eye after the last swap. | Median under 50 ms (proposal). Worst under 100 ms. Final image matches the expected one. |
| 5. Close | Destroy the root. Let the script exit. | Time from destroy call to process exit (ms). Exit code. | Exit code 0 within 1 s. No Python process left (checked by PowerShell after the run). |

Nothing in the run decodes an image after step 2. Step 4 uses only preloaded `PhotoImage` objects. That is the rule the design must keep.

## 5. Runs

Run only the configurations below. Each run is a fresh process.

| Run | Monitor | Windows scaling | Purpose |
|---|---|---|---|
| R1 | Projector, if it is non-primary | 100% | Monitor placement, the main case |
| R2 | Projector, if it is non-primary | 125% | DPI correctness (P0-1) |
| R3 | Primary | 100% | Baseline; confirms placement logic does not default to primary |

If the projector is the primary monitor, R1 and R2 use it and R3 uses the other monitor. The projector identity and primary flag come from the open item below.

A 20-cycle open and close run (P0-6) is a separate experiment. Run it only after R1 to R3 pass. It is not part of this minimum experiment.

## 6. Before and after each run (checks only, no code)

- Record `Get-NetTCPConnection` for ports 4455 and 4456 in the Listen state, before and after. The result must be unchanged (P0-7).
- Record the Python version, Tk version, and Pillow version from the `.venv`.
- Record the Windows display scaling and monitor layout from Settings or the registry (read only).
- After the run, check that no process from `%TEMP%\pewvista_spike\` is still running.
- Check `git status` in the repository: the only change allowed is nothing (the script is outside the repo).

## 7. Measurements and targets

| Measure | Source | Target (proposal, to be measured, not assumed) |
|---|---|---|
| Open to mapped | Script log | Under 500 ms |
| Median swap | Script log | Under 50 ms |
| Worst swap | Script log | Under 100 ms |
| Idle CPU during 10 s hold | Sampler CSV | Under 2% of one core |
| Working set after the refresh loop | Sampler CSV | Under 150 MB with 1920x1080 sources |
| Thread count | Sampler CSV | Stable from open to close |
| Position error after each move | Script log | 0 to 2 px |

These targets come from PHASE0_SPIKE.md sections 7 and 8. Where a target has no measured basis yet, the run's result is the first real data point, not a pass.

## 8. Pass rules

- All five steps pass in R1 and R2. Passing R3 also counts as proof that monitor selection is not defaulting to the primary.
- Any failure in step 1 (placement) or in DPI correctness (R2) stops Phase 1 until the DPI or monitor-units question is answered. This matches PHASE0_SPIKE.md section 6.
- A median swap over 50 ms is a finding, not a stop. Record it and go to Phase 1 design with that number in hand.
- A close that leaves a process running is a stop.

## 9. Fastest route to numbers

1. Confirm `.venv` has Tk and Pillow, and that Tk's PNG and JPEG support works through Pillow. This is one check command, not a code change.
2. Confirm which monitor is the projector and its scaling (open item O-1).
3. Pick two existing bundled images, at least 1920x1080, and note their paths. No new assets (PHASE0_SPIKE.md section 4).
4. Write the script from section 4 in `%TEMP%\pewvista_spike\`. This is the one piece of code in the whole experiment.
5. Start the sampler, then run R1, R2, and R3. Each run is about 30 seconds of script time.
6. Collect the logs and the CSVs. Fill in section 10.
7. Delete `%TEMP%\pewvista_spike\`. Confirm the repository is unchanged.

Total: one script, three runs, two log types per run.

## 10. Results template

| Run | Open ms | Position error px | Median swap ms | Worst swap ms | Idle CPU % | Working set MB | Exit code | Result |
|---|---|---|---|---|---|---|---|---|
| R1 | | | | | | | | |
| R2 | | | | | | | | |
| R3 | | | | | | | | |

Also record: DPI mode that succeeded; monitor bounds as seen by the script; Tk, Pillow, and Python versions; ports 4455 and 4456 before and after.

## 11. Risks specific to this experiment

| Risk | Ref | Effect on the experiment | Handling |
|---|---|---|---|
| DPI not set before Tk | H-04, D-01 | Wrong size or offset | Set DPI first; log the mode |
| Bounds in mixed units | A-02, D-02 | Wrong monitor origin | Compare Tk-reported position with the `GetMonitorInfoW` origin |
| Negative coordinates for a monitor left of primary | Not in risk review | Off-by-origin placement | Include a negative-origin case only if the projector is left of primary |
| Image reference garbage-collected | Not in risk review | Blank canvas on refresh | Keep both `PhotoImage` objects in module-level variables for the run |
| Focus stolen on show | F-04 | Operator window loses focus | Note it in the log; do not fix it in this experiment |
| Script accidentally uses OBS or the installed data | O-01, P0-7, P0-8 | Harms the installed copy | Script is outside the repo, imports nothing from the app, and reads no settings |
| Refresh measured without a real repaint | Not in risk review | Swap time looks too good | Call `update_idletasks` after each swap and check the visible result by eye |

## 12. Rollback

- Delete `%TEMP%\pewvista_spike\`.
- Confirm `git status` shows no change.
- No OBS or installed-copy cleanup is needed, because neither is touched.

## 13. Open items (the experiment cannot run without these)

1. Which monitor is the projector on the target PC, and is it primary?
2. Tk is assumed for this experiment (no new dependency). Confirm before the run. PyQt6 licence is still unresolved.
3. Two bundled images at 1920x1080 or larger: which paths to use.
4. The "SEB secondary screen" note: not needed for this experiment, but needed before Phase 6.

## 14. What a pass proves, and what it does not

A pass proves that one Tk window can be placed on a chosen monitor at the right size under the scaling tested, moved accurately, have its image swapped without a per-update decode, and closed cleanly from one process.

It does not prove:

- stability over 20 open and close cycles (P0-6, next experiment);
- video or overlay cost (Phases 3 and 4);
- the old-engine symptoms of lagging, buffering, or pausing over a long show;
- focus, taskbar, or topmost behaviour on the real projector (F-04);
- behaviour with the installed copy running at the same time (run once more with it open, as a separate check).

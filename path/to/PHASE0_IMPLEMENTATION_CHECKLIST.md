# PHASE 0 IMPLEMENTATION CHECKLIST

Status: draft for approval. No code has been written. This checklist covers only building and validating the Phase 0 spike defined in [PHASE0_SPIKE.md](./PHASE0_SPIKE.md).

Sources:
- [PHASE0_SPIKE.md](./PHASE0_SPIKE.md): scope, criteria P0-1 to P0-8, targets, rollback.
- [PHASE1_PROTOTYPE_SPEC.md](./PHASE1_PROTOTYPE_SPEC.md): design rules and targets (for reference only).
- [PHASE1_RISK_REVIEW.md](./PHASE1_RISK_REVIEW.md): risk IDs cited below (H-04, D-01, F-01, F-02, MD-01, MD-02, A-01, A-02, O-01 to O-05, M-01, M-02, T-02).
- [ARCHITECTURE_MASTER.md](./ARCHITECTURE_MASTER.md): OBS path, isolation rules, and file ownership.

Ground rules for every step:
- The spike imports only `tkinter`, `PIL`, and the standard library. It does not import `obs_secondary_display`, `mirror`, `overlay_layout`, `video_loop`, or any module that opens OBS.
- The spike never reads or writes `Data\`, `C:\ProgramData\The Light Ministries`, `obs_secondary_settings.json`, or any settings file.
- The spike never touches the installed copy (`C:\Program Files\The Light Ministries\PewVista.exe`) or its OBS process.
- Only one new file is created: a throwaway spike script. Nothing tracked in git is edited.

---

## Step 0: Clear the blockers

Purpose: Get the decisions that change the spike before any file is created.

Files involved: none (answers recorded in PHASE0_SPIKE.md section 10).

Items to resolve with the user:
1. Which monitor is the projector on the target PC, and is it the primary monitor? (MD-01, MD-02)
2. Tk (no new dependency) or PyQt6? The PyQt6 licence is unresolved. Phase 0 assumes Tk.
3. What the "SEB secondary screen" note means. No mapped code was found. (Not needed for Phase 0, but must be explained before Phase 6.)
4. Which bundled image the spike loads. Use one that is at least 1920×1080 so the memory target is tested against a realistic source. (M-02)

Risks:
- Starting coding with an assumed monitor layout makes the monitor tests meaningless. (MD-01)
- PyQt6 added without a licence decision creates a dependency that cannot ship. (H-03)

Verify success:
- The four answers are written into PHASE0_SPIKE.md section 10.
- The user approves Phase 0 in writing.

Depends on: none.

---

## Step 1: Confirm the Python environment

Purpose: Confirm that the project `.venv` can run Tk and Pillow with `ImageTk`, so no install is needed.

Files involved:
- `C:\PewVista Presenter\.venv\Scripts\python.exe` (read and run only)

Risks:
- Pillow or `ImageTk` is missing or built without PNG and JPEG support. (H-03)
- Accidentally using a system Python that differs from the app's runtime. (environment drift)

Verify success:
- The `.venv` Python starts and reports its version.
- Importing `tkinter`, `PIL.Image`, `PIL.ImageTk` succeeds.
- Loading one PNG and one JPEG from the bundled assets succeeds.
- Record the Python version, Pillow version, and Tk version in the Phase 0 notes.
- No package is installed. If something is missing, stop and ask first (dependency manifests are not changed in Phase 0).

Depends on: Step 0.

---

## Step 2: Record the machine and display baseline

Purpose: Capture the facts the criteria depend on, before any spike code runs.

Files involved: none (read only). Notes go in the session folder, not the repository.

Items to record:
- Windows display scaling for each monitor (100%, 125%, other).
- Monitor count, each monitor's bounds in physical pixels, and which one is primary.
- Monitor order as Windows enumerates it.
- Installed copy state: whether `PewVista.exe` is running, and that its OBS ports are 4455 (do not connect).
- Developer OBS state: whether port 4456 is in use.
- `git status` in `C:\PewVista Presenter`. It must be clean before the spike starts.

Risks:
- Logical and physical sizes mismatch if scaling is not recorded. (D-01, D-02)
- The installed copy is affected if it is stopped or touched to make a test easier. (O-01)

Verify success:
- A written baseline exists with all items above.
- `git status` is clean.
- Ports 4455 and 4456 are unchanged after the check (checked by listing, not connecting).

Depends on: Step 1.

---

## Step 3: Read the code that the spike must not disturb

Purpose: Confirm the facts behind the risk review before the spike is written. These are read-only checks.

Files involved (read only):
- `C:\PewVista Presenter\obs_secondary_display.py`: `_has_visible_projector_windows` (around line 2420), `_select_monitor_index` (line 2365), `_open_projector_if_needed` (line 2401). Confirm the matching rule. (O-02, MD-01)
- `C:\PewVista Presenter\mirror.py`: lines 60, 67, 77, 1910. Confirm that the backend functions are not called by the spike and that no settings file is written. (O-03, O-05)
- `C:\PewVista Presenter\main.py`: lines around 1276–1292 (DPI setup inside `build_ui()`) and 1259–1351 (monitor enumeration). Confirm that the spike must set DPI awareness itself because `build_ui()` is not called. (H-04, D-01)
- `C:\PewVista Presenter\tests\test_native_display.py`: line 25. Do not rename. (O-05)

Risks:
- The spike window title or class matches the OBS projector check and confuses it. (O-02)
- Copying the DPI call without understanding its order causes wrong placement. (D-01)

Verify success:
- A written note states the matching rule of `_has_visible_projector_windows`. The spike title must not match it.
- A written note states the DPI mode the spike will set and why.
- No file in the repository is changed by this step.

Depends on: Step 2.

---

## Step 4: Create the throwaway spike file

Purpose: Create the single file that holds the spike. It is deleted at the end.

Files involved:
- New file (proposed name `native_spike.py` at the repository root). It is not shipped and is not imported by any module.

Classes and functions (from PHASE0_SPIKE.md section 5):
- `SpikeWindow`: show, move_to, close.
- `set_dpi_awareness`: called first, before any Tk root.
- `pick_monitor`: chooses a monitor by bounds only. No silent fallback to index 0.
- `load_image`: loads one image and resizes it once to 1280×720.
- `main`: open, wait 2 s, move, wait 2 s, move back, close.

Design constraints:
- One thread (the main thread). No worker threads in Phase 0. (F-01)
- No OBS, mirror, overlay, video, or audio imports. (O-01, H-01)
- No settings file read or written. (O-03)
- Unique window title (for example `PewVistaNativeSpike`). (O-02)
- Comments only where needed to explain a non-obvious rule (for example, why DPI is set before Tk).

Risks:
- A worker thread slips in and calls Tk off the main thread. (F-01)
- An import of an existing module pulls in OBS side effects. (H-01, O-01)

Verify success:
- A static check (grep) on the file finds no `obsws`, no `4455`, no `4456`, no `ProgramData`, no `mirror`, no `obs_secondary`, no `threading`.
- `git status` shows only the new file as untracked.

Depends on: Step 3.

---

## Step 5: Set DPI awareness before the window exists

Purpose: Make the window placement use physical pixels so that 100% and 125% scaling behave the same.

Files involved:
- `native_spike.py` (function `set_dpi_awareness`).

Items:
- Call the per-monitor awareness API before `tk.Tk()` is created. Fall back to the system-aware call if it is not available, and log which one was used.
- Log the awareness result and the DPI reported for the process.
- Log the Tk scaling value after the root exists.

Risks:
- Window coordinates are virtualized, so the window lands in the wrong place or at the wrong size at 125%. (H-04, D-01)
- Setting awareness after Tk is created has no effect. (order risk)
- Physical and logical values are mixed in later steps. (D-02)

Verify success:
- Log shows the awareness mode and DPI for the process.
- At 100% and 125%, the window reports the expected physical size (1280×720) and position (matches the requested bounds within 2 px).

Depends on: Step 4.

---

## Step 6: Select the monitor by bounds only

Purpose: Pick the projector monitor safely, with no fallback that could put text on the operator's screen.

Files involved:
- `native_spike.py` (function `pick_monitor`).

Items:
- Enumerate monitors with the Windows monitor API in physical pixels.
- Match the requested target by bounds. The target is passed as a command-line argument or constant chosen in Step 0.
- If no bounds match, exit with an error and open no window. Do not use index 0. Do not use the primary monitor by default. (MD-01, MD-02)
- Log every monitor: bounds, primary flag, and enumeration index.
- If only one monitor exists, refuse to open unless a forced flag is given. (MD-04)

Risks:
- Index 0 is the primary monitor, so lyrics appear on the operator's screen. (MD-02)
- Enumeration order differs from OBS index order. (MD-01)
- Bounds in different units (logical versus physical). (A-02, D-02)

Verify success:
- With a valid target, the log shows the chosen bounds and the window opens there.
- With a target that matches nothing, the spike exits with a clear error and no window is created.
- With one monitor, the spike refuses without the forced flag.

Depends on: Step 5.

---

## Step 7: Load and resize the image once

Purpose: Prove that one image can be loaded and sized without large memory or UI cost.

Files involved:
- `native_spike.py` (function `load_image`).
- One bundled source image chosen in Step 0 (read only).

Items:
- Open the image with Pillow, resize once to exactly 1280×720, and convert to the mode `ImageTk` needs.
- Drop the source image object after the resize (`close` or `del`), keeping only the resized copy.
- Log the source size, resized size, and load time.
- Missing or corrupt file: log the path and exit with an error. (F-05)

Risks:
- Large source decoded at full size inflates memory. (M-02)
- Resizing repeatedly during movement. (not allowed; resize happens once)
- Corrupt or missing file crashes Tk. (F-05)

Verify success:
- Log shows one load and one resize.
- A 1920×1080 source and a 6000×4000 source both load. Record the memory before and after each.
- A missing file gives a clear error and no traceback in the UI.

Depends on: Step 4 (can run in parallel with Steps 5 and 6).

---

## Step 8: Open the window and show the image

Purpose: Prove the window opens on the chosen monitor, fills it with the image, and has no decorations that break the layout.

Files involved:
- `native_spike.py` (class `SpikeWindow`, method `show`).

Items:
- Fixed size 1280×720 (physical) on the chosen monitor.
- Unique title. Keep the window out of focus stealing where possible. (F-04)
- Show the image on a Tk canvas or label, using one `PhotoImage`. Keep one reference only. (M-01)
- Log the final window geometry after `update()`.

Risks:
- Window too large for a scaled monitor at 125%. (D-04)
- Focus taken from the operator's current app. (F-04)
- A second `PhotoImage` is kept and memory grows. (M-01)

Verify success:
- The window appears on the chosen monitor at the requested position.
- Reported geometry matches 1280×720 (physical) and fits inside the monitor bounds.
- The image is visible and not blank.
- Only one `PhotoImage` exists in the process.

Depends on: Steps 5, 6, 7.

---

## Step 9: Move the window and return it

Purpose: Prove that placement is controllable, which is criterion P0-4.

Files involved:
- `native_spike.py` (method `move_to`, function `main`).

Items:
- After 2 s, move the window by a fixed offset inside the same monitor (for example, 100 px right, 50 px down, without leaving the monitor).
- Wait 2 s, then move it back to the original position.
- Read back the position after each move and compare with the requested value.

Risks:
- Position is off by a DPI offset or a window-manager offset. (A-01)
- Moving leaves the monitor bounds and goes to the operator's screen. (MD-02)

Verify success:
- Read-back position after each move is within 2 px of the requested position. (P0-4)
- The window never leaves the chosen monitor during the move test.

Depends on: Step 8.

---

## Step 10: Close the window cleanly

Purpose: Prove that closing releases the window and the process exits without blocking. Criterion P0-5.

Files involved:
- `native_spike.py` (method `close`, function `main`).

Items:
- Close with the window's own destroy call from the main thread.
- Measure the time from the close request to process exit.
- Check the exit code is 0.
- Confirm no extra threads remain at exit.

Risks:
- Close blocks the app exit or hangs if a callback is still pending. (F-02)
- Close from a non-main thread crashes Tk. (F-01)

Verify success:
- Close finishes within 1 s (P0-5).
- Exit code is 0.
- No leftover window or process is visible after exit.

Depends on: Step 9.

---

## Step 11: Run the 20-cycle open and close test

Purpose: Prove the spike does not leak threads or memory when opened and closed repeatedly. Criterion P0-6.

Files involved:
- `native_spike.py` (a loop in `main` or a small wrapper that runs the spike 20 times in one process).

Items:
- Open, show, close, 20 times. Keep the same process if the design allows it. If each run is a new process, record the per-run values instead.
- After each cycle, count live threads and working set.
- Compare the thread count before the first cycle and after the last cycle.
- Compare working set after cycle 1 and after cycle 20.

Risks:
- A leftover worker or Tk object keeps memory growing. (T-02, M-01)
- Thread count rises by one each cycle. (T-02)

Verify success:
- Thread count is the same at the end as at the start (P0-6).
- Working-set growth from cycle 1 to cycle 20 is under 20 MB (P0-6).
- All 20 cycles exit with code 0.

Depends on: Step 10.

---

## Step 12: Measure CPU and RAM

Purpose: Record the numbers the targets depend on. These are proposals and must be confirmed by measurement.

Files involved: none (measurement only; notes in the session folder).

Items:
- Record the baseline: working set of a bare Tk process with no image loaded. (M-03)
- Idle CPU over 60 s while the window shows the 1920×1080 source. Target under 2%. (P0-7)
- Working set with the 1920×1080 source shown. Target under 150 MB. (P0-8)
- Repeat with the installed copy running, so the OBS interaction is visible. (O-04)

Risks:
- Measurement noise from OBS or other apps on a 4-core Ryzen 3 3200U with 512 MB VRAM. (O-04)
- Baseline alone is near the RAM target, so the target must be revised with a measured value. (M-03)

Verify success:
- Each number is written down with the conditions (monitor count, scaling, OBS running or not).
- If a target is missed, the result is recorded as a finding and the user decides whether to change the target. Do not change the target silently.

Depends on: Step 11.

---

## Step 13: Test at 100% and 125% scaling

Purpose: Confirm placement and size under both scaling modes. Criterion P0-1 and P0-2.

Files involved: none new (run the same spike at each scale).

Items:
- Set Windows scaling to 100%, run Steps 8 to 10, record the results.
- Set Windows scaling to 125%, run Steps 8 to 10, record the results.
- Restore the original scaling when finished, and record that it was restored.
- Compare the lyric or image wrap at each scale if text is shown. (D-03)

Risks:
- Scaling change requires a sign-out or restart on some systems. (environment)
- Restoring the scaling is forgotten, which affects the operator's PC. (environment)

Verify success:
- Window size is 1280×720 physical at both scales (P0-1, P0-2).
- Window position is within 2 px of the requested position at both scales.
- Original scaling is restored and recorded.

Depends on: Step 12.

---

## Step 14: Check OBS and data isolation during the spike

Purpose: Prove the spike did not disturb OBS or the data stores. Criteria P0-3 and P0-8 (isolation part).

Files involved: none (checks only).

Items:
- Before and after the full spike run, list the ports 4455 and 4456 and their state. They must be unchanged.
- Run the spike with the OBS projector open on the target monitor, and confirm the projector is still open and working. (O-02)
- Confirm the installed copy process is still running and unchanged, if it was running at Step 2.
- Confirm no file in `Data\` or `C:\ProgramData\The Light Ministries` changed (compare modified times).
- Run `git status` and confirm only the spike file is untracked.
- Grep the spike file for forbidden names (see Step 4).

Risks:
- The spike window title matches the OBS projector check. (O-02)
- A settings file is written accidentally. (O-03)
- OBS CPU contention causes frame drops, which are blamed on the spike. (O-04)

Verify success:
- Ports 4455 and 4456 are unchanged.
- The OBS projector stays open and visible during the spike.
- No data or settings file changed.
- `git status` lists only the spike file, and the forbidden-name grep finds nothing.

Depends on: Step 13.

---

## Step 15: Run the existing tests

Purpose: Confirm the repository still passes its checks. The spike touches no tracked files, so this is a confirmation step.

Files involved (run only):
- `C:\PewVista Presenter\tests\` (for example `tests\test_native_display.py`, `tests\test_obs_secondary_display.py`).

Command (from the repository root, using the project venv):
- `& "C:\PewVista Presenter\.venv\Scripts\python.exe" -m unittest discover -s tests`

Risks:
- A test fails for an unrelated reason and is wrongly blamed on the spike.
- A test that asserts `"native"` resolves to OBS (`tests\test_native_display.py:25`) fails if the spike changes backend logic. The spike must not change that logic. (O-05)

Verify success:
- The test run result matches the result from before the spike (recorded in Step 2 or run first). Any new failure is investigated before the exit gate.

Depends on: Step 14.

---

## Step 16: Decide the Phase 0 exit gate

Purpose: Record the go or no-go decision for Phase 1, based on the measured results.

Files involved:
- Session notes only (not the repository).

Items:
- Check each criterion P0-1 to P0-8 against the recorded results, with a pass, fail, or not-measured mark.
- Record each target result as met, missed, or not measured.
- List every deviation from the risk-review assumptions (for example, a probability that turned out wrong).
- Write the decision: go to Phase 1, repeat Phase 0 with a fix, or stop.

Risks:
- Passing on partial evidence (for example, only 100% scaling tested). (D-01)
- Treating a missed target as a pass without user agreement.

Verify success:
- The record shows P0-1 to P0-8 each with a result.
- The go or no-go decision is shown to the user before Phase 1 starts.

Depends on: Step 15.

---

## Step 17: Roll back and delete the spike

Purpose: Leave the repository and the PC as they were before Phase 0. This is required by the rollback plan in PHASE0_SPIKE.md section 9.

Files involved:
- `native_spike.py` (delete).
- Any scratch measurement files created in the repository (delete). Session notes stay in the session folder.

Items:
- Delete the spike file.
- Confirm no temporary files, caches, or logs were left in the repository. Check for new `__pycache__` entries that the spike created, and remove them only if they did not exist before Step 2.
- Confirm the scaling setting is restored (Step 13).
- Confirm the installed copy and OBS processes are as they were at Step 2.

Risks:
- The spike file is left behind and later imported by mistake.
- Scaling or OBS state is left changed on the operator's PC.

Verify success:
- `git status` is clean again.
- The spike file no longer exists.
- Ports 4455 and 4456 and the installed copy are unchanged from Step 2.

Depends on: Step 16. Rollback is also valid at any earlier step if a critical risk (O-01, O-05) is hit.

---

## Dependency summary

| Step | Depends on | Can run in parallel with |
|---|---|---|
| 0 Clear blockers | none | none |
| 1 Python environment | 0 | 2 |
| 2 Machine baseline | 1 | 1 |
| 3 Read-only code checks | 2 | none |
| 4 Create spike file | 3 | none |
| 5 DPI awareness | 4 | 7 |
| 6 Monitor by bounds | 5 | 7 |
| 7 Image load once | 4 | 5, 6 |
| 8 Show window | 5, 6, 7 | none |
| 9 Move and return | 8 | none |
| 10 Close cleanly | 9 | none |
| 11 20-cycle test | 10 | none |
| 12 CPU and RAM | 11 | none |
| 13 100% and 125% | 12 | none |
| 14 Isolation check | 13 | none |
| 15 Existing tests | 14 | none |
| 16 Exit gate | 15 | none |
| 17 Rollback and delete | 16 | none |

---

## Risk IDs covered

| Risk ID | Covered in step |
|---|---|
| O-01 (Critical) | 4, 14 |
| H-04, D-01 | 3, 5, 13 |
| D-02 | 2, 5 |
| MD-01, MD-02 | 3, 6 |
| MD-04 | 6 |
| A-01, A-02 | 6, 9 |
| F-01, F-02 | 4, 10 |
| F-04 | 8 |
| F-05 | 7 |
| M-01, M-02, M-03 | 7, 8, 12 |
| T-02 | 11 |
| D-03, D-04 | 8, 13 |
| O-02, O-03, O-04, O-05 | 3, 4, 12, 14, 15 |
| H-03 | 1 |

Not covered in Phase 0 (deferred to Phase 1 or later): T-01 (slot race), T-03 (decode on UI thread), A-03 (legibility at 3 m), A-04 (reuse of `overlay_layout`), F-03 (monitor removed while open), F-06 (missing font), MD-03 (stale bounds).

---

## Open items that must be answered before Step 1

1. Which monitor is the projector on the target PC, and is it primary? (Step 0)
2. Tk or PyQt6? (Step 0)
3. What is the "SEB secondary screen" note? (Step 0; needed before Phase 6)
4. Which bundled image to use? (Step 0)
5. Confirm the targets in Step 12 (idle CPU under 2%, working set under 150 MB) are proposals to be measured, not agreed limits.

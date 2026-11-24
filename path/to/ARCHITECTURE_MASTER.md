# PewVista Presenter: ARCHITECTURE_MASTER

Single source of truth for local AI models (Qwen-7B-32K). Maximum 1000 lines.

Line numbers were checked against source when written. They drift as code changes, so run a grep for the exact name before editing. Items marked **(unverified)** were not checked against source in this pass.

Detailed references, if this file is not enough:
- AI_START_HERE.md, QWEN_STARTUP_CONTEXT.md (sources of this file)
- PROJECT_MAP.md (per-file tables), DEPENDENCY_GRAPH.md (imports)
- FILE_RISK_MATRIX.md (risk per file), AI_CHANGE_GUIDE.md (edit rules)
- MAIN_MAP.md, DATABASE_MAP.md, DISPLAY_SYSTEM.md, WORKFLOWS.md, GLOSSARY.md

---

# 1. Application Overview

PewVista is Windows church presentation software. It is written in Python with Tkinter.

It manages:
- Songs, with lyrics and chords.
- Bible passages, with multi-column overlays.
- A service schedule (the "service" and its days).
- A display queue, which feeds the preview, print, and secondary screen.
- Print and preview output.
- A secondary screen, driven by OBS only.
- Members and welcome notes, stored in an encrypted database.
- Backup, restore, and import/export archives.
- Licensing through Paystack, with a trial and an offline grace period.
- Updates, signed and installed without touching user data.

Target: one church PC, one licensed device (`MAX_DEVICES=1`).

Two installs can run on the same PC. Keep them separate:

| | Developer workspace | Installed customer copy |
|---|---|---|
| Path | `C:\PewVista Presenter` | `C:\Program Files\The Light Ministries\PewVista.exe` |
| Data | `C:\PewVista Presenter\Data` | `C:\ProgramData\The Light Ministries` |
| Private OBS | `Resourses\obs_portable` | `%LOCALAPPDATA%\PewVista\The Light Ministries\obs_portable` |
| OBS WebSocket port | 4456 | 4455 |

Rules:
- Never connect dev to installed data, OBS, or ports.
- Never stop or overwrite the installed copy's processes.
- Build or publish installers only when the user explicitly asks.

Technology:
- Tkinter UI; SQLite databases; OBS (portable runtime) for the secondary display.
- Paystack for payments and licence checks.
- DPAPI (Windows) machine key for the members database.

---

# 2. Startup Flow

## 2.1 Entry and build

```
python main.py
  main.py 4741-4746   entry block
     --prepare-update path (update helper)  OR
     build_ui()        main.py 1575        builds tabs, menus, callbacks
     mainloop()
```

## 2.2 After the window is built

```
build_ui (1575)
  -> get_license_status          main.py 1626 (also 2753, 3034, 3225)
  -> start_background_refresh    main.py 1740 (licensing.py 571)
  -> nested start_background_task main.py 1742

Repeating timers:
  drain_ui_callback_queue       main.py 1687   every 15 ms
  poll_display_bounds_changes   main.py 4666   every 2 s
  DataHealthBackup              main.py ~4708  every 5 s

One-shot timers (after):
  update check                  main.py 3215   4000 ms
  licence reminder              main.py 3239   4000 ms
  prewarm secondary output      main.py 3340   1500 ms
  service recall                main.py 3578   180 ms (defined 3682)
```

## 2.3 Close sequence

`handle_app_close` (main.py 4713), in order:
1. `active_background_tasks.clear` (4725)
2. `spell_checker.close` (4726)
3. `mirror_controller.close` (4727)
4. `clear_background_cache` (4728)
5. `checkpoint_databases` (4730; defined in `data_transfer.py` 40)

## 2.4 Diagram

```
main.py 4741 entry
   |
   v
build_ui 1575 --> tabs, callbacks, menus
   |
   +--> licence status (1626)  --> licensing.get_license_status (332)
   +--> background refresh (1740)
   |
   +--> timers: UI queue 15 ms | bounds poll 2 s | health backup 5 s
   +--> one-shots: update 4 s | licence reminder 4 s | prewarm 1.5 s | recall 180 ms
   |
   v
mainloop  ...  user closes window
   |
   v
handle_app_close 4713 --> stop tasks, close spell check, close mirror,
                          clear cache, checkpoint databases
```

Startup and close are high-risk. Changing their order can lose data or leave OBS running.

---

# 3. Project Structure

Top-level Python files and their line counts (verified with `ReadAllLines`):

| Group | File | Lines | Role |
|---|---|---|---|
| Entry & UI | main.py | 4746 | Entry point and UI wiring |
| Tabs | tab_library.py | 2613 | Songs and chords |
| Tabs | tab_welcome.py | 2056 | Welcome notes, members popup |
| Tabs | tab_translation.py | 2001 | Bible translation build |
| Tabs | tab_display.py | 1960 | Display queue and Bible columns |
| Tabs | tab_preparation.py | 1415 | Service build and print preview |
| Tabs | tab_add_bible.py | 1172 | Bible import |
| Tabs | tab_bible.py | 1043 | Bible reader |
| Display | obs_secondary_display.py | 2905 | OBS secondary display |
| Display | mirror.py | 1945 | Sub-display controller |
| Display | overlay_layout.py | 1804 | Shared overlay renderer |
| Display | display_bridge.py | 1232 | Display queue and service DB |
| Display | printer.py | 1356 | Print sections and pagination |
| Display | video_loop.py | 264 | Video loop helper |
| Data | data_transfer.py | 1775 | Backup, restore, import, export |
| Data | members.py | 856 | Members |
| Data | secure_db.py | 420 | Encrypted DB access |
| Licence | licensing.py | 1482 | Client licence rules |
| Licence | paystack_license_server.py | 422 | Separate licence server |
| Licence | music_licensing.py | 101 | Music licence provider rules |
| Update | auto_update.py | 211 | Update check |
| Update | update_signing.py | 211 | Signature sign and verify |
| Update | windows_update.py | 308 | Install update, skip user data |
| Support | app_paths.py | 220 | Paths and branding (leaf module) |
| Support | perf_logging.py | 160 | Performance log |
| Support | spell_check.py | 760 | Spell check |
| Support | grammar_check.py | 165 | Grammar check |
| Pickers | background_picker.py | 70 | Background picker |
| Pickers | text_size_picker.py | 114 | Text size picker |

Other folders:
- `tests\` : unit tests, 46 to 1966 lines each. Run with discovery.
- `scripts\` : `import_ewsx_library.py` (280), `convert_to_song_pack.py` (189).
- Smoke tests at root: `ui_reliability_smoke_test.py` (732), `reliability_smoke_test.py` (95).
- `Data\` : runtime data (dev).
- `Resourses\` : OBS portable runtime, grammar data (third-party; do not edit).
- `path\to\` : AI documentation (this set).

Full per-file tables: PROJECT_MAP.md.

---

# 4. Major Modules

## 4.1 main.py (Critical, Restricted)

- Owns `build_ui` (1575), with about 3100 lines of nested closures.
- Imports about 21 project modules.
- Owns the timers, licence calls, and close sequence listed in section 2.
- Changing a tab builder signature breaks startup.

## 4.2 Tabs (Careful)

| Tab module | Owns | Key entries (verified) |
|---|---|---|
| tab_welcome.py | Welcome notes, members popup | members via members.py |
| tab_library.py | Song list and editor | `load_all_songs` 388 (reads DB every call); `build_chord_word_lines` 555; `transpose_chord_name` 535 |
| tab_display.py | Queue actions, Bible column rule | `build_display_tab` 85; `should_render_bible_columns_in_display_details` 73 |
| tab_preparation.py | Service build, print preview | uses printer.py |
| tab_bible.py | Bible reader | uses tab_translation |
| tab_add_bible.py | Bible import formats | uses app_paths |
| tab_translation.py | Translation build | `acquire_build_lock` 746; `build_full_word_directory` 1244 |

## 4.3 Display modules (High / Critical)

- `display_bridge.py` (Critical): queue JSON and service DB. `append_display_queue_item` 576; `upsert_display_queue_item` 590; `save_service_entry` 816.
- `overlay_layout.py` (Critical): `fit_overlay_layout` 1027, `render_overlay_image` 1184, `render_bible_columns_overlay` 1418. Shared by Library, Display, and secondary.
- `mirror.py` (High): `MirrorDisplayController` 261. Sub-display follows `enabled_var` (~300–301, ~882). Backend constant `SECONDARY_BACKEND_OBS` (~60), `get_secondary_output_backend` (~67).
- `obs_secondary_display.py` (High): `ObsSecondaryDisplayController` 1247; `SecondaryStateServer` 884 (`/state.json` at 1016); `create_obs_secondary_mirror_window` 2862.
- `printer.py` (Medium): `build_print_sections_from_queue` 189; `paginate_preview_sections` 349.

## 4.4 Data modules (Critical)

- `data_transfer.py`: `DATABASES` list 26–29; `checkpoint_databases` 40; `export_service_days_archive` 1275; `import_database_archive` 1458 (destructive).
- `secure_db.py`: `connect` 246; `adopt_into_machine_key` 344; `rekey_to_password` 331; `ensure_encrypted` 362; `MembersLockedError` 58.
- `members.py`: table creation 41; members CRUD.

## 4.5 Licence modules (Critical)

- `licensing.py`: constants `TRIAL_DAYS=15`, `OFFLINE_GRACE_DAYS=30`, `MAX_DEVICES=1` (lines 52–54). `LICENSE_FILE_NAME` 71. Entry points listed in section 7.
- `paystack_license_server.py`: separate deployable. Imports `licensing` (one direction only).
- `music_licensing.py`: provider normalization, used by display_bridge and tabs.

## 4.6 Update modules (Critical / Careful)

- `auto_update.py`: `check_due` 71; `check_for_update` 109. Check interval about 20 hours **(unverified in this pass)**.
- `update_signing.py`: `UpdateSignatureError` 38; `sign_update_archive` 139; `verify_update_archive` 163.
- `windows_update.py`: `PROTECTED_ROOTS` 25 (`data`, `config`, `.update-backups`, `.test-installation`); `PreparedUpdate` 145; `prepare_update_archive` 176; `is_protected_update_path` 158; `launch_prepared_update` 258; `run_elevated_preparation` 280. Lazy import of `data_transfer` at 53 and 115.

## 4.7 Support modules (Safe to Careful)

- `app_paths.py` (leaf, Careful): `get_app_data_path` 81; `get_branding_settings` 140; `save_branding_settings` 157.
- `perf_logging.py`, `grammar_check.py`, `background_picker.py`, `text_size_picker.py` (Safe).
- `spell_check.py` (Careful).

---

# 5. Display System

## 5.1 Path of a displayed item

```
Library / Display / Preparation / Bible tabs
   |
   v
display_bridge.py   queue JSON (Data\display_queue_bridge.json)
                    service DB (Data\service.db)
   |
   v
overlay_layout.py   fit_overlay_layout 1027 -> render_overlay_image 1184
                    (Bible multi-column: render_bible_columns_overlay 1418)
   |
   +--> mirror.py (MirrorDisplayController 261)
   |        |
   |        v
   |    obs_secondary_display.py (ObsSecondaryDisplayController 1247)
   |        |
   |        v
   |    OBS (portable runtime)  -- SecondaryStateServer (884) serves /state.json
   |
   +--> main.py preview sizing: get_preview_size_for_bounds 1363 (single source)
```

## 5.2 Rules

- Secondary output is OBS-only. There is no native backend.
- Sub-display show/hide follows the "Activate Secondary Screen" checkbox (`mirror_controller.enabled_var`). Do not add a separate control.
- The SEB secondary screen has **no output yet**. Do not assume it renders.
- Preview size comes from `get_preview_size_for_bounds` only. Do not add a second sizing path.
- Overlay layout is shared. A change to `fit_overlay_layout` changes Library, Display, and secondary output.
- Display bounds are polled every 2 s (main.py 4666).
- Prewarm of secondary output runs 1.5 s after start (main.py 3340).

## 5.3 Replacement for native rendering

A native (non-OBS) replacement was discussed (PyQt6 licensing questions). Not decided. `tests\test_native_display.py` may be stale **(unverified)**.

---

# 6. Database System

## 6.1 Stores

| Store | Owner | Location (dev) |
|---|---|---|
| Display queue | display_bridge.py | `Data\display_queue_bridge.json` |
| Service | display_bridge.py | `Data\service.db` (`save_service_entry` 816) |
| Songs | tab_library.py (reads on each call) | songs DB (`load_all_songs` 388) |
| Members | members.py via secure_db.py | members DB, encrypted (DPAPI machine key) |
| Backup set | data_transfer.py | `DATABASES` 26–29 |

Column lists for `songs`, `members`, and `member_extra_fields` are **(unverified)**. See DATABASE_MAP.md.

## 6.2 Rules

- Schema changes must be additive: `CREATE TABLE IF NOT EXISTS`, then `PRAGMA table_info`, then `ALTER TABLE ADD COLUMN`.
- The members DB must be opened through `secure_db.connect` (246). Plain `sqlite3` breaks it.
- `ensure_encrypted` (362) migrates plaintext to encrypted.
- `checkpoint_databases` (data_transfer.py 40) runs at close.
- `import_database_archive` (1458) overwrites live tables. Test only on a copy of `Data`.
- Chords are character offsets in `verse_chords_json`. Editing lyrics can misplace them. See `build_chord_word_lines` (555).

## 6.3 Flow

```
tabs --> display_bridge --> queue JSON + service.db
tab_library --> songs DB (load_all_songs 388)
members.py --> secure_db.py --> members DB (encrypted)
data_transfer.py --> checkpoint (40) at close
                 --> export (1275) / import (1458)
```

---

# 7. Licensing System

## 7.1 Rules

- Trial: 15 days (`TRIAL_DAYS`).
- Offline grace: 30 days (`OFFLINE_GRACE_DAYS`).
- One device (`MAX_DEVICES=1`).
- Machine identity: `get_machine_id` (214).
- A bad change here can lock customers out. Treat as Critical.

## 7.2 Client (licensing.py)

| Function | Line | Purpose |
|---|---|---|
| `get_license_status` | 332 | Current state for UI and gates |
| `install_token` | 413 | Store a licence token |
| `remove_token` | 433 | Remove a token |
| `create_paystack_checkout` | 501 | Start checkout |
| `refresh_license` | 532 | Refresh with server |
| `start_background_refresh` | 571 | Background refresh |
| `get_watermark_text` | 592 | Watermark text (used by obs_secondary_display) |
| `verify_paystack_reference` | 1236 | Verify a payment reference |
| `check_paystack_connection` | 1312 | Connectivity check |

Callers in main.py: 1626, 2753, 3034, 3225 (status); 1740 (refresh).

## 7.3 Server (paystack_license_server.py)

`PaystackLicenseService` 120 with `create_checkout` 142, `_sync_from_paystack` 204, `activate_or_refresh` 259, `deactivate` 311, `handle_webhook` 323. HTTP handler factory `make_handler` 367; `run_server` 413.

The server imports `licensing`. Never the reverse.

## 7.4 Flow

```
user --> licensing.create_paystack_checkout (501) --> Paystack checkout
Paystack --> webhook --> server handle_webhook (323)
client --> verify_paystack_reference (1236) / refresh_license (532)
client --> get_license_status (332) --> gates and watermark
```

Some token and webhook details are **(unverified)** (WORKFLOWS.md).

---

# 8. Device System

- Machine ID: `get_machine_id` (licensing.py 214).
- Printers: `printer.py` builds print sections and pagination.
- OBS secondary display: `obs_secondary_display.py` (portable OBS, WebSocket port 4456 in dev, 4455 installed).
- Video: `video_loop.py` (264 lines), used by Library, Welcome, Preparation, and mirror.
- Machine-key encryption for members (DPAPI, via `secure_db.py`).
- Installer and update paths are per machine (`C:\Program Files\...`, `C:\ProgramData\...`).

Device workflows (secondary screen, printers, OBS) are in WORKFLOWS.md **(unverified in parts)**.

---

# 9. Data Flow

## 9.1 Song to screen

```
tab_library (edit song)
  -> songs DB
  -> display_bridge.append/upsert_display_queue_item (576 / 590)
  -> overlay_layout.render_overlay_image (1184)
  -> mirror / OBS secondary, and preview
```

## 9.2 Bible to screen

```
tab_bible / tab_add_bible  -> Bible data (tab_translation build)
  -> overlay_layout.render_bible_columns_overlay (1418)
  -> display queue -> mirror / OBS
```

## 9.3 Service save and recall

```
tab_preparation / tab_display  -> display_bridge.save_service_entry (816)
  -> service.db
recall: apply_service_recall_for_selected_schedule (defined 3682, scheduled 3578)
```

## 9.4 Backup and restore

```
export: data_transfer.export_service_days_archive (1275)
import: data_transfer.import_database_archive (1458)  DESTRUCTIVE
close:  checkpoint_databases (40)
```

## 9.5 Update

```
auto_update.check_for_update (109) reads latest.json
  -> update_signing.verify_update_archive (163)
  -> windows_update.prepare_update_archive (176)
  -> windows_update.launch_prepared_update (258)  skips PROTECTED_ROOTS
```

---

# 10. Risk Matrix

Risk levels are judgment-based on blast radius, not measured defects.

| Risk | Files |
|---|---|
| **Critical** (breaks startup, data, licence, or update) | main.py; licensing.py; data_transfer.py; secure_db.py; display_bridge.py; windows_update.py; app_paths.py; overlay_layout.py (shared); paystack_license_server.py (licence side) |
| **High** (breaks a feature or display output) | mirror.py; obs_secondary_display.py; overlay_layout.py; tab_library.py; tab_display.py; tab_welcome.py; tab_translation.py; tab_preparation.py; members.py; auto_update.py; update_signing.py |
| **Medium** | tab_bible.py; tab_add_bible.py; printer.py; spell_check.py; video_loop.py; music_licensing.py |
| **Low** | grammar_check.py; perf_logging.py; background_picker.py; text_size_picker.py; scripts\*; smoke tests; tests\* |

Full table with sizes, dependencies, and tests: FILE_RISK_MATRIX.md.

Note: FILE_RISK_MATRIX.md puts `app_paths.py` in Careful (leaf, many importers). This matrix treats it as Critical because every path depends on it. Use the stricter level.

---

# 11. Safe Edit Zones

Edit with normal care, and run the matching test:

- `grammar_check.py`, `perf_logging.py`, `background_picker.py`, `text_size_picker.py`.
- `tab_add_bible.py` for new Bible import formats (test with `tests\*`).
- Tests under `tests\`.
- Documentation (`path\to\*`, `OPERATING_MANUAL.txt`). Update `OPERATING_MANUAL.txt` in the same change when user-facing behavior changes (US spelling).

Common safe tasks:
- Add a Bible import format in `tab_add_bible.py`.
- Adjust a text size or background picker.
- Add chord transposition logic in `tab_library.py` (`transpose_chord_name`).

---

# 12. Dangerous Edit Zones

Read the architecture docs and the matching regression tests before editing:

| Zone | Why | Required check |
|---|---|---|
| main.py `build_ui` closures (1575 onward) | Shared nested state; signature changes break startup | Full-system test |
| main.py startup and close (4713–4746) | Order matters; OBS and DB cleanup | Launch, close, and reopen |
| licensing.py (trial, grace, token) | Locks customers out if wrong | `tests\test_licensing.py` plus manual trial and activation |
| paystack_license_server.py | Webhook and activation | Signature, activate, deactivate |
| data_transfer.py `import_database_archive` (1458) | Overwrites live tables | Run against a copy of `Data` |
| secure_db.py (DPAPI machine key) | Wrong key path locks encrypted members | Members open, save, and migrate |
| display_bridge.py (queue JSON, service.db) | Used by four tabs | Queue round trip; service save and recall |
| overlay_layout.py `fit_overlay_layout` (1027) | Shared by Library, Display, secondary | Song, Bible, and multi-column render |
| mirror.py and obs_secondary_display.py | Live output; OBS processes | Enable and disable sub-display; check port 4456 in dev only |
| windows_update.py `PROTECTED_ROOTS` (25), `is_protected_update_path` (158) | Protects user data during update | `tests\test_windows_update.py`; never test on the installed copy |
| branding.json and installation.json handling (app_paths.py 140–157) | Branding persists here and must survive updates | Never write or delete these during update |

Hard rules:
- Never modify or delete the installed copy's data (`C:\ProgramData\The Light Ministries`) from dev work.
- Never build or publish installers or releases unless the user explicitly asks. Releases go through `publish_github_release.ps1` only, with exactly four files uploaded (Setup.exe, Update ZIP, latest.json, pricing.json), giving six assets in total with GitHub's source archives.
- Clean `dist\releases`, `build\desktop-staging`, and `build\release-package` after publishing.
- Do not use plain `sqlite3` on the members DB.

---

# 13. Refactoring Opportunities

Ordered from lowest to highest risk:

1. Extract licence-status calls (main.py 1626, 2753, 3034, 3225) into one cached accessor.
2. Move `build_ui` closures into per-tab controller modules, one tab at a time, with regression tests.
3. Split `overlay_layout.py` (1804) into layout computation and image rendering.
4. Add a versioned schema helper for the display queue JSON, shared by `display_bridge` and mirror.
5. Cache `load_all_songs` (tab_library.py 388), which re-reads the DB on every call.
6. Split very large files: `obs_secondary_display.py` (2905), `tab_library.py` (2613), `tab_welcome.py` (2056), `tab_translation.py` (2001), `tab_display.py` (1960), `mirror.py` (1945).

Hub modules to keep stable: `app_paths`, `overlay_layout`, `display_bridge`, `secure_db`, `licensing`.

Technical debt (from DEPENDENCY_GRAPH.md):
- main.py is 4746 lines with heavy nested closures.
- Lazy (function-level) imports are not fully traced **(unverified)**.
- `tests\test_native_display.py` may be stale **(unverified)**.
- Chord offsets in `verse_chords_json` break when lyrics change.

---

# 14. Recommended Reading Order

For a local model making a change:

1. This file (ARCHITECTURE_MASTER.md).
2. QWEN_STARTUP_CONTEXT.md, if you need more detail on startup, display, or database flows.
3. FILE_RISK_MATRIX.md: find the row for the file you will edit.
4. AI_CHANGE_GUIDE.md: follow the rules for that risk tier.
5. PROJECT_MAP.md: the per-file tables for the module.
6. DEPENDENCY_GRAPH.md: check who imports the file before changing its public names.
7. MAIN_MAP.md, if the change touches main.py.
8. DATABASE_MAP.md, if the change touches a database.
9. DISPLAY_SYSTEM.md, if the change touches output.
10. The source file itself, at the line the docs point to. Grep first, because lines drift.

Before editing:
- Grep the exact name and confirm the line.
- Run the matching test file (for example `tests\test_licensing.py`), using `& "C:\PewVista Presenter\.venv\Scripts\python.exe" -m unittest discover -s tests` for the full set.
- Keep dev and installed copies separate.
- Update `OPERATING_MANUAL.txt` if the user-facing behavior changes.

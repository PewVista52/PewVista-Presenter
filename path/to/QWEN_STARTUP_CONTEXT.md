# PewVista Presenter: QWEN_STARTUP_CONTEXT

Read this file first. Maximum 1500 lines. Line numbers refer to the source files as of this writing; verify them with grep before editing.

## 1. What the app is

PewVista is Windows church presentation software (Python, Tkinter). It manages songs, Bible passages, a service schedule, a display queue, print and preview output, and a secondary screen. Licensing is by Paystack, with a 15-day trial and a 30-day offline grace period, for one device.

Files that matter most:

| File | Role | Lines |
|---|---|---|
| main.py | Entry point and UI wiring | 4746 |
| licensing.py | Licence rules and Paystack client | 1482 |
| paystack_license_server.py | Licence server (separate) | 422 |
| display_bridge.py | Display queue JSON and service.db | 1232 |
| mirror.py | Sub-display controller | 1945 |
| obs_secondary_display.py | OBS secondary display | 2905 |
| overlay_layout.py | Shared overlay renderer | 1804 |
| data_transfer.py | Backup, import, export | 1775 |
| secure_db.py | Encrypted members DB | 420 |
| windows_update.py / auto_update.py / update_signing.py | Update pipeline | 308 / 211 / 211 |
| app_paths.py | Paths and branding | 220 |

## 2. Architecture summary

- **UI**: Tkinter. `main.py` builds the tabs. Tabs: Welcome, Library, Display, Preparation, Bible, Add Bible, Translation, plus menus.
- **Tab modules**: `tab_welcome.py`, `tab_library.py`, `tab_display.py`, `tab_preparation.py`, `tab_bible.py`, `tab_add_bible.py`, `tab_translation.py`.
- **Shared state**: a display queue (JSON, owned by `display_bridge.py`) and the service database (`service.db`, also owned by `display_bridge.py`).
- **Rendering**: `overlay_layout.py` renders song and Bible overlays. `printer.py` builds print sections.
- **Licensing**: `licensing.py` (client) talks to `paystack_license_server.py` (server).
- **Updates**: `auto_update.py` reads `latest.json`, `update_signing.py` verifies signatures, `windows_update.py` installs the update while protecting user data.

## 3. Display architecture

```
Library / Display / Preparation / Bible tabs
        |
        v
display_bridge.py  (queue JSON + service.db)
        |
        v
overlay_layout.py  (fit_overlay_layout 1027, render_overlay_image 1184)
        |
        +--> mirror.py (MirrorDisplayController 261)
        |        |
        |        v
        |    obs_secondary_display.py (ObsSecondaryDisplayController 1247)
        |        |
        |        v
        |    OBS (private portable runtime, port 4456 in dev)
        |
        +--> preview in main.py (get_preview_size_for_bounds 1363)
```

Rules:

- The secondary display is OBS-only (`SECONDARY_BACKEND_OBS` in mirror.py, `get_secondary_output_backend` near line 67).
- Sub-display visibility follows `mirror_controller.enabled_var` (mirror.py ~300–301, ~882).
- The SEB secondary screen has no output yet.
- Preview sizing has one source: `get_preview_size_for_bounds` (main.py 1363).

## 4. Database architecture

- Each database is opened with SQLite. Schema changes are additive (`CREATE TABLE IF NOT EXISTS`, then `PRAGMA table_info`, then `ALTER TABLE ADD COLUMN`).
- Members DB is encrypted via `secure_db.py`, using a DPAPI machine key. `ensure_encrypted` (line 362) migrates plaintext. `adopt_into_machine_key` (344) and `connect` (246) are the entry points.
- `checkpoint_databases` (`data_transfer.py` 40) runs at close.
- `load_all_songs()` (tab_library.py 388) reads the database on every call.
- `import_database_archive` (data_transfer.py 1458) is destructive. Test only on copies.

Database flow:

```
UI tabs (tab_library, tab_display, tab_preparation, tab_welcome)
   |
   +--> display_bridge.py --> display queue JSON + service.db
   |
   +--> tab_library.py    --> songs DB (load_all_songs 388)
   |
   +--> members.py --> secure_db.py (DPAPI-encrypted members DB)
   |
   +--> data_transfer.py --> checkpoint_databases (40) at close
                         --> export / import archives (1275 / 1458)
```

Full table locations are in DATABASE_MAP.md. Column lists for `songs`, `members`, and `member_extra_fields` have not been verified.

Data files in dev live under `C:\PewVista Presenter\Data`. Installed data is in `C:\ProgramData\The Light Ministries` and must never be touched from dev.

## 5. Startup sequence

1. Entry block at main.py 4741–4746 creates the app and runs the Tk main loop.
2. `build_ui` (main.py 1575) builds the tabs and wires callbacks.
3. Periodic tasks:
   - `drain_ui_callback_queue` (1687): every 15 ms.
   - `poll_display_bounds_changes` (4666): every 2 s.
4. One-shot delays:
   - Update check: 4000 ms (main.py 3215).
   - Licence reminder: 4000 ms (main.py 3239).
   - `mirror_controller.prewarm_secondary_output`: 1500 ms (main.py 3340).
   - `apply_service_recall_for_selected_schedule`: 180 ms (scheduled 3578, defined 3682).
   - `DataHealthBackup`: 5 s (main.py 4708).
5. Licence check: `get_license_status` is called at main.py 1626, 2753, 3034, 3225. `start_background_refresh` runs at 1740.
6. Background tasks start through the nested `start_background_task` (main.py 1742).

Startup flow diagram:

```
main.py entry (4741)
  -> build_ui (1575)
       -> tabs + callbacks
  -> get_license_status (1626 ...)
  -> start_background_refresh (1740)
  -> after(15ms)  drain_ui_callback_queue (1687)
  -> after(2s)    poll_display_bounds_changes (4666)
  -> after(1500ms) prewarm secondary output (3340)
  -> after(4000ms) update check (3215)
```

## 6. Close sequence

`handle_app_close` (main.py 4713):

1. `active_background_tasks.clear` (4725)
2. `spell_checker.close` (4726)
3. `mirror_controller.close` (4727)
4. `clear_background_cache` (4728)
5. `checkpoint_databases` (4730; `data_transfer.py` 40)

## 7. Controller flow

- **Library**: `tab_library.py` edits songs and writes to the database. Chord edits are stored as character offsets in `verse_chords_json`. Use `build_chord_word_lines` (555) and `transpose_chord_name` (535).
- **Display**: `tab_display.py` manages queue actions. `build_display_tab` (85) and `should_render_bible_columns_in_display_details` (73) are the entry points.
- **Preparation**: `tab_preparation.py` builds the service and print preview. `printer.py` provides `build_print_sections_from_queue` (189) and `paginate_preview_sections` (349).
- **Translation**: `tab_translation.py` uses `acquire_build_lock` (746) and `build_full_word_directory` (1244).
- **Welcome**: `tab_welcome.py` manages welcome notes and the members popup. Members data comes from `members.py` (856 lines) through `secure_db.py`.

## 8. Edit zones

### Safe to edit

- `grammar_check.py`, `perf_logging.py`, `background_picker.py`, `text_size_picker.py`
- `scripts\convert_to_song_pack.py`
- `tab_add_bible.py` (import formats)
- Tests under `tests\`

### Edit only with regression tests

- `tab_library.py`, `tab_display.py`, `tab_welcome.py`, `tab_translation.py`, `tab_preparation.py`, `tab_bible.py`, `members.py`
- `printer.py`, `spell_check.py`, `video_loop.py`, `app_paths.py`, `music_licensing.py`
- `auto_update.py`, `update_signing.py`, `paystack_license_server.py`

### Dangerous: read the architecture docs first

- **main.py**: nested closures in `build_ui`. Read MAIN_MAP.md.
- **licensing.py**: trial, grace period, one device. A bad change locks users out.
- **data_transfer.py**: `import_database_archive` is destructive.
- **secure_db.py**: changing the DPAPI key path can lock out encrypted members data.
- **display_bridge.py**: owns the queue and service.db.
- **windows_update.py**: `PROTECTED_ROOTS` (line 25) and `is_protected_update_path` (158).
- **mirror.py, obs_secondary_display.py, overlay_layout.py**: shared display output.
- **Never** change `branding.json` or `installation.json` handling. Branding persists there and survives updates.

## 9. Common workflows

### Add or edit a song

1. `tab_library.py` edits the song (`load_all_songs` 388 reads the library).
2. Chords use `verse_chords_json` (character offsets). Check `build_chord_word_lines` (555) after lyric edits.
3. Send to display through `display_bridge.py` (`append_display_queue_item` 576 or `upsert_display_queue_item` 590).
4. Test: `tests\test_verse_chords.py`, `tests\test_song_parts.py`.

### Show a Bible verse

1. `tab_bible.py` picks the passage. `tab_add_bible.py` handles import.
2. `overlay_layout.render_bible_columns_overlay` (1418) renders multi-column output.
3. Test: `tests\test_mirror_bible_columns.py`.

### Show on the secondary screen

1. Tick "Activate Secondary Screen" (`mirror_controller.enabled_var`).
2. `mirror.py` routes to `obs_secondary_display.py` (OBS only).
3. Test: `tests\test_obs_secondary_display.py`.

### Licence activation

1. `licensing.py` checks status (`get_license_status` 332).
2. Checkout is created by `create_paystack_checkout` (501). Verification is `verify_paystack_reference` (1236).
3. The server (`paystack_license_server.py`) handles `create_checkout` (142), `activate_or_refresh` (259), `deactivate` (311), and `handle_webhook` (323).
4. Test: `tests\test_licensing.py`.

### Backup and restore

1. `data_transfer.py` exports and imports archives. Export uses `export_service_days_archive` (1275).
2. Restore uses `import_database_archive` (1458), which is destructive. Test on a copy of Data.
3. Test: `tests\test_data_transfer.py`.

### Update

1. `auto_update.py` checks `latest.json` (`check_for_update` 109).
2. `update_signing.verify_update_archive` (163) checks the signature.
3. `windows_update.py` installs (`launch_prepared_update` 258) and skips protected paths.
4. Test: `tests\test_auto_update.py`, `tests\test_windows_update.py`.
5. Do not build or publish unless asked. Releases go through `publish_github_release.ps1` only (exactly four files uploaded).

## 10. Unverified items

- Full import lists for `main.py` and some modules are not traced (see DEPENDENCY_GRAPH.md).
- `tests\test_native_display.py` may be stale.
- Database column lists for `songs`, `members`, and `member_extra_fields`.
- Risk levels are judgment-based.
- Native-display replacement (PyQt6 licensing) is undecided.

## 11. Before you edit

1. Read the file's row in FILE_RISK_MATRIX.md.
2. Follow AI_CHANGE_GUIDE.md.
3. Grep the exact line before you edit. Line numbers drift.
4. Run the matching test file.
5. Keep the dev and installed copies separate.

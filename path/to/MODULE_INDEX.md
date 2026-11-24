# MODULE_INDEX.md

One-page summary of every Python module in the project. Line numbers were checked by grep. "Imports" lists the project modules a file imports at top level. Modules imported inside functions were not traced and are marked as such.

Risk: **H** = high (licensing, data, update, display pipeline). **M** = medium. **L** = low (self-contained helper or test).
Safe to modify: **Yes** / **Careful** / **No** (see [PROJECT_ARCHITECTURE.md](./PROJECT_ARCHITECTURE.md) section 14 for the rules).

---

## Base layer

### app_paths.py
- Purpose: Resolves app folders, data paths, and branding (`get_app_data_path` 81, `get_branding_settings` 140, `save_branding_settings` 157). Chooses dev `Data\` versus installed `C:\ProgramData\The Light Ministries`.
- Imports: none (base layer).
- Exports: path helpers, branding helpers.
- Dependencies: used almost everywhere.
- Risk: H. Safe: Careful. Notes: Changing path logic can point dev at installed data. Never do that.

### perf_logging.py
- Purpose: Timing and error log helpers (`log_timing` 90, `log_error` 107).
- Imports: none.
- Dependencies: used by display, update, and UI code.
- Risk: L. Safe: Yes.

### secure_db.py
- Purpose: Encrypted SQLite wrapper. DPAPI machine key (`_dpapi` 103, `machine_key` 140), plaintext detection (`is_plaintext` 214), migration (`ensure_encrypted` 362), `MembersLockedError` (58).
- Imports: none.
- Dependencies: `members.py`, `data_transfer.py` (imported under the name `sqlite3`), and other DB users.
- Risk: H. Safe: No (without a backup plan). Notes: Breaking this locks the members DB.

### update_signing.py
- Purpose: Signs and verifies update archives (`sign_update_archive` 139, `verify_update_archive` 163).
- Imports: none.
- Dependencies: `windows_update.py`, `auto_update.py`.
- Risk: H. Safe: No. Notes: Security-critical. Changes can block valid updates or accept bad ones.

### grammar_check.py
- Purpose: `GrammarEngine` (48). Grammar checks for text fields.
- Imports: none.
- Dependencies: UI text editors.
- Risk: L. Safe: Yes.

### spell_check.py
- Purpose: `SpellingEngine` (66) and `SpellCheckController` (160).
- Imports: none (unverified).
- Dependencies: text editors; `tests\test_spell_check.py`.
- Risk: L. Safe: Yes.

### music_licensing.py
- Purpose: Music licence settings (`load_music_license_settings` 60).
- Imports: none (unverified).
- Dependencies: `display_bridge.py`, `mirror.py`, `main.py`.
- Risk: M. Safe: Careful.

### members.py
- Purpose: Members database (`load_all_members` 58, `add_member_record` 255). Uses `secure_db`.
- Imports: `secure_db` (unverified, expected).
- Dependencies: `tab_welcome.py` and other UI tabs (unverified).
- Risk: H (data). Safe: Careful.

### printer.py
- Purpose: Print helpers (`print_sections_to_printer` 518).
- Imports: none (unverified).
- Dependencies: `main.py` and preparation tab (unverified).
- Risk: L. Safe: Yes.

### text_size_picker.py
- Purpose: Text size selection UI helper.
- Imports: none (unverified).
- Dependencies: Library/Display tabs (unverified).
- Risk: L. Safe: Yes.

### background_picker.py
- Purpose: Background image picker (`open_background_picker` 17).
- Imports: none (unverified).
- Dependencies: `app_paths.py` (unverified).
- Risk: L. Safe: Yes.

### video_loop.py
- Purpose: Looping video reader (`LoopingVideoReader` 43).
- Imports: none (unverified).
- Dependencies: `mirror.py`, `obs_secondary_display.py` (unverified).
- Risk: M. Safe: Careful. Tested by `tests\test_video_loop.py`.

---

## Shared rendering

### overlay_layout.py (1,804 lines)
- Purpose: Shared overlay renderer. `fit_overlay_layout` 1027 (used by Library, Display, and secondary screen), `render_overlay_image` 1184, `render_bible_columns_overlay` 1418.
- Imports: unverified at top level.
- Dependencies: `tab_library.py`, `tab_display.py`, `mirror.py`, `obs_secondary_display.py`, `tab_translation.py`.
- Risk: H (one change affects every screen). Safe: Careful. Tests: `tests\test_mirror_bible_columns.py`.

---

## Display layer

### mirror.py (1,945 lines)
- Purpose: Secondary display controller. `SECONDARY_BACKEND_OBS` 60, `get_secondary_output_backend` 67, `MirrorDisplayController` 261, `enabled_var` 300 (the Activate Secondary Screen checkbox).
- Imports: `music_licensing`, `overlay_layout` (expected; unverified).
- Dependencies: `main.py`, `tab_display.py`, `obs_secondary_display.py`, `display_bridge.py`.
- Risk: H. Safe: Careful. Notes: OBS is the only backend. Sub-display visibility follows `enabled_var`.

### obs_secondary_display.py (2,905 lines)
- Purpose: OBS-based secondary display. `SecondaryStateServer` 884 (local state server), `ObsSecondaryDisplayController` 1247, `create_obs_secondary_mirror_window` 2862.
- Imports: unverified at top level.
- Dependencies: `mirror.py`, `overlay_layout.py`, `video_loop.py`.
- Risk: H. Safe: Careful. Notes: Uses the OBS port from the current instance (dev 4456, installed 4455). Never connect dev to the installed instance. Tests: `tests\test_obs_secondary_display.py`.

### display_bridge.py
- Purpose: Display queue and service history. Queue functions 495–804, `save_service_entry` 816. Stores queue in `Data\display_queue_bridge.json` and service history in `Data\service.db`.
- Imports: `music_licensing` (expected; unverified).
- Dependencies: `main.py`, `mirror.py`.
- Risk: H (data). Safe: Careful.

### tab_display.py
- Purpose: Display tab UI (`build_display_tab` 85).
- Imports: unverified.
- Dependencies: `mirror.py`, `overlay_layout.py`, `main.py` (via context).
- Risk: M. Safe: Careful.

---

## Tab modules (UI)

### tab_library.py
- Purpose: Songs tab and songs DB. `load_all_songs` 388 (reads DB on every call), `save_song_record` 594, `build_library_tab` 699.
- Imports: `overlay_layout` (expected; unverified). Chord transposition is in `tab_library.py` (`transpose_chord_name`); the old `song_chords` module was removed as dead code.
- Dependencies: `main.py`, `display_bridge.py`.
- Risk: H (data). Safe: Careful. Notes: Chords are character offsets in `verse_chords_json`, so lyric edits can misplace them (`build_chord_word_lines` 555).

### tab_translation.py (2,001 lines)
- Purpose: Bible and Strong's word study. `build_translation_tab` 1341.
- Imports: `overlay_layout` (expected; unverified).
- Dependencies: `main.py`, `tab_bible.py`.
- Risk: M. Safe: Careful.

### tab_bible.py
- Purpose: Bible reader tab. `discover_cached_bible_sources` 18, `_bind_mousewheel_cycle` 56, `build_bible_reader_tab` 101.
- Imports: unverified.
- Risk: M. Safe: Careful.

### tab_add_bible.py
- Purpose: Add-Bible import tab. `build_bible_tab` 38.
- Risk: L. Safe: Yes.

### tab_preparation.py
- Purpose: Preparation tab (service queue items). `build_preparation_tab` 39.
- Risk: M. Safe: Careful.

### tab_welcome.py
- Purpose: Welcome notes tab. `get_welcome_note_db_path` 56, `build_welcome_tab` 375.
- Risk: M. Safe: Careful.

---

## Licensing, update, and transfer

### licensing.py (1,482 lines)
- Purpose: Trial, licence status, Paystack checkout, and verification. Constants 52–69 (15-day trial, 30-day offline grace, `MAX_DEVICES = 1`). `get_license_status` 332, `create_paystack_checkout` 501, Paystack config 1138–1201 (`load_paystack_secret_key` 1149, `save_paystack_secret_key` 1166, `load_paystack_payout_bank` 1187), `verify_paystack_reference` 1236.
- Imports: unverified at top level.
- Dependencies: `main.py`, `paystack_license_server.py`.
- Risk: H. Safe: No (without explicit approval). Tests: `tests\test_licensing.py`.

### paystack_license_server.py
- Purpose: Server-side licence service. `_init_db` 58, `PaystackLicenseService` 120, `make_handler` 367, `run_server` 413 (`ThreadingHTTPServer`).
- Imports: unverified.
- Dependencies: called over HTTP by `licensing.py`.
- Risk: H. Safe: No (without explicit approval).

### auto_update.py
- Purpose: Update feed check and download. Feed URL and `latest.json` at 27–31 (20-hour check interval). `check_due` 71, `check_for_update` 109.
- Imports: `update_signing` (expected; unverified).
- Risk: H. Safe: Careful. Tests: `tests\test_auto_update.py`.

### windows_update.py
- Purpose: Prepares and launches updates. `PROTECTED_ROOTS` 25 (`data`, `config`, `.update-backups`, `.test-installation`), `is_protected_update_path` 158, `prepare_update_archive` 176, `launch_prepared_update` 258.
- Imports: `update_signing`, `app_paths` (expected; unverified).
- Risk: H. Safe: No (without explicit approval). Tests: `tests\test_windows_update.py`.

### data_transfer.py (1,775 lines)
- Purpose: Backups and import/export. `run_daily_backup` 70, `import_database_archive` 1458. Imports `secure_db` under the name `sqlite3`.
- Imports: `secure_db`, `app_paths` (expected; unverified).
- Risk: H (data). Safe: Careful. Tests: `tests\test_data_transfer.py`.

---

## Entry point

### main.py (4,746 lines)
- Purpose: Application entry point and UI shell. `run_startup_diagnostics` 275, `get_ui_settings_path` 318, `create_tabs_content` 953, `get_preview_size_for_bounds` 1363 (only sizing source), `build_ui` 1575, `drain_ui_callback_queue` 1687 (every 15 ms), `poll_display_bounds_changes` 4666 (every 2 s), `handle_app_close` 4713, `--prepare-update` entry 4741–4742.
- Imports: most modules above.
- Risk: H. Safe: Careful. See [MAIN_MAP.md](./MAIN_MAP.md).

---

## Tests and scripts (not shipped)

| File | Purpose | Notes |
|---|---|---|
| tests\test_auto_update.py | Update feed tests | |
| tests\test_data_transfer.py | Backup/import tests | |
| tests\test_licensing.py | Licence rules | |
| tests\test_mirror_bible_columns.py | Bible column layout (about 30 tests) | |
| tests\test_native_display.py | Old native display tests | Possibly stale: imports `mirror` for a removed `native_display` module. Not run. |
| tests\test_obs_secondary_display.py | OBS display tests | |
| tests\test_song_parts.py | Song parts | |
| tests\test_spell_check.py | Spell check | |
| tests\test_verse_chords.py | Chord placement | |
| tests\test_video_loop.py | Video loop | |
| tests\test_windows_update.py | Update preparation | |
| reliability_smoke_test.py | Strong's translation smoke test (`run_strongs_translation_tests` 24, `main_cli` 77) | Root-level script |
| ui_reliability_smoke_test.py | UI smoke test (`run_ui_smoke_test` 324, `main_cli` 709) | Root-level script |
| scripts\convert_to_song_pack.py | Song pack converter (`main` 144) | Dev tool |
| scripts\import_ewsx_library.py | EWSX import (`import_songs` 198, `main` 253) | Dev tool |

Run unit tests with:
`& "C:\PewVista Presenter\.venv\Scripts\python.exe" -m unittest discover -s tests`

---

## Unverified items

- Top-level imports for most modules marked "expected" or "unverified" have not been traced.
- Risk levels are assessments based on what each module controls, not measured defects.

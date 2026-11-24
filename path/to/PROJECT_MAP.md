# PewVista Presenter: Project Map

Audience: local coding models (Qwen-7B-32K) and humans.
Source of truth: the code in `C:\PewVista Presenter`. Line numbers were checked against the source. Items marked **(unverified)** were not checked.

## 1. Project overview

- Windows desktop church presentation app (Python 3, Tkinter UI, Pillow rendering, SQLite storage).
- Tabs: Library (songs), Bible reader and Add Bible, Translation, Display, Preparation, Welcome (notes and birthdays), Members.
- Secondary screen output goes through OBS (`SECONDARY_BACKEND_OBS`, mirror.py ~60). OBS is the only working backend. The SEB secondary screen has **no output yet**.
- Licensing: 15-day trial, 30-day offline grace, 1 device (licensing.py 52-54). Payments go through Paystack.
- Auto-update via `latest.json` and signed update archives.

## 2. Main entry point

- File: `main.py` (4746 lines).
- `build_ui()` at main.py 1575 builds the whole UI and returns the root window.
- Entry block at main.py 4741-4746:
  - If `sys.argv` is `--prepare-update <a> <b>`, it calls `windows_update.run_elevated_preparation` and exits.
  - Otherwise it runs `app = build_ui()` then `app.mainloop()`.

## 3. Project structure (top level)

| Group | Files |
|---|---|
| Entry | `main.py` |
| Tabs (UI) | `tab_library.py`, `tab_display.py`, `tab_bible.py`, `tab_add_bible.py`, `tab_translation.py`, `tab_preparation.py`, `tab_welcome.py` |
| Display | `mirror.py`, `obs_secondary_display.py`, `overlay_layout.py`, `display_bridge.py`, `video_loop.py` |
| Data | `secure_db.py`, `members.py`, `data_transfer.py`, `app_paths.py` |
| Licensing | `licensing.py`, `paystack_license_server.py`, `music_licensing.py` |
| Updates | `auto_update.py`, `windows_update.py`, `update_signing.py` |
| Services and utilities | `printer.py`, `spell_check.py`, `grammar_check.py`, `perf_logging.py`, `text_size_picker.py`, `background_picker.py` |
| Diagnostics | `reliability_smoke_test.py`, `ui_reliability_smoke_test.py` |
| Tests | `tests\` (7 test modules) |
| Scripts | `scripts\import_ewsx_library.py`, `scripts\convert_to_song_pack.py` |
| Bundled | `Resourses\obs_portable\` (third-party, do not edit), `Resourses\grammar\` (LanguageTool) |
| Runtime data | `Data\` (see DATABASE_MAP.md) |

Sizes (lines, verified): see FILE_RISK_MATRIX.md.

## 4. Startup flow (summary)

1. Process start: `main.py` module import. Imports tabs, services, `licensing`, `auto_update`.
2. `build_ui()` (main.py 1575):
   - `ensure_process_dpi_awareness` (1273) and `get_preferred_display_bounds` (1295).
   - Load UI settings (`load_ui_settings` 366) and apply theme and fonts (`apply_theme` 1160, `apply_font_settings` 1197).
   - `require_terms_acceptance` (1474) and licence check (`licensing.get_license_status()` at 1626).
   - Build tabs via `create_tabs_content` (953) and the tab `build_*` functions.
   - Background starts: `licensing.start_background_refresh` (~1740), `run_startup_diagnostics()` (~1714), `drain_ui_callback_queue` loop (1687, every 15 ms), `poll_display_bounds_changes` (4666, every 2 s), `DataHealthBackup` task (5 s after start, main.py ~4708).
   - Delayed UI work: update check `root.after(4000)` (~3215), licence expiry reminder `root.after(4000)` (~3239), secondary-output prewarm `root.after(1500)` (~3340), service recall `root.after(180)` (~3578).
   - Close handler `handle_app_close` (4713) is installed as the `WM_DELETE_WINDOW` protocol.
3. `app.mainloop()` (main.py 4746).

Details: MAIN_MAP.md and WORKFLOWS.md.

## 5. UI modules

| File | Lines | Key definitions (verified line) |
|---|---|---|
| tab_library.py | 2613 | `build_library_tab` 699; `load_all_songs` 388 (reads DB every call); `save_song_record` 594; `delete_song_record` 634; `build_chord_word_lines` 555; `import_song_packs` 339 |
| tab_display.py | 1960 | `build_display_tab` 85; `preload_bible_payloads` 28; `should_render_bible_columns_in_display_details` 73 |
| tab_bible.py | 1043 | `build_bible_reader_tab` 101; `discover_cached_bible_sources` 18 |
| tab_add_bible.py | 1172 | `build_bible_tab` 38 |
| tab_translation.py | 2001 | `build_translation_tab` 1341; `build_full_word_directory` 1244; `acquire_build_lock` 746; `run_with_build_lock` 794 |
| tab_preparation.py | 1415 | `build_preparation_tab` 39 |
| tab_welcome.py | 2056 | `build_welcome_tab` 375; `save_welcome_note` 138; `delete_welcome_note` 169; `load_welcome_notes` 121 |

## 6. Controller modules

Controllers own display state and rendering. They are not separate files in most cases.

| Controller | File | Line |
|---|---|---|
| `MirrorDisplayController` | mirror.py | 261 |
| `ObsSecondaryDisplayController` | obs_secondary_display.py | 1247 |
| `SecondaryStateServer` (local HTTP, `/state.json` route at 1016) | obs_secondary_display.py | 884 |
| `SpellCheckController` | spell_check.py | 160 |
| `LoopingVideoReader` | video_loop.py | 43 |
| `PreparedUpdate` | windows_update.py | 145 |

## 7. Database modules

| File | Role | Key definitions |
|---|---|---|
| secure_db.py | Encrypted SQLite wrapper for members (DPAPI machine key) | `connect` 246; `ensure_encrypted` 362; `machine_key` 140; `rekey_to_password` 331; `MembersLockedError` 58 |
| members.py | Members table | `CREATE TABLE IF NOT EXISTS members` at 41; `open_members_popup` |
| display_bridge.py | Display queue JSON and service DB | `save_service_entry` 816; `service_entries` 108; `service_info` 129 |
| data_transfer.py | Backup, export, import | `import_database_archive` 1458 (destructive); `export_service_days_archive` 1275; `DATABASES` list at 26-29 |
| app_paths.py | Paths, branding, installation | `get_app_data_path` 81; `get_branding_settings` 140; `save_branding_settings` 157 |

Details: DATABASE_MAP.md.

## 8. Service modules

| File | Role | Key definitions |
|---|---|---|
| printer.py | Windows printing | `list_installed_printers` 69; `build_print_sections_from_queue` 189; `print_sections_to_printer` 518; `open_print_popup` 734 |
| spell_check.py | Spelling and grammar | `SpellingEngine` 66; `SpellCheckController` 160 |
| grammar_check.py | LanguageTool client | `GrammarEngine` (local server, socket/subprocess/urllib) |
| perf_logging.py | Timing and error logs | `log_timing` 90; `log_error` 107; `log_exception` 121 |
| music_licensing.py | Music licence settings (`music_licenses.json`) | `load_music_license_settings` 60; `save_music_license_settings` 82; `format_music_license_attribution` 36 |
| auto_update.py | Update check | `check_due` 71; `check_for_update` 109 |
| windows_update.py | Prepare and launch update | `prepare_update_archive` 176; `launch_prepared_update` 258; `run_elevated_preparation` 280; `is_protected_update_path` 158 |
| update_signing.py | Sign and verify update ZIP | `sign_update_archive` 139; `verify_update_archive` 163 |

## 9. Device modules

| File | Role | Key definitions |
|---|---|---|
| printer.py | Printers | see section 8 |
| video_loop.py | Looping video reader for previews and displays | `LoopingVideoReader` 43 |
| mirror.py | Secondary output selection and state | `get_secondary_output_backend` 67; `save_secondary_output_backend` (same area) |
| obs_secondary_display.py | OBS portable install, websocket, window | `create_obs_secondary_mirror_window` 2862; OBS paths at 1562 (websocket config) |
| licensing.py | Machine ID | `get_machine_id` 214 |

## 10. File dependency tree (import level)

```
main.py
 +-- tab_add_bible, tab_bible, tab_display, tab_library, tab_preparation, tab_translation, tab_welcome
 +-- members, mirror, obs_secondary_display, overlay_layout, display_bridge, data_transfer, app_paths
 +-- printer, spell_check, windows_update, music_licensing, perf_logging, licensing, auto_update

tab_library    -> display_bridge, background_picker, overlay_layout, app_paths, music_licensing, perf_logging, video_loop
tab_display    -> display_bridge, perf_logging, overlay_layout, music_licensing, tab_library
tab_bible      -> background_picker, display_bridge, overlay_layout, tab_translation, app_paths
tab_welcome    -> display_bridge, background_picker, members, overlay_layout, text_size_picker, video_loop, app_paths
tab_preparation-> display_bridge, background_picker, text_size_picker, overlay_layout, app_paths, perf_logging, video_loop
tab_translation-> app_paths
mirror         -> obs_secondary_display, overlay_layout, music_licensing, perf_logging, video_loop, app_paths
obs_secondary  -> licensing (get_watermark_text), overlay_layout, app_paths, perf_logging
display_bridge -> app_paths, music_licensing (normalize_license_provider)
members        -> secure_db, app_paths
secure_db      -> (no project imports in this pass)
data_transfer  -> secure_db (as sqlite3), app_paths
spell_check    -> app_paths, grammar_check, perf_logging
grammar_check  -> app_paths
perf_logging   -> app_paths
music_licensing-> app_paths
background_picker -> app_paths
windows_update -> update_signing (verify_update_archive); data_transfer (lazy, inside functions)
auto_update    -> app_paths
licensing      -> app_paths
paystack_license_server -> licensing (server imports licensing, not the reverse)
```

Notes:
- Imports inside functions (lazy) are not fully traced. `windows_update` imports `data_transfer` inside functions at 53 and 115. `tab_display` imports `display_bridge` inside a function at 1787.
- No top-level import cycle was found among project modules in this pass.

## 11. Important global variables

- `main.py`: `app_state` dict (includes `"closing"` flag, set at 4713+); `active_background_tasks` and `background_task_lock` (cleared at close); `spell_checker`, `mirror_controller`, `root` (created in `build_ui`).
- `licensing.py`: `TRIAL_DAYS = 15` (52), `OFFLINE_GRACE_DAYS = 30` (53), `MAX_DEVICES = 1` (54), `LIVE_PRICING_CACHE_FILE` (66), `LICENSE_FILE_NAME` (71).
- `mirror.py`: `SECONDARY_BACKEND_OBS` (~60), `DEFAULT_BACKGROUND_PATH`.
- `app_paths.py`: `PRODUCT_NAME`.
- `data_transfer.py`: `DATABASES` (26-29).
- `obs_secondary_display.py`: `OBS_INSTALLER_RELATIVE_PATH`, `OBS_PORTABLE_DIR_RELATIVE_PATH`, `OBS_PORTABLE_ZIP_RELATIVE_PATH`, settings file `obs_secondary_settings.json` (63).
- `overlay_layout.py`: `SECONDARY_LAYOUT_SIZE_BOOST` (imported by tab_library).
- `tab_library.py` / `printer.py` / `windows_update.py`: module constants not listed in this pass **(unverified)**.

## 12. Key classes

- `MirrorDisplayController` (mirror.py 261)
- `ObsSecondaryDisplayController` (obs_secondary_display.py 1247)
- `SecondaryStateServer` (obs_secondary_display.py 884)
- `PaystackLicenseService` (paystack_license_server.py 120)
- `LicenseStatus` (licensing.py 160), `LicenseCapabilities` (85), `LicenseError` (80)
- `SpellingEngine` (spell_check.py 66), `SpellCheckController` (160)
- `LoopingVideoReader` (video_loop.py 43)
- `PreparedUpdate` (windows_update.py 145)
- `SIZE` (printer.py 15), `DOCINFOW` (printer.py 26) (ctypes structs)
- `RECT` (main.py 50), `MONITORINFO` (main.py 67) (ctypes structs)
- `MembersLockedError` (secure_db.py 58)
- `UpdateSignatureError` (update_signing.py 38)

## 13. Key functions

- Startup: `build_ui` (main.py 1575), `create_tabs_content` (953), `apply_theme` (1160), `require_terms_acceptance` (1474).
- Display geometry: `get_preview_size_for_bounds` (main.py 1363), `fit_overlay_layout` (overlay_layout.py 1027), `render_overlay_image` (1184), `render_bible_columns_overlay` (1418), `encode_png_bytes` (1791).
- Save and queue: `save_service_entry` (display_bridge.py 816), `upsert_display_queue_item` (display_bridge.py).
- Licence: `get_license_status` (licensing.py 332), `install_token` (413), `create_paystack_checkout` (501), `refresh_license` (532), `verify_paystack_reference` (1236), `check_paystack_connection` (1312).
- Update: `check_for_update` (auto_update.py 109), `prepare_update_archive` (windows_update.py 176), `verify_update_archive` (update_signing.py 163).
- Backup: `import_database_archive` (data_transfer.py 1458, destructive), `export_service_days_archive` (1275).
- Secure DB: `connect` (secure_db.py 246), `ensure_encrypted` (362).

## 14. Current technical debt

- `main.py` is 4746 lines. `build_ui` alone is about 3,100 lines (1575 to ~4700) with nested closures.
- `load_all_songs()` (tab_library.py 388) re-reads the DB on every call.
- Chords are stored as character offsets (`verse_chords_json`). Lyric edits can misplace them.
- Several files exceed 1,500 lines: obs_secondary_display.py (2905), tab_library.py (2613), tab_welcome.py (2056), tab_translation.py (2001), tab_display.py (1960), mirror.py (1945), overlay_layout.py (1804), data_transfer.py (1775).
- Two overlay-related code paths (overlay layout and OBS window) are large and hard to test.
- `tests\test_native_display.py` imports `mirror` symbols that may be stale **(unverified; test suite not run)**.
- Native SEB display output is not implemented.

## 15. Areas safe to modify

- Pure helpers with no UI or DB side effects: `text_size_picker.py`, `background_picker.py`, `perf_logging.py`.
- Tests and scripts under `tests\` and `scripts\`.
- Strings and labels in tabs (verify the UI still builds).

## 16. Areas that must not be modified without review

- `main.py` startup and close handler (`build_ui` 1575, `handle_app_close` 4713).
- `licensing.py` and `paystack_license_server.py` (licence rules, Paystack, signing).
- `secure_db.py` and `members.py` (encrypted members DB).
- `data_transfer.py` (destructive import at 1458).
- `windows_update.py` and `update_signing.py` (update path and protected paths).
- `display_bridge.py` (live display queue and service DB).
- `app_paths.py` (branding and install identity).
- `obs_secondary_display.py` and `mirror.py` (OBS integration).
- `Resourses\obs_portable\` (third-party, do not edit).

## 17. Installed copy vs developer workspace

Two installs run on the same PC. Never connect them.

| | Developer workspace | Installed copy |
|---|---|---|
| Folder | `C:\PewVista Presenter` | `C:\Program Files\The Light Ministries\PewVista.exe` |
| Data | `C:\PewVista Presenter\Data` | `C:\ProgramData\The Light Ministries` |
| OBS WebSocket port | 4456 | 4455 |
| OBS portable | `Resourses\obs_portable` | `%LOCALAPPDATA%\PewVista\...` |

Do not read or modify the installed copy's data, OBS instance, or processes from the developer workspace.

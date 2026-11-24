# PewVista Presenter: FILE_RISK_MATRIX

Sizes are line counts from `[IO.File]::ReadAllLines`. Risk levels are judgment-based on blast radius, not measured defects.

- **Critical**: breaks startup, data, licensing, or updates if wrong.
- **High**: breaks a whole feature or the display output.
- **Medium**: breaks one feature in isolation.
- **Low**: tests, helpers, or scripts.

Modification safety: **Safe** (isolated, low fan-in), **Careful** (change with regression tests), **Restricted** (read the architecture docs first).

"Depends on" lists verified top-level imports. "Not traced" means the imports were not checked in this pass; see PROJECT_MAP.md.

## Critical

| File | Lines | Depends on (top-level) | Modification safety | Recommended testing |
|---|---|---|---|---|
| main.py | 4746 | about 21 project modules | Restricted (nested closures in `build_ui` 1575) | Full-system: launch, every tab, close, display |
| licensing.py | 1482 | app_paths | Restricted (trial, grace, token, Paystack) | tests\test_licensing.py plus manual trial and activation |
| data_transfer.py | 1775 | secure_db (as sqlite3) | Restricted (`import_database_archive` 1458 is destructive) | tests\test_data_transfer.py, run against a copy of Data |
| secure_db.py | 420 | not traced (DPAPI machine key) | Restricted (encrypted members DB) | Members open and save; plaintext migration path |
| display_bridge.py | 1232 | app_paths, music_licensing | Restricted (queue JSON and service.db) | Display queue round trip; service save and recall |
| windows_update.py | 308 | update_signing; lazy data_transfer | Restricted (protected paths) | tests\test_windows_update.py; never test against the installed copy |

## High

| File | Lines | Depends on (top-level) | Modification safety | Recommended testing |
|---|---|---|---|---|
| mirror.py | 1945 | obs_secondary_display, overlay_layout, music_licensing, perf_logging, video_loop, app_paths | Restricted | Enable and disable sub-display; OBS port 4456 in dev |
| obs_secondary_display.py | 2905 | licensing (get_watermark_text), overlay_layout, app_paths, perf_logging | Restricted | tests\test_obs_secondary_display.py; display smoke test |
| overlay_layout.py | 1804 | not traced | Restricted (shared by Library, Display, secondary) | Render a song, a Bible verse, and a multi-column Bible overlay |
| tab_library.py | 2613 | display_bridge, background_picker, overlay_layout, app_paths, music_licensing, perf_logging, video_loop | Careful | Song CRUD, import, chord rendering |
| tab_display.py | 1960 | display_bridge, perf_logging, overlay_layout, music_licensing, tab_library | Careful | Queue actions, Bible column overlay |
| tab_welcome.py | 2056 | display_bridge, background_picker, members, overlay_layout, text_size_picker, video_loop, app_paths | Careful | Welcome notes, members popup |
| tab_translation.py | 2001 | app_paths | Careful | Build lock, directory build |
| tab_preparation.py | 1415 | display_bridge, background_picker, text_size_picker, overlay_layout, app_paths, perf_logging, video_loop | Careful | Service build, print preview |
| members.py | 856 | secure_db, app_paths | Careful | Members CRUD; encrypted round trip |
| paystack_license_server.py | 422 | licensing | Careful (separate deployable) | Webhook signature, activate, deactivate |
| auto_update.py | 211 | app_paths | Careful | tests\test_auto_update.py |
| update_signing.py | 211 | not traced | Careful (key handling) | Sign and verify round trip |

## Medium

| File | Lines | Depends on (top-level) | Modification safety | Recommended testing |
|---|---|---|---|---|
| tab_bible.py | 1043 | background_picker, display_bridge, overlay_layout, tab_translation, app_paths | Careful | Bible reader navigation |
| tab_add_bible.py | 1172 | app_paths | Careful | Bible import formats |
| printer.py | 1356 | not traced | Careful | Print preview pagination |
| spell_check.py | 760 | app_paths, grammar_check, perf_logging | Careful | tests\test_spell_check.py |
| grammar_check.py | 165 | app_paths | Safe | LanguageTool connection |
| video_loop.py | 264 | not traced | Careful | tests\test_video_loop.py |
| perf_logging.py | 160 | app_paths | Safe | Log file written |
| app_paths.py | 220 | leaf module | Careful (every path depends on it) | Tests with both dev and installed paths |
| music_licensing.py | 101 | app_paths | Careful | Licence provider normalization |
| background_picker.py | 70 | app_paths | Safe | Background pick |
| text_size_picker.py | 114 | not traced | Safe | Size picker |
| scripts\import_ewsx_library.py | 280 | not traced | Careful (writes library) | Run against a copy |
| scripts\convert_to_song_pack.py | 189 | not traced | Safe | Convert a sample |

## Low

| File | Lines | Notes | Testing |
|---|---|---|---|
| ui_reliability_smoke_test.py | 732 | smoke test | Run after UI changes |
| reliability_smoke_test.py | 95 | smoke test | Run after UI changes |
| tests\test_mirror_bible_columns.py | 1966 | test | Run with discovery |
| tests\test_windows_update.py | 1183 | test | Run with discovery |
| tests\test_data_transfer.py | 706 | test | Run with discovery |
| tests\test_obs_secondary_display.py | 446 | test | Run with discovery |
| tests\test_spell_check.py | 378 | test | Run with discovery |
| tests\test_licensing.py | 329 | test | Run with discovery |
| tests\test_verse_chords.py | 128 | test | Run with discovery |
| tests\test_video_loop.py | 105 | test | Run with discovery |
| tests\test_auto_update.py | 100 | test | Run with discovery |
| tests\test_native_display.py | 93 | imports `mirror` symbols; may be stale **(unverified)** | Run, and fix if broken |
| tests\test_song_parts.py | 78 | test | Run with discovery |

Test command: `& "C:\PewVista Presenter\.venv\Scripts\python.exe" -m unittest discover -s tests` (not run in this pass).

Excluded from the matrix: `.venv`, `path\to\`, `Resourses\obs_portable\...` (third-party), `Resourses\grammar\...`.

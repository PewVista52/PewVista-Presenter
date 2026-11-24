# PewVista Presenter: Architecture Map (for smaller AI models)

Read this first. It tells you where things live and what must not break.

## 0. Rules you must follow

1. Dev workspace is `C:\PewVista Presenter`. Dev data is `C:\PewVista Presenter\Data`. Dev OBS WebSocket port is `4456`.
2. Installed customer copy is `C:\Program Files\The Light Ministries\PewVista.exe`. Its data is `C:\ProgramData\The Light Ministries`. Its OBS port is `4455`. Never read, write, stop, or connect to the installed copy from dev work.
3. Database changes are additive only: `CREATE TABLE IF NOT EXISTS`, PRAGMA checks, `ALTER TABLE ... ADD COLUMN`. Never drop tables or songs. Use `contextlib.closing` for connections.
4. There is one screen-size source: `get_preview_size_for_bounds` in `main.py`. Do not add another size calculation.
5. The secondary display is OBS-only. There is no built-in output window. Do not build one unless asked.
6. Update `OPERATING_MANUAL.txt` in the same change for any user-facing behavior change. Use US spelling.
7. Do not build installers or publish releases unless the user explicitly asks.
8. Measure before claiming a performance fix works.
9. Test command: `& "C:\PewVista Presenter\.venv\Scripts\python.exe" -m unittest discover -s tests`. Single file: add `-p "test_name.py"`. `python -m unittest tests.x` fails because `tests` is not a package.
10. Do not run `compileall .` on the repo root. It fails on `.venv` third-party code. Compile root files by name.

## 1. Entry point and shared state

- `main.py` (~4,700 lines) is the entry point. It builds the Tk window, creates the tabs, and runs service workflows.
- Tabs receive a `context` dict. `shared_context` is built near line 967. `extra_context` (~lines 3409–3418) adds `mirror_controller` and `get_preview_size`.
- Common context keys: `get_preview_size`, `get_display_bounds`, `display_font_family`, `display_font_style`, `selected_font_size`, `mirror_controller`.
- `drain_ui_callback_queue` runs every 15 ms (~lines 1692–1711). Worker threads post UI work through it. Only the main thread touches Tk.
- `poll_display_bounds_changes` runs every 2 s (~lines 4667–4706). It acts only when the monitor layout changes.
- Helper functions in `main.py`: `load_ui_settings` (~366), `save_ui_settings` (~381), `get_ui_font_set` (~488), `get_window_work_area` (~1247), `get_preferred_display_bounds` (~1295), `get_preview_size_for_bounds` (~1363), `get_release_version` (~1529).

## 2. Single screen-size source

- `get_preview_size_for_bounds(display_bounds)` (`main.py` ~1363–1377) keeps the monitor aspect ratio.
- It fits within `MIRROR_PREVIEW_WIDTH x MIRROR_PREVIEW_HEIGHT` = 360 x 203 (`main.py` ~265–266).
- It clamps to a minimum of 180 x 100.
- Users: Library and Display sub-displays (through the `get_preview_size` context key), and the secondary output path (~3330).

## 3. Tabs (UI modules)

Each tab is a `tab_*.py` file with a `build_*_tab(tab_frame, context)` function. Each tab checks whether it is selected and skips periodic work when hidden. Pattern: `notebook.nametowidget(notebook.select()) == tab_frame`.

| File | Builder | Role |
|---|---|---|
| `tab_welcome.py` | `build_welcome_tab` (~375) | Welcome screen, welcome notes (`welcome_notes` table) |
| `tab_add_bible.py` | `build_bible_tab` (~38) | Bible import |
| `tab_bible.py` | `build_bible_reader_tab` (~101) | Bible reader |
| `tab_library.py` | `build_library_tab` (~699) | Song library, lyric editor, Insert Keys chord popup, Library chord sub-display |
| `tab_preparation.py` | `build_preparation_tab` (~39) | Service preparation, GIF and video previews |
| `tab_display.py` | `build_display_tab` (~85) | Display queue, selected-verse view, Display chord sub-display, secondary screen controls |
| `tab_translation.py` | `build_translation_tab` (~1341) | Translation tools and word cache |

Tab activity helpers: `is_preparation_tab_active` (`tab_preparation.py` ~96), `is_library_tab_active` (`tab_library.py` ~742), `is_display_tab_active` (`tab_display.py` ~160).

Known lag sources not yet gated by tab activity: `drain_ui_callback_queue` and `poll_display_bounds_changes`. Their cost is unmeasured.

## 4. Rendering

- `overlay_layout.py` is the shared renderer. Key functions:
  - `render_overlay_image` (~1184): main overlay image.
  - `render_text_fields_overlay` (~1361), `render_bible_columns_overlay` (~1418), `render_bible_columns_frame` (~1649), `render_sectioned_overlay_image` (~1707).
  - `render_scrolling_preview` (~397).
  - `render_sub_display_image` (~899): sub-display image. Used by both sub-displays.
  - `render_chord_lyric_overlay` (~939): draws chords above lyrics with no overlap (measured: 0 px overlap).
  - `fit_chord_overlay_layout` (~863): shrink-to-fit. Uses `CHORD_FIT_MARGIN_RATIO = 0.96`.
  - `fit_overlay_layout` (~1000–1090): general fit. Do not change it when working on chords.
- Shrink rule: measure ink on a layer before it is clipped to the canvas. Measuring after clipping gives wrong sizes.
- Keep the `ImageTk.PhotoImage` on a state dict (for example `sub_display_state["photo"]`). Otherwise Tk garbage-collects it and the image disappears.
- `video_loop.py` provides looping video frames for previews.
- Chord transposition for Insert Keys lives in `tab_library.py` (`transpose_chord_name`). `song_chords.py` was removed as dead code.
- Chord lines: `build_chord_word_lines` (`tab_library.py` ~555) returns `(word, chord)` pairs per line.

## 5. Secondary display output

- `mirror.py` owns the "Activate Secondary Screen" checkbox. Its variable is `mirror_controller.enabled_var` (`mirror.py` ~300–301; checkbox ~882; `handle_secondary_toggle` ~1905–1913).
- The Display tab sub-display shows and hides with that variable. Do not add a second control.
- The built-in output window is disabled (`mirror.py` ~61). OBS is the only backend (`SECONDARY_BACKEND_OBS`).
- `obs_secondary_display.py` serves overlay state and drives the OBS browser source (~1322 has the isolation note).
- Live output path: tab state -> `display_bridge.py` queue -> `mirror.py` -> `obs_secondary_display.py` -> OBS browser source.

## 6. Display queue and services

- `display_bridge.py`:
  - `get_display_queue_bridge_path` (~27), `get_service_db_path` (~41).
  - `_normalize_queue_item` (~191–253).
  - `load_display_queue_state` (~495), `save_display_queue_state` (~543).
  - `set_display_queue_item_active` (~713): only one item is active at a time.
  - `save_service_entry` (~816), `load_service_entry_by_schedule` (~1108).
- Queue item fields: `title`, `subtitle` (verse label and key, e.g. "Verse 1 [G]"), `verses`, `font_value`, `selected_verse_index`, `source_item_id` (song id for Library items).
- `extract_preview_key` (`tab_display.py` ~398) reads the last bracketed text in `subtitle`.
- Display sub-display helpers (`tab_display.py`): `get_next_queue_item` (~272), `get_sub_display_font_value` (~1234), `get_active_verse_word_lines` (~1255), `refresh_sub_display_panel` (~1275–1317). Next item means next in list order (assumed).

## 7. Data

- Encrypted database through SQLCipher: `secure_db.py` (imports `sqlcipher3.dbapi2`).
- Song library: `tab_library.py`.
  - Path: `get_library_db_path` (~188).
  - Table `songs` (~230). Table `imported_song_pack_songs` (~266).
  - Column `verse_chords_json` holds per-verse lists of `{"at": offset, "chord": name}`. Lyric edits can shift offsets. Known limitation.
  - `load_all_songs` (~388) reads the database on every call. It is called on each Display refresh, so caching is a candidate fix.
- Service DB (`display_bridge.py`): tables `service_entries` (~108) and `service_info` (~129).
- Members DB (`members.py`): table `members` (~41). Path: `get_members_db_path` (~15).
- Welcome notes (`tab_welcome.py`): table `welcome_notes` (~98).
- Licensing server (`paystack_license_server.py`): tables `subscriptions` (~63) and `activated_devices` (~76).
- `data_transfer.py` exports and imports data. `verse_chords_json` is in `_canonical_value`.
- Paths (`app_paths.py`):
  - `get_app_base_path` (~54), `get_app_data_path` (~81).
  - Source run data: `C:\PewVista Presenter\Data`. Installed data: `C:\ProgramData\The Light Ministries`.
  - `get_installation_settings` (~70) reads `installation.json`, which is protected from updates.
  - `get_branding_settings` (~140) reads `branding.json` from the data folder and overrides installation values. `save_branding_settings` (~157) writes it.
  - Default background (~191) and icon (~207).
- Branding (church name, background, icon) is chosen by the end user at install time. Bundled assets are defaults only.

## 8. Licensing and payments

- `licensing.py`:
  - `get_machine_id` (~214), `get_license_file_path` (~232), `get_license_status` (~332), `start_background_refresh` (~571).
  - Pricing: `get_pricing_config` (~755), `get_available_services` (~817), `get_price_text` (~946), `get_paystack_subscribe_url` (~956).
  - Paystack keys: `load_paystack_secret_key` (~1149), `save_paystack_secret_key` (~1166), `load_paystack_payout_bank` (~1187).
- Model: 15-day trial, signed per-PC license, offline use after activation. Offline behavior is not yet tested.
- Services still in development are locked through `get_available_services`.
- `paystack_license_server.py` is the automated Paystack server.
- `music_licensing.py` handles music-licensing provider checks.
- `members.py` manages the members database.

## 9. Updates and release

- `auto_update.py` and `windows_update.py` check and apply updates. Updates must never overwrite user data, `branding.json`, or `installation.json`.
- `update_signing.py` verifies update signatures. `load_or_create_signing_key` is in `licensing.py` (~610).
- Release: only with `publish_github_release.ps1`. It uploads exactly four files: `PewVista-Presenter-Setup.exe`, `PewVista-Presenter-Update-Windows-x64.zip`, `latest.json`, `pricing.json`. With GitHub's two source archives, that is six assets.
- After publishing, delete `dist\releases`, `build\desktop-staging`, and `build\release-package`.

## 10. Supporting modules

- `perf_logging.py`: performance logging.
- `printer.py`: printing.
- `spell_check.py`, `grammar_check.py`: text checking.
- `text_size_picker.py`, `background_picker.py`: picker dialogs.
- `reliability_smoke_test.py`, `ui_reliability_smoke_test.py`: smoke tests. The UI test builds tabs and never enters `mainloop()`. Its shutdown prints a Tk `Variable.__del__` / "main thread is not in main loop" message. That is harness noise.
- `scripts/convert_to_song_pack.py`, `scripts/import_ewsx_library.py`: song library import and conversion.

## 11. Tests (`tests/`)

- `test_auto_update.py`, `test_data_transfer.py`, `test_licensing.py`, `test_mirror_bible_columns.py`, `test_native_display.py`, `test_obs_secondary_display.py`, `test_song_parts.py`, `test_spell_check.py`, `test_verse_chords.py` (8 tests, chord layout and overlap), `test_video_loop.py`, `test_windows_update.py`.
- `test_native_display.py` tests backend selection in `mirror.py`. It does not import a deleted module.
- Last full run: 129 OK, 3 skipped (before the latest sub-display edits, which are not yet covered by the full suite).

## 12. Known open items (read before changing code)

1. Display sub-display is written but not visually verified. Check black background, `#dddddd` text, title and next-line layout, and show/hide with the checkbox.
2. Shrink constants (`0.35`, `0.6`, `0.96`, `SUB_DISPLAY_*`) are estimates, not measurements.
3. `load_all_songs()` is called on every Display refresh. Cache or limit it.
4. Tab lag and output shutter or pause are not measured. Measure in the real output path before changing rendering technology.
5. A PyQt6 layer-based renderer was proposed. PyQt6 is GPL or needs a commercial license, which matters for a paid closed-source product. Decide after measurement.
6. Chord offsets are character positions. Lyric edits can shift chords.
7. Older preview helpers in `tab_library.py` (`resolve_preview_size` ~991, `get_preview_font_value` ~1034, `render_preview_pil_image` ~1251, `fit_preview_text_for_render` ~1338) overlap with the newer renderer. Merge or remove only with tests.
8. Whether the Library font matches `selected_font_size` is unverified.
9. The Qwen model in VS Code chat (`qwen-7b-32k`) has not been confirmed to work.
10. Offline PewVista behavior is untested.

## 13. How to work safely (checklist for a small model)

1. Read the relevant tab file and the matching helper in `overlay_layout.py`. Do not guess function names. Grep for them.
2. Make one focused change. Do not refactor unrelated code.
3. Compile the changed root files by name: `python -m py_compile <file>.py`.
4. Run the focused test file, then the full suite if the change touches shared code.
5. For any GUI change, state that it is not visually verified unless you check it.
6. Update `OPERATING_MANUAL.txt` if the user sees a change.
7. Do not commit secrets. Do not touch installed-copy paths.

## 14. Adding a feature

1. Decide the layer first:
   - Screen content or controls: the tab file (`tab_*.py`).
   - Drawing an image or text on a screen: `overlay_layout.py`. Add a new `render_*` function. Do not change `fit_overlay_layout`.
   - Saved data: add a column with `ALTER TABLE ... ADD COLUMN` guarded by a PRAGMA check, or a new table with `CREATE TABLE IF NOT EXISTS`. Add the column to `data_transfer.py` `_canonical_value` if it must be exported.
   - Output to the secondary screen: add the field to the queue item in `display_bridge.py` `_normalize_queue_item`, then read it in `mirror.py` and `obs_secondary_display.py`.
2. Pass shared values through the `context` dict in `main.py` (`shared_context` ~967 or `extra_context` ~3409). Do not import `main.py` from a tab file.
3. Put any periodic work behind the tab-active check so hidden tabs do no work.
4. Add a focused test in an existing `tests/test_*.py` file. Test pure functions (layout, parsing, normalization). GUI wiring is checked by the UI smoke test and by eye.
5. Update `OPERATING_MANUAL.txt` (section for that tab or menu), US spelling.
6. Run the focused test, then the full suite.

## 15. Editing existing code safely

- Grep for every caller before you rename or change a signature. Example: `grep -n "function_name" *.py tests\*.py`.
- Do not change the meaning of saved fields. Old saved data (queue JSON, `verse_chords_json`, `branding.json`) must still load. Add a fallback instead.
- Do not edit `fit_overlay_layout` for chord or sub-display work. Use `fit_chord_overlay_layout` or `render_sub_display_image`.
- Do not add a second screen-size calculation (Rule 4).
- After an edit, check the file compiles: `python -m py_compile <file>.py`. Then check for leftover broken lines near the edit. A past interrupted edit left a `get_editor_verses` def broken, so re-read the function after every multi-part edit.
- Keep Tk calls on the main thread. Worker threads must post work through `drain_ui_callback_queue`.
- Do not remove a `try/except` around a file or database call unless you know the new path cannot fail. Errors there are logged, not shown as crashes.

## 16. Fault finding (symptom -> where to look)

Start with the logs:
- `C:\PewVista Presenter\Data\ui_errors.log`: exceptions and errors (written by `perf_logging.log_error` and `log_exception`).
- `C:\PewVista Presenter\Data\ui_timing.log`: slow UI steps over 25 ms (`perf_logging.log_timing`).
- Both files rotate when they grow. Check the `.1` backup if the latest file is short.

| Symptom | First place to check |
|---|---|
| App crashes on a tab click | `ui_errors.log` traceback, then the `build_*_tab` in that tab file |
| "name 'x' is not defined" in a GUI path | Not caught by `py_compile` or tests. Check the function's imports and local names. |
| Sub-display is blank | `refresh_sub_display` (Library, `tab_library.py` ~2116) or `refresh_sub_display_panel` (Display, `tab_display.py` ~1275). Check the active item, `selected_verse_index`, and that the PIL image is kept on the state dict. |
| Sub-display does not show or hide | `enabled_var` trace in `tab_display.py` (~1930+) and `handle_secondary_toggle` (`mirror.py` ~1905) |
| Chords are on the wrong words | `verse_chords_json` offsets (Section 7). Lyric edits shift offsets. |
| Chords overlap lyrics | `render_chord_lyric_overlay` and `fit_chord_overlay_layout` (`overlay_layout.py` ~863–939). Re-measure overlap in pixels. |
| Preview size looks wrong | `get_preview_size_for_bounds` (`main.py` ~1363) and `MIRROR_PREVIEW_WIDTH/HEIGHT` (~265) |
| Screen does not update on the secondary display | Check the queue state (`display_bridge.py` `save_display_queue_state` ~543), then `obs_secondary_display.py`. Check that OBS is on port 4456 for dev. |
| Lag, pausing, or shutter | Read `ui_timing.log` first. Then check the always-on work (Section 1) and the tab-active gates (Section 3). Measure before changing. |
| Licensing or activation message | `licensing.py` `get_license_status` (~332). Check the license file path (~232). |
| Paystack error | `load_paystack_secret_key` (~1149), `paystack_license_server.py`. Never print the key into a log. |
| Update does not apply | `auto_update.py`, `windows_update.py`, `update_signing.py`. Check that protected files are skipped. |
| Qwen or AI model error in VS Code | Model setup is outside this code. Check `chatLanguageModels.json` and the API key. Do not put keys in the repo. |

Fault-finding steps:
1. Reproduce with the dev app, not the installed copy.
2. Read the log file for the time of the failure.
3. Grep the function name from the traceback. Read that function and its callers.
4. Make the smallest fix. Add a test if the logic is pure.
5. Re-run the same steps and check the log is clean.

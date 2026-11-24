# PewVista Presenter: AI_CHANGE_GUIDE

Read QWEN_STARTUP_CONTEXT.md first. Risk levels are in FILE_RISK_MATRIX.md.

## 1. Rules before any edit

1. Never connect the dev workspace (`C:\PewVista Presenter`, `Data\`, OBS port 4456) to the installed copy (`C:\Program Files\The Light Ministries`, `C:\ProgramData\The Light Ministries`, port 4455).
2. Do not build installers or publish releases unless the user explicitly asks.
3. If a change affects behaviour, update `OPERATING_MANUAL.txt` in the same change (US spelling).
4. Schema changes must be additive: `CREATE TABLE IF NOT EXISTS`, then `PRAGMA table_info`, then `ALTER TABLE ADD COLUMN`.
5. Never delete or overwrite `branding.json`, `installation.json`, or `Data\`.

## 2. Safe files to modify first

Low coupling, no shared state, easy to revert:

- `grammar_check.py`, `perf_logging.py`, `background_picker.py`, `text_size_picker.py`
- `scripts\convert_to_song_pack.py`
- `tab_add_bible.py` (import formats only; it depends on `app_paths.py`)
- Test files under `tests\`

Verify with the matching test file, then run the app in the dev workspace.

## 3. Files that need regression tests

Run the matching `tests\test_*.py` (`& "C:\PewVista Presenter\.venv\Scripts\python.exe" -m unittest discover -s tests`) before and after the change:

| Change area | Test file |
|---|---|
| Licensing, trial, tokens | tests\test_licensing.py |
| Data import, export, backup | tests\test_data_transfer.py |
| Update check and install | tests\test_windows_update.py, tests\test_auto_update.py |
| OBS secondary display | tests\test_obs_secondary_display.py |
| Mirror and Bible columns | tests\test_mirror_bible_columns.py |
| Spell check | tests\test_spell_check.py |
| Chords and song parts | tests\test_verse_chords.py, tests\test_song_parts.py |
| Video loop | tests\test_video_loop.py |

## 4. Files that need full-system testing

Launch the dev app and check every tab, the secondary display, and close:

- main.py
- licensing.py, paystack_license_server.py
- data_transfer.py
- secure_db.py, members.py
- display_bridge.py
- windows_update.py
- mirror.py, obs_secondary_display.py, overlay_layout.py
- app_paths.py (affects both dev and installed paths)

Also run `ui_reliability_smoke_test.py` after UI changes.

## 5. Files that should not be modified without understanding the architecture

- **main.py**: `build_ui` (1575) holds nested closures. Callbacks run through `drain_ui_callback_queue` (1687). Close sequence is at 4713–4730. Read MAIN_MAP.md first.
- **licensing.py**: trial, 30-day offline grace, one device maximum. Read the licence section of AI_CONTEXT.md first.
- **data_transfer.py**: `import_database_archive` (1458) is destructive.
- **secure_db.py**: the members DB is encrypted with a DPAPI machine key. Changing this can lock out existing data.
- **display_bridge.py**: owns the display queue JSON and `service.db`.
- **windows_update.py**: `PROTECTED_ROOTS` (line 25) and `is_protected_update_path` (158). A wrong change can overwrite user data.
- **mirror.py / obs_secondary_display.py / overlay_layout.py**: shared display output. `overlay_layout.fit_overlay_layout` (1027) is used by Library, Display, and the secondary output.
- **update_signing.py**: signing keys. Do not regenerate or move the key.

## 6. Known pitfalls

- The chord positions are character offsets in `verse_chords_json`. Editing lyrics can misplace chords (`build_chord_word_lines`, tab_library.py 555).
- `load_all_songs()` (tab_library.py 388) reads the database on every call. Do not call it in tight loops.
- The SEB secondary screen has no output yet. Do not assume it works.
- Sub-display visibility follows the "Activate Secondary Screen" checkbox (`mirror_controller.enabled_var`, mirror.py ~300–301), not a separate control.

## 7. Change checklist

1. Identify the file in FILE_RISK_MATRIX.md and its risk level.
2. Read the matching section of MAIN_MAP.md, DATABASE_MAP.md, or WORKFLOWS.md.
3. Make the smallest change.
4. Run the matching test file. For Critical or High files, also run the full-system checks in section 4.
5. Confirm the dev and installed copies are still separate.
6. Update OPERATING_MANUAL.txt if behaviour changed.

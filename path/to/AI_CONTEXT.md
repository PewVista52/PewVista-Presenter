# PewVista Presenter: AI Context

Read this before changing code. Verified against source; **(unverified)** marks anything not checked.

## 1. What the application does

PewVista Presenter is Windows church presentation software. It manages:
- Songs (Library tab) with lyrics and optional chords, imported from song packs or entered by hand.
- Bible reading and Bible import (Bible, Add Bible, Translation tabs).
- A display queue that decides what goes to the screen (Display and Preparation tabs).
- Church members and birthdays (Members popup, Welcome tab).
- Service schedules and service history (`service.db`).
- Printing (printer.py) and a secondary screen (OBS-based).

## 2. Major workflows

- Startup: `main.py` `build_ui()` builds all tabs, then `mainloop()` (see WORKFLOWS.md).
- Song: Library tab loads songs (`load_all_songs` tab_library.py 388), user selects a song, the preview renders via `overlay_layout`, and it is added to the queue with `upsert_display_queue_item` (display_bridge.py).
- Bible: Bible reader lists chapters from the cached source (`discover_cached_bible_sources` tab_bible.py 18). Verses are added to the queue with `append_display_queue_item`.
- Display: Display tab reads the queue (`load_display_queue_state`) and sends the active item to the secondary screen through `MirrorDisplayController` (mirror.py 261) and OBS.
- Save service: `save_service_entry` (display_bridge.py 816) writes the service to `service.db`.
- Licensing: user starts trial or subscribes. Paystack checkout is created by `create_paystack_checkout` (licensing.py 501). The licence server (`paystack_license_server.py`) activates and refreshes tokens. Token is stored as `license.json`.
- Update: `auto_update.check_for_update` (109) reads `latest.json`. The ZIP is verified with `update_signing.verify_update_archive` (163) and staged by `windows_update` (176).

## 3. User journey

1. Install (or run from source). Accept terms (`require_terms_acceptance`, main.py 1474).
2. First run in frozen build may ask for music licence settings (main.py ~3,000+, `open_music_license_settings(first_run=True)`).
3. Trial starts (15 days). Licence status is shown in the UI.
4. User adds songs or imports song packs (`import_song_packs` tab_library.py 339).
5. User builds a service on the Preparation tab, then sends items to the Display tab.
6. Service is saved on close or on save (`save_service_entry`).

## 4. Business rules (verified constants)

- Trial: 15 days (licensing.py 52).
- Offline grace: 30 days (licensing.py 53).
- Devices per licence: 1 (licensing.py 54; `deactivate_this_pc` 556).
- Paystack secret key is read from a file, not hard-coded (`load_paystack_secret_key` 1149). Never commit it.
- Members DB is encrypted with a Windows DPAPI machine key (secure_db.py 140).
- Branding (`church_name`, background, icon) is chosen by the end user at install. `branding.json` overrides `installation.json` (app_paths.py 140, 157). Updates must not touch either.
- Update archives must be signed and verified (update_signing.py 139, 163).
- Release publishing: only via `publish_github_release.ps1`, exactly four files uploaded (six release assets with GitHub's source archives). Do not build or publish unless the user explicitly asks.

## 5. Architecture decisions

- Tkinter UI, one root window. Tabs are built by `build_*_tab` functions called from `build_ui`.
- A UI callback queue (`drain_ui_callback_queue` main.py 1687, every 15 ms) moves work from background threads to the UI thread.
- Background tasks are tracked in `active_background_tasks` and cleared on close.
- Rendering is Pillow-based and shared: `overlay_layout.py` renders the main preview, Library, Display, and the secondary screen.
- Secondary screen is OBS-only. A local state server (`SecondaryStateServer`, obs_secondary_display.py 884, route `/state.json` at 1016) feeds OBS.
- Display queue is a JSON file (`Data\display_queue_bridge.json`), not a DB table.
- Persistence: SQLite for songs, members, service, welcome notes, and JSON for settings and queue.
- Schema changes must be additive: `CREATE TABLE IF NOT EXISTS`, then check `PRAGMA table_info` before `ALTER TABLE ADD COLUMN` (existing pattern in `ensure_library_schema` tab_library.py 219 and `ensure_welcome_note_schema` tab_welcome.py 87).

## 6. Naming conventions (observed)

- Python files: `snake_case`. Tabs use `tab_<name>.py`.
- Functions: `build_<thing>_tab` for tab builders; `load_*`, `save_*`, `delete_*`, `list_*`, `get_*`, `resolve_*`, `parse_*` for data helpers; `_name` for private helpers (e.g., `_init_db`, `_paystack_request`).
- Constants: `UPPER_SNAKE` (`TRIAL_DAYS`, `SECONDARY_BACKEND_OBS`).
- Data files: `snake_case.json` or `.db` in `Data\`.

## 7. Coding standards (observed)

- Docstrings use a "What / Why included / Where used / Returns" pattern (see `handle_app_close`, main.py 4713-4725).
- Comments only where needed.
- Database access: `secure_db` for members; plain `sqlite3` for `display_bridge` and library. `data_transfer` imports `secure_db as sqlite3` (data_transfer.py 13).
- Logging via `perf_logging.log_exception` / `log_error` / `log_timing`.
- Use `root.after(...)` for UI timers, never `time.sleep` on the UI thread.
- **(unverified)**: formatting rules and linter config (no config file checked in this pass).

## 8. Database structure (summary)

Full detail: DATABASE_MAP.md.

- `Data\library.db`: songs and Bible-related tables.
- `Data\members.db`: `members` table (encrypted, `members.py` 41).
- `Data\service.db`: `service_entries` (display_bridge.py 108), `service_info` (129).
- `Data\welcome_note.db`: welcome notes.
- `Data\display_queue_bridge.json`: current queue.
- `Data\bible_settings.json`, `Data\obs_secondary_settings.json`, `Data\ui_settings.json`, `Data\music_licenses.json`.
- `Data\branding.json`, `installation.json` (app-data root).
- `license.json`, `live_pricing.json`, `paystack_config.json` (paths in licensing.py).

## 9. Known issues

- SEB secondary screen has no output (user note).
- `load_all_songs()` reads the DB on every call (tab_library.py 388).
- Chord offsets break when lyrics change (tab_library.py 555).
- `main.py` is 4746 lines; `build_ui` is about 3,100 lines of nested closures.
- Large files: obs_secondary_display.py (2905), tab_library.py (2613), tab_welcome.py (2056), tab_translation.py (2001), tab_display.py (1960), mirror.py (1945), overlay_layout.py (1804), data_transfer.py (1775).
- Test suite not run in this pass. `tests\test_native_display.py` may be stale **(unverified)**.
- `import_database_archive` (data_transfer.py 1458) is destructive; check callers before changing.

## 10. Future roadmap

- Native secondary display output (replace OBS). Undecided; options include PyQt6 (GPL or commercial licence). Not started.
- SEB secondary screen output (in progress, not finished).

## 11. Rules for AI assistants

- Do not connect the developer workspace to the installed copy's data (`C:\ProgramData\The Light Ministries`), OBS, or ports (dev uses 4456, installed uses 4455).
- Do not stop the installed app's `PewVista.exe` or its `obs64.exe`.
- Update `OPERATING_MANUAL.txt` whenever a user-visible feature changes (US spelling).
- Do not build installers or publish releases unless the user explicitly asks.
- Read `QWEN_STARTUP_CONTEXT.md` and `FILE_RISK_MATRIX.md` before editing high-risk files.

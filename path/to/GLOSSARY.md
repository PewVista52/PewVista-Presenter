# GLOSSARY.md

Terms used in the PewVista code, UI, and docs. Code names are the exact identifiers.

---

## Application terms

- **PewVista**: Windows church presentation software. Not a mobile livestream app.
- **Dev workspace**: the source copy at `C:\PewVista Presenter`. Data in `Data\`.
- **Installed copy**: the customer install at `C:\Program Files\The Light Ministries\PewVista.exe`. Shared data in `C:\ProgramData\The Light Ministries`.
- **Data folder**: where databases and settings live. See `get_app_data_path` (app_paths.py 81).
- **Branding**: church name, background, and icon. Stored in `branding.json`. Chosen by the end user at install.
- **Operating Manual**: in-app help (Help > Operating Manual), file `OPERATING_MANUAL.txt`. Must be updated with any feature change.

---

## Screen terminology

- **Main window**: the Tk window built by `build_ui` (main.py 1575).
- **Tab**: a notebook page. Tabs include Welcome, Library, Translation, Bible, Preparation, Display.
- **Preview**: the small preview in the UI. Sized by `get_preview_size_for_bounds` (main.py 1363).
- **Secondary screen**: the second monitor output. OBS is the only backend. Turned on with **Activate Secondary Screen**.
- **Sub-display**: the Display tab's view of the secondary screen. Follows the same checkbox.
- **Overlay**: the rendered text or image. Made by `render_overlay_image` (overlay_layout.py 1184).
- **Fit**: the layout step that sizes text to a screen. `fit_overlay_layout` (overlay_layout.py 1027).
- **Active item**: a queue item currently shown on the secondary screen. Set by `set_display_queue_item_active` (display_bridge.py 713).

---

## Song terminology

- **Song**: a record in the songs DB. Loaded by `load_all_songs` (tab_library.py 388).
- **Verse / part**: a section of a song. Handled by `tests\test_song_parts.py` logic.
- **Chord**: a chord marker in a song. Stored as character offsets in `verse_chords_json`.
- **Transpose**: moving a chord up or down a key. `transpose_chord_name` (tab_library.py).
- **Chord line**: a line of chords over lyrics. `build_chord_lines` (removed as dead code; chord lines are handled in `tab_library.py`).

---

## Bible terminology

- **Translation**: a Bible version. Cached sources are found by `discover_cached_bible_sources` (tab_bible.py 18).
- **Bible column**: a multi-column Bible layout. `render_bible_columns_overlay` (overlay_layout.py 1418).
- **Strong's number**: a word-study code. Used in the Translation tab (`build_translation_tab` 1341 in tab_translation.py).

---

## Church terminology

- **Service**: one scheduled church gathering. Saved to `Data\service.db`.
- **Service day**: a date with one or more services. Exported by `export_service_days_archive` (data_transfer.py 1275).
- **Preparation**: the running order for a service. Tab: `tab_preparation.py`.
- **Welcome notes**: welcome text and birthday text shown at the start of a service. Tab: `tab_welcome.py`.
- **Member**: a church member record in the members DB. Encrypted (see `secure_db`).
- **Queue**: the ordered list of items to show. Stored in `Data\display_queue_bridge.json`.

---

## Licensing terminology

- **Trial**: 15 days of use from first start (licensing.py 52–69).
- **Offline grace**: 30 days the app works without contacting the server (licensing.py 52–69).
- **Device limit**: `MAX_DEVICES = 1`. One PC per licence.
- **Token**: a signed licence file. Checked by `verify_token` (licensing.py 274).
- **Machine ID**: a PC identifier. `get_machine_id` (licensing.py 214).
- **Subscription**: a recurring Paystack plan. Activated by `activate_subscription` (licensing.py 485).
- **Watermark**: text added to output for unlicensed use. `get_watermark_text` (licensing.py 592).
- **Payout bank**: church or owner bank details from the Paystack config. `load_paystack_payout_bank` (licensing.py 1187).

---

## Update terminology

- **Feed**: the online list of releases (`latest.json`). Read by `fetch_feed` (auto_update.py 87).
- **Update archive**: the ZIP that replaces app files. Built by `run_release_build` (windows_update.py 95).
- **Signature**: proof an archive is genuine. `verify_update_archive` (update_signing.py 163).
- **Protected path**: a path an update must never change. `PROTECTED_ROOTS` (windows_update.py 25).

---

## Internal code terminology

- **Tk thread**: the UI thread. Only it may touch widgets.
- **UI callback queue**: work posted from other threads, run by `drain_ui_callback_queue` (main.py 1687, every 15 ms).
- **Bounds poll**: monitor-change check, `poll_display_bounds_changes` (main.py 4666, every 2 s).
- **Context dict**: the `context: dict[str, object]` passed to each `build_*_tab` function. Holds shared state and callbacks.
- **Bridge**: `display_bridge.py`. The queue and service DB layer.
- **secure_db**: encrypted SQLite wrapper. `data_transfer.py` imports it under the name `sqlite3`.
- **Smoke test**: a script that exercises the UI or Strong's logic. `ui_reliability_smoke_test.py`, `reliability_smoke_test.py`.
- **Layering**: base (`app_paths`, `perf_logging`), shared (`overlay_layout`, `update_signing`), middle (`mirror`, `licensing`, and others), top (`main`). See [DEPENDENCY_GRAPH.md](./DEPENDENCY_GRAPH.md).

---

## Unverified items

- Exact layout of `context` keys used by each tab. Verify in source.

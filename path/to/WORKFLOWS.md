# PewVista Presenter: WORKFLOWS

Verified line numbers from source. **(unverified)** marks steps not traced in full.

## 1. Startup sequence

```
main.py entry (4741)
  -> ensure_process_dpi_awareness (1273)
  -> load_ui_settings (366)
  -> build_ui (1575)
       -> run_startup_diagnostics (275)
       -> require_terms_acceptance (1474)
       -> create_tabs_content (953)
            -> build_library_tab (tab_library.py 699)
            -> build_display_tab (tab_display.py 85)
            -> build_preparation_tab (tab_preparation.py 39)
            -> build_bible_reader_tab (tab_bible.py 101)
            -> build_bible_tab (tab_add_bible.py 38)
            -> build_translation_tab (tab_translation.py 1341)
            -> build_welcome_tab (tab_welcome.py 375)
            -> members popup (members.py)
       -> licensing.get_license_status (call at 1626)
       -> licensing.start_background_refresh (call at 1740)
       -> drain_ui_callback_queue loop (1687, 15 ms)
       -> poll_display_bounds_changes loop (4666, 2 s)
       -> DataHealthBackup via start_background_task (nested def at 1742; scheduled at 4708, after 5 s)
       -> WM_DELETE_WINDOW = handle_app_close (4713)
  -> mainloop()
```

Delayed one-shot work after startup:
- Update check: `root.after(4000)` (3215) -> `auto_update.check_due` (71) and `check_for_update` (109).
- Licence expiry reminder: `root.after(4000)` (3239).
- Secondary display prewarm: `root.after(1500, mirror_controller.prewarm_secondary_output)` (3340).
- Service recall: `root.after(180, apply_service_recall_for_selected_schedule)` (scheduled at 3578; defined at 3682).

## 2. Close workflow

```
handle_app_close (4713)
  -> app_state["closing"] = True
  -> clear active_background_tasks
  -> active_background_tasks.clear (4725)
  -> spell_checker.close (4726)
  -> mirror_controller.close (4727)
  -> clear_background_cache (1227, called at 4728)
  -> checkpoint_databases (data_transfer.py 40, called at 4730)
  -> root.destroy()
```

## 3. Song workflow (Library tab)

```
load_all_songs (tab_library.py 388)  reads songs table each call
  -> user selects song
  -> render preview via overlay_layout (fit_overlay_layout 1027, render_overlay_image 1184)
  -> add to queue: display_bridge.upsert_display_queue_item
  -> display_queue_bridge.json written
```

Import: `import_song_packs` (339) -> `parse_song_pack` (285) -> `songs` + `imported_song_pack_songs`.
Save/delete: `save_song_record` (594), `delete_song_record` (634).

Chord display: `build_chord_word_lines` (555), `transpose_chord_name` (535). Chord values are character offsets in `verse_chords_json`. Editing lyrics may misplace chords.

## 4. Bible workflow

```
discover_cached_bible_sources (tab_bible.py 18)  reads cached Bible sources
  -> user chooses book/chapter/verse (build_bible_reader_tab 101)
  -> preview via overlay_layout.render_bible_columns_overlay (1418)
  -> add to queue: display_bridge.append_display_queue_item
```

Import: `build_bible_tab` (tab_add_bible.py 38). Accepted extensions: `.pdf .json .txt .usfm .sfm .zip .jar` (tab_add_bible.py 17).

Translation/word study: `build_translation_tab` (tab_translation.py 1341). Index build is guarded by `acquire_build_lock` (746) and `run_with_build_lock` (794). Long build: `build_full_word_directory` (1244).

## 5. Display workflow (see DISPLAY_SYSTEM.md for detail)

```
Display tab (tab_display.py 85)
  -> display_bridge reads display_queue_bridge.json
  -> mirror.MirrorDisplayController (mirror.py 261)
       -> backend = SECONDARY_BACKEND_OBS (mirror.py ~60, get_secondary_output_backend 67)
       -> ObsSecondaryDisplayController (obs_secondary_display.py 1247)
            -> SecondaryStateServer (884) serves /state.json (route at 1016)
            -> OBS websocket (port 4456 dev, 4455 installed)
  -> render via overlay_layout.render_overlay_image (1184)
```

Sub-display is shown and hidden by `mirror_controller.enabled_var` (mirror.py ~300 to 301, ~882). It is not a separate control.

Bible column overlay: `should_render_bible_columns_in_display_details` (tab_display.py 73), `preload_bible_payloads` (28).

SEB secondary screen: **no output yet** (user note). Treat as incomplete.

## 6. Preparation (service) workflow

```
build_preparation_tab (tab_preparation.py 39)
  -> user builds service list
  -> save_service_entry (display_bridge.py 816) -> service.db
  -> print: printer.open_print_popup (734) -> print_sections_to_printer (518)
```

Print pagination: `paginate_preview_sections` (printer.py 349). Sections built from queue: `build_print_sections_from_queue` (189), `build_song_list_sections_from_queue` (220).

## 7. Data workflows

- Export/import: `data_transfer.py`. Service export: `export_service_days_archive` (1275). Full import: `import_database_archive` (1458), **destructive**.
- Backups: `DataHealthBackup` task after startup (~4708). Backups kept in `.update-backups` (protected by updates).
- Database encryption: `secure_db.ensure_encrypted` (362), `rekey_to_password` (331), `adopt_into_machine_key` (344).

## 8. Licensing workflow

```
get_license_status (licensing.py 332)
  -> verify_token (274) against license.json (LICENSE_FILE_NAME, line 71)
  -> trial: TRIAL_DAYS=15 (line 52)
  -> offline grace: OFFLINE_GRACE_DAYS=30 (line 53)
  -> MAX_DEVICES=1 (line 54)

Purchase:
  create_paystack_checkout (501) -> Paystack checkout URL
  paystack_license_server.PaystackLicenseService.create_checkout (142)
  webhook: handle_webhook (323)
  activate: activate_or_refresh (259) -> _sync_from_paystack (204)
  deactivate: deactivate (311); deactivate_this_pc (licensing.py 556)

Token install: install_token (413); remove: remove_token (433)
Refresh: refresh_license (532); background: start_background_refresh (571)
Pricing: get_pricing_config (755), fetch_live_pricing_config (780), calculate_license_pricing (846)
Payment verify: verify_paystack_reference (1236); connection check: check_paystack_connection (1312)
```

Server entry: `run_server` (413), `make_handler` (367). Verified server methods: `create_checkout` (142), `_sync_from_paystack` (204), `activate_or_refresh` (259), `deactivate` (311), `handle_webhook` (323).

## 9. Update workflow

```
auto_update.check_for_update (109)  reads latest.json
  -> verify with update_signing.verify_update_archive (163)
  -> stage: windows_update.prepare_update_archive (176)
  -> launch: windows_update.launch_prepared_update (258)
       -> elevated: windows_update.run_elevated_preparation (280)
            called from main.py entry via --prepare-update (4743)
  -> discard: discard_prepared_update (301)
```

Protected paths (not replaced by update): `is_protected_update_path` (windows_update.py 158), including `installation.json` and `resourses\obs_portable\config` (line 166). `PROTECTED_ROOTS` includes `data`, `config`, `.update-backups`, `.test-installation`.

Signing: `sign_update_archive` (139), key from `load_or_create_signing_key` (109).

## 10. Device workflow

- Printers: `list_installed_printers` (printer.py 69).
- Displays: `get_preferred_display_bounds` (main.py 1295), `poll_display_bounds_changes` (4666). Preview size: `get_preview_size_for_bounds` (1363).
- Secondary display (OBS): see section 5.
- Video backgrounds: `LoopingVideoReader` (video_loop.py 43) used by tab_library, tab_welcome, tab_preparation, mirror.

## 11. Background task workflow

- `start_background_task` runs work off the UI thread, tracked in `active_background_tasks`.
- Results return to the UI through `drain_ui_callback_queue` (main.py 1687, every 15 ms).
- Cleared on close (`handle_app_close` 4713).

## 12. Spell-check workflow

- `SpellCheckController` (spell_check.py 160) uses `SpellingEngine` (66) and `_load_dictionary` (46).
- Grammar via local LanguageTool: `grammar_check.py` (socket, subprocess, urllib). Bundled under `Resourses\grammar\`.
- Closed in `handle_app_close`.

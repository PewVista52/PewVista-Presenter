# PewVista Presenter: MAIN_MAP (main.py)

`main.py` is 4746 lines. It is the entry point and contains almost all UI wiring. Line numbers verified.

## 1. Entry block (main.py 4741-4746)

- If argv is `--prepare-update <a> <b>`: calls `windows_update.run_elevated_preparation` (lazy import, 4743) and exits.
- Otherwise: `app = build_ui()` then `app.mainloop()`.

## 2. Module-level classes

| Class | Line | Purpose |
|---|---|---|
| `RECT` | 50 | Win32 RECT struct for display-bounds calls. |
| `MONITORINFO` | 67 | Win32 monitor info struct. |

## 3. Module-level functions

| Function | Line | Purpose | Notes |
|---|---|---|---|
| `run_startup_diagnostics` | 275 | Startup checks, logs results. | Called from `build_ui`. |
| `get_data_directory` | 302 | Returns the Data folder. | Used by settings helpers. |
| `get_ui_settings_path` | 318 | Path to `ui_settings.json`. | |
| `load_json_file_with_recovery` | 340 | Load JSON with backup recovery. | |
| `load_ui_settings` | 366 | Reads `ui_settings.json`. | |
| `save_ui_settings` | 381 | Writes `ui_settings.json`. | |
| `ensure_ttk_theme_loaded` | 429 | Loads ttk theme. | |
| `get_ui_font_set` | 488 | Font set for UI. | |
| `set_widget_colors` | 507 | Colour helper. | |
| `set_widget_font` | 589 | Font helper. | |
| `build_preview_placeholder` | 663 | Empty preview image. | |
| `open_date_picker` | 680 | Date picker popup. | |
| `create_tabs_content` | 953 | Creates the tab notebook content. | |
| `apply_theme` | 1160 | Applies theme to widgets. | |
| `apply_font_settings` | 1197 | Applies font settings. | |
| `clear_background_cache` | 1227 | Clears cached background images. | Called on close. |
| `get_window_work_area` | 1247 | Work area of the window's monitor. | |
| `ensure_process_dpi_awareness` | 1273 | Sets DPI awareness. | |
| `get_preferred_display_bounds` | 1295 | Chooses target display bounds. | |
| `get_preview_size_for_bounds` | 1363 | **Single source of preview size.** | Do not add a second sizing path. |
| `serialize_overlay_font` | 1382 | Font to overlay settings. | |
| `resolve_background_path` | 1399 | Resolves background file path. | |
| `build_hot_background_paths` | 1413 | Hot-path background list. | |
| `apply_startup_window_bounds` | 1431 | Restores window position. | |
| `apply_application_icon` | 1458 | Sets window icon. | |
| `require_terms_acceptance` | 1474 | Terms gate. | |
| `get_release_version` | 1529 | Reads app version. | |
| `show_text_document` | 1545 | Shows a text doc popup. | |
| `build_ui` | 1575 | **Builds the whole application.** Returns root. | Nested closures; see section 4. |

## 4. Nested functions and wiring inside `build_ui` (1575 to about 4745)

Only the verified ones are listed.

| Nested item | Line | Purpose |
|---|---|---|
| `drain_ui_callback_queue` | 1687 | Runs queued UI callbacks. Re-schedules with `root.after(15)` (1707, 1711). |
| run startup diagnostics call | ~1714 | Startup checks. |
| `licensing.start_background_refresh` call | ~1740 | Starts licence refresh thread. |
| `licensing.get_license_status()` | 1626 | Read licence state (inside build flow). |
| update check via `root.after(4000)` | 3215 | Delayed auto-update check. |
| licence expiry reminder via `root.after(4000)` | 3239 | Delayed reminder. |
| `prewarm_secondary_output` via `root.after(1500)` | 3340 | Warms the secondary screen. |
| `apply_service_recall_for_selected_schedule` via `root.after(180)` | 3578 | Restores the selected service. |
| `get_license_status(force=True)` | 2753, 3034, 3225 | Forced licence checks. |
| `poll_display_bounds_changes` | 4666 | Polls display bounds. Re-schedules with `root.after(2000)` (4703, 4707). |
| `DataHealthBackup` via `start_background_task` | ~4708 | Backup task; starts with `root.after(5000)`. |
| `handle_app_close` | 4713 | Close handler. Installed as `WM_DELETE_WINDOW` (~4732). |
| first-run music licence dialog via `root.after(0)` | ~4735 | Frozen builds only (**(unverified)** exact condition). |

### `handle_app_close` (4713) sequence

1. Sets `app_state["closing"]`.
2. Clears `active_background_tasks`.
3. Closes `spell_checker`.
4. Closes `mirror_controller`.
5. Clears the background cache (`clear_background_cache`, 1227).
6. Runs `checkpoint_databases`.
7. Calls `root.destroy()`.

## 5. Startup sequence (summary)

1. Entry block calls `build_ui()`.
2. Process DPI awareness, theme, and fonts are applied.
3. Settings loaded (`load_ui_settings`).
4. Tabs created (`create_tabs_content`, 953). Each tab is built by its `build_*_tab` function (see WORKFLOWS.md).
5. Background pieces started: licence refresh, UI queue drain (15 ms), display bounds poll (2 s), backup task (5 s).
6. Delayed tasks: update check (4 s), licence reminder (4 s), secondary prewarm (1.5 s).
7. `mainloop()`.

## 6. Global variables / shared state

**(unverified)**: The exact list of module-level globals in `main.py` was not enumerated in this pass. Known shared state inside `build_ui`:
- `app_state` dict (holds `closing`).
- `active_background_tasks` (cleared on close).
- `spell_checker`, `mirror_controller`, `licensing` (module import).
- `root` (Tk root).

## 7. Call hierarchy (short)

```
main.py (entry)
 └─ build_ui (1575)
     ├─ create_tabs_content (953)
     │   └─ build_*_tab (tab_*.py)
     ├─ drain_ui_callback_queue (1687)  [loop 15 ms]
     ├─ poll_display_bounds_changes (4666)  [loop 2 s]
     ├─ handle_app_close (4713)  [WM_DELETE_WINDOW]
     └─ mainloop
```

## 8. Imports used by main.py

Verified (main.py lines 26-46): `app_paths`, `display_bridge`, `data_transfer`, `tab_add_bible`, `tab_bible`, `tab_display`, `tab_library`, `members`, `mirror`, `obs_secondary_display`, `overlay_layout`, `perf_logging`, `tab_preparation`, `printer`, `tab_translation`, `tab_welcome`, `spell_check`, `windows_update`, `music_licensing`, `licensing`, `auto_update`.

## 9. Risk

main.py is **Critical**. Any change to `build_ui` order, close handling, or the entry block affects every feature. Test with the full-system checklist in AI_CHANGE_GUIDE.md.

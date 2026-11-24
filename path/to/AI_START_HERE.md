# AI_START_HERE.md

Read this file first. It points to the rest of the documentation set.

---

## 1. System overview

PewVista is Windows church presentation software (Python and Tkinter). It shows song lyrics, Bible passages, and welcome content on the main screen and on an optional secondary screen. Its tabs include Library, Translation, Bible, Preparation, Welcome, and Display. Licensing uses Paystack. Updates come from GitHub Releases.

Two copies run on the same PC:
- **Dev workspace**: `C:\PewVista Presenter`, data in `Data\`, OBS port **4456**.
- **Installed copy**: `C:\Program Files\The Light Ministries\PewVista.exe`, data in `C:\ProgramData\The Light Ministries`, OBS port **4455**.

Never connect them. Never stop the installed copy's processes from the dev workspace.

---

## 2. Architecture overview

Layers, from lowest to highest:

1. **Base**: `app_paths.py`, `perf_logging.py`, `secure_db.py`
2. **Shared**: `overlay_layout.py`, `grammar_check.py`, `update_signing.py`
3. **Middle**: `mirror.py`, `obs_secondary_display.py`, `display_bridge.py`, `tab_library.py`, `video_loop.py`, `licensing.py`, `music_licensing.py`
4. **Tabs and services**: `tab_*.py`, `members.py`, `printer.py`, `spell_check.py`, `windows_update.py`, `auto_update.py`, `data_transfer.py`
5. **Top**: `main.py` (4,746 lines). It builds the UI and wires everything together.

Details: [PROJECT_MAP.md](./PROJECT_MAP.md), [MODULE_INDEX.md](./MODULE_INDEX.md), [DEPENDENCY_GRAPH.md](./DEPENDENCY_GRAPH.md).

---

## 3. Important files

| File | Why it matters |
|---|---|
| main.py | Entry point. `build_ui` 1575. `drain_ui_callback_queue` 1687. `handle_app_close` 4713. |
| overlay_layout.py | `fit_overlay_layout` 1027 is shared by Library, Display, and the secondary screen. |
| mirror.py | Secondary screen controller. `enabled_var` 300 is the Activate Secondary Screen checkbox. |
| obs_secondary_display.py | OBS backend. `ObsSecondaryDisplayController` 1247. |
| display_bridge.py | Queue (`Data\display_queue_bridge.json`) and service DB (`Data\service.db`). |
| tab_library.py | Songs DB. `load_all_songs` 388. |
| licensing.py | Trial, grace, device limit, and Paystack. Constants 52–69. |
| secure_db.py | Encrypted SQLite wrapper. Members DB uses it. |
| data_transfer.py | Backup and import. `import_database_archive` 1458 **overwrites live tables**. |
| windows_update.py | Update archive. `PROTECTED_ROOTS` 25. |
| auto_update.py | Update feed. Check interval 20 hours. |
| app_paths.py | Data paths and branding. `get_app_data_path` 81. |

Full per-module table: [MODULE_INDEX.md](./MODULE_INDEX.md). Function signatures for six modules: [API_REFERENCE.md](./API_REFERENCE.md).

---

## 4. High-risk areas

Change these only with a clear reason and a test.

- **overlay_layout.fit_overlay_layout**: one change alters three screens.
- **mirror.py `enabled_var`**: controls secondary visibility.
- **obs_secondary_display.py**: ports, OBS processes, browser source.
- **display_bridge.py queue format**: saved queues and service history depend on it.
- **data_transfer.import_database_archive**: destructive.
- **licensing.py**: trial, grace, and device rules. Changing them affects paying customers.
- **secure_db.py and the members DB**: encryption key is tied to the Windows machine (DPAPI).
- **windows_update.py protected paths**: `data`, `config`, `.update-backups`, `.test-installation`. Must never be overwritten.
- **Schema changes**: additive only. Use `CREATE TABLE IF NOT EXISTS`, then `PRAGMA table_info` before `ALTER TABLE ADD COLUMN`.

---

## 5. Safe areas

Lower risk, good places to start:
- Text and labels in tabs (`tab_*.py`) with no DB or queue effect.
- Chord transpose logic in `tab_library.py` (`transpose_chord_name`; test with `tests\test_verse_chords.py`). `song_chords.py` was removed as dead code.
- `grammar_check.py` and `spell_check.py`.
- `perf_logging.py`.
- Documentation and `OPERATING_MANUAL.txt`.

Rule: update `OPERATING_MANUAL.txt` in the same change for any feature or behavior change. Use US spelling.

---

## 6. Recommended reading order

1. This file.
2. [AI_CONTEXT.md](./AI_CONTEXT.md): purpose, business rules, naming.
3. [GLOSSARY.md](./GLOSSARY.md): terms.
4. [MODULE_INDEX.md](./MODULE_INDEX.md): find the file for your task.
5. [MAIN_MAP.md](./MAIN_MAP.md): if the change touches `main.py`.
6. [DISPLAY_SYSTEM.md](./DISPLAY_SYSTEM.md): if the change touches the screens.
7. [DATABASE_MAP.md](./DATABASE_MAP.md): if the change touches stored data.
8. [WORKFLOWS.md](./WORKFLOWS.md): user, data, device, and update flows.
9. [DEPENDENCY_GRAPH.md](./DEPENDENCY_GRAPH.md): before moving or splitting modules.
10. [API_REFERENCE.md](./API_REFERENCE.md): before calling a function.
11. Source files last, and only the ones the docs point to.

---

## 7. Test command

```
& "C:\PewVista Presenter\.venv\Scripts\python.exe" -m unittest discover -s tests
```

`tests\test_native_display.py` may be stale. It imports a removed module.

---

## 8. Limits of this documentation

- Some imports and argument lists are marked unverified. Confirm in source.
- Risk levels are judgment calls, not measured defects.
- The native-rendering replacement is undecided. See [DISPLAY_SYSTEM.md](./DISPLAY_SYSTEM.md).

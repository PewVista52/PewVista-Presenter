# PewVista Presenter: DEPENDENCY_GRAPH

Top-level imports verified from source (`import` lines). Function-level (lazy) imports are listed where found; a full trace was not done **(unverified)**.

## 1. Module hierarchy (top-level imports)

```
main.py
 ├─ app_paths
 ├─ display_bridge ──> app_paths, music_licensing (normalize_license_provider)
 ├─ data_transfer ──> secure_db (imported as sqlite3)
 ├─ tab_add_bible ──> app_paths
 ├─ tab_bible ──> background_picker, display_bridge, overlay_layout, tab_translation, app_paths
 ├─ tab_display ──> display_bridge, perf_logging, overlay_layout, music_licensing, tab_library
 ├─ tab_library ──> display_bridge, background_picker, overlay_layout, app_paths, music_licensing, perf_logging, video_loop
 ├─ members ──> secure_db, app_paths
 ├─ mirror ──> obs_secondary_display, overlay_layout, music_licensing, perf_logging, video_loop, app_paths
 ├─ obs_secondary_display ──> licensing (get_watermark_text), overlay_layout, app_paths, perf_logging
 ├─ overlay_layout ──> (see section 3)
 ├─ perf_logging ──> app_paths
 ├─ tab_preparation ──> display_bridge, background_picker, text_size_picker, overlay_layout, app_paths, perf_logging, video_loop
 ├─ printer
 ├─ tab_translation ──> app_paths
 ├─ tab_welcome ──> display_bridge, background_picker, members, overlay_layout, text_size_picker, video_loop, app_paths
 ├─ spell_check ──> app_paths, grammar_check, perf_logging
 ├─ windows_update ──> update_signing (verify_update_archive)
 ├─ music_licensing ──> app_paths
 ├─ licensing ──> app_paths
 └─ auto_update ──> app_paths
```

Other edges:
- `grammar_check` ──> `app_paths`.
- `background_picker` ──> `app_paths`.
- `text_size_picker`, `video_loop` (see FILE_RISK_MATRIX.md for their imports).
- `paystack_license_server` ──> `licensing` (one direction only).

## 2. Circular dependencies

**No top-level import cycles** found among project modules in this pass.

Dependency direction is one-way at the core:
`app_paths` (leaf) <- `perf_logging`, `music_licensing`, `licensing`, `auto_update`, `members`, ... <- tabs <- `main.py`.

Potential cycles to watch (not confirmed):
- `tab_display` imports `tab_library`. If `tab_library` ever imports `tab_display`, a cycle appears. Keep it one-way.
- `obs_secondary_display` imports `licensing`. Keep `licensing` free of display imports.
- `windows_update` lazy-imports `data_transfer`; `data_transfer` must not import `windows_update` at top level.

## 3. Shared hubs (high fan-in)

| Module | Imported by (top-level) | Risk |
|---|---|---|
| `app_paths` | about 15 modules | Critical (paths, branding, installation) |
| `overlay_layout` | main, tabs, mirror, obs_secondary_display | Critical (every render) |
| `display_bridge` | main, tab_library, tab_display, tab_bible, tab_preparation, tab_welcome | Critical (queue and service DB) |
| `perf_logging` | main, most tabs, mirror, obs, spell_check | Medium |
| `video_loop` | tab_library, tab_welcome, tab_preparation, mirror | Medium |
| `secure_db` | members, data_transfer | Critical (encryption) |
| `music_licensing` | main, tabs, mirror, display_bridge | Medium |
| `licensing` | main, obs_secondary_display, paystack_license_server | Critical |

## 4. Import relationships (grouped)

- Display group: `mirror` <-> `obs_secondary_display` (one-way: mirror imports obs), `overlay_layout`, `video_loop`.
- Data group: `display_bridge`, `data_transfer`, `members`, `secure_db`, `tab_library`.
- Licence group: `licensing`, `paystack_license_server`, `music_licensing`.
- Update group: `auto_update`, `windows_update`, `update_signing`.
- Utilities: `app_paths`, `perf_logging`, `background_picker`, `text_size_picker`, `printer`, `spell_check`, `grammar_check`.

## 5. High-risk dependencies

1. `main.py` depends on nearly all modules. Any signature change in a tab builder breaks startup.
2. `overlay_layout.fit_overlay_layout` (1027) is shared by Library, Display, and secondary output. Changes alter all three.
3. `display_bridge` writes the queue and service DB used by four tabs.
4. `secure_db` is the only route to `members.db`. Plain `sqlite3` breaks encrypted data.
5. `licensing` gates features; changes can lock users out.

## 6. Technical debt

- `main.py` (4746 lines) holds about 3,100 lines of nested closures in `build_ui`. Hard to test.
- `tab_library.py` (2613) and `obs_secondary_display.py` (2905) are large.
- Lazy imports are hidden from the top-level graph (**(unverified)** full list).
- `tests\test_native_display.py` imports `mirror` symbols and may be stale **(unverified)**.

## 7. Refactoring opportunities

- Move `build_ui` nested closures into per-tab controller modules, one at a time, with regression tests.
- Split `overlay_layout.py` (1804) into layout computation and image rendering.
- Replace the JSON queue with a versioned schema helper used by both `display_bridge` and mirror.
- Extract the licence-status calls (main.py 1626, 2753, 3034, 3225) into one cached accessor.

## 8. Verification method

Top-level imports were read with grep for `^import` and `^from` in each module, and the import lines listed in WORKFLOWS and PROJECT_MAP were checked. Lazy imports were only spot-checked (`main.py` 4743, `windows_update.py` 53 and 115).

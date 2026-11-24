# PewVista Presenter: DATABASE_MAP

Verified from `CREATE TABLE` statements in source. Line numbers are where the schema is created or ensured.

## 1. Storage design

| Store | File | Owner module | Schema created at |
|---|---|---|---|
| Songs and song-pack tracking | `Data\library.db` | `tab_library.py` | `ensure_library_schema` (219); `songs` 230; `imported_song_pack_songs` 266 |
| Church members (encrypted) | `Data\members.db` | `members.py`, `secure_db.py` | `members` 41 (`members.py`) |
| Service entries and info | `Data\service.db` | `display_bridge.py` | `service_entries` 108; `service_info` 129 |
| Welcome notes | `Data\welcome_note.db` | `tab_welcome.py` | `ensure_welcome_note_schema` (87); `welcome_notes` 98 |
| Licence server (separate process) | `paystack_license_server.py` DB (`default_server_db_path` 51) | `paystack_license_server.py` | `_init_db` (58): `subscriptions` 63, `activated_devices` 76 |

JSON stores (not SQL): `Data\display_queue_bridge.json`, `Data\bible_settings.json`, `Data\obs_secondary_settings.json`, `Data\ui_settings.json`, `Data\music_licenses.json`, `branding.json`, `installation.json`, `license.json`, `live_pricing.json`, `update_check.json`.

## 2. Tables and columns

### library.db

- `songs` (tab_library.py 230). Used by `load_all_songs` (388), `save_song_record` (594), `delete_song_record` (634). Stores lyric verses (`verses_json`) and chord data (`verse_chords_json`). Chord offsets are character positions; see tab_library.py 555.
- `imported_song_pack_songs` (266): `song_ref TEXT PRIMARY KEY`, `imported_at TEXT`. Records which song-pack songs were imported, so re-import is skipped.
- Note: `songs` column names beyond these are **(unverified)** in this pass; read `ensure_library_schema` (219) before editing.

### members.db

- `members` (members.py 41): `CREATE TABLE IF NOT EXISTS`. Columns **(unverified)** here; the test fixture in `tests\test_data_transfer.py` 289 shows `id, name, surname, date_of_birth`.
- `member_extra_fields` (test fixture 290): `id, member_id, field_name, field_value`, FK to `members(id)`. Confirm in `members.py` before editing.
- Encryption: `secure_db.connect` (246) opens the file with a DPAPI machine key (`machine_key` 140). If the file is plaintext, `ensure_encrypted` (362) re-encrypts it. `MembersLockedError` (58) is raised when the key does not match.

### service.db

- `service_entries` (display_bridge.py 108): service items. Written by `save_service_entry` (816).
- `service_info` (129): one row of service date, time, preacher. Table has `CHECK (id = 1)` in the restore path (`data_transfer.py` 457), so it is a single-row table.
- `service_info_multi` (data_transfer.py 306): appears in `data_transfer.py` for multi-service export **(unverified)** whether the runtime uses it.

### welcome_note.db

- `welcome_notes` (tab_welcome.py 98): `settings_json` holds per-note settings, including background path. Accessors: `load_welcome_notes` (121), `save_welcome_note` (138), `delete_welcome_note` (169).

### Licence server DB

- `subscriptions` (paystack_license_server.py 63), `activated_devices` (76). Used by `PaystackLicenseService` (120). Not part of the desktop app's `Data\` folder.

## 3. Relationships

- `members` 1 to many `member_extra_fields` by `member_id` (fixture-based; **(unverified)** in production schema).
- `service_info` is single-row. `service_entries` is independent of it.
- `songs` and `imported_song_pack_songs` are linked by `song_ref` (**(unverified)** exact key mapping).
- No cross-database foreign keys.

## 4. Data flow

```
Library tab  --> songs (library.db) --> load_all_songs --> Display/Preparation/Bible preview
Song pack    --> import_song_packs (339) --> songs + imported_song_pack_songs
Display tab  --> display_queue_bridge.json --> MirrorDisplayController / OBS state (/state.json)
Preparation  --> save_service_entry (816) --> service.db (service_entries, service_info)
Members tab  --> members.py --> secure_db --> members.db (encrypted)
Welcome tab  --> welcome_notes (welcome_note.db)
Backup/restore --> data_transfer.py (import_database_archive 1458, destructive)
```

## 5. Queries and access patterns

- `load_all_songs()` (tab_library.py 388) queries the whole `songs` table on each call. Known cost (see AI_CONTEXT.md section 9).
- `display_bridge` writes the service with plain `sqlite3`. `data_transfer` uses `secure_db` as `sqlite3` (data_transfer.py 13).
- `secure_db.connect` is required for `members.db`. Plain `sqlite3` on that file fails once encrypted.

## 6. Migration rules

- Create tables with `CREATE TABLE IF NOT EXISTS`.
- Add columns only after checking `PRAGMA table_info`, then `ALTER TABLE ... ADD COLUMN` (pattern used in `ensure_library_schema` and `ensure_welcome_note_schema`).
- Never drop or rename columns in place. Backups live in `.update-backups` and `.background-migration.json` (app_paths.py 122).

## 7. Database flow diagram

```
            +-----------------+
            |  secure_db      |  DPAPI machine key
            +--------+--------+
                     |
                     v
+--------------+  +------------+
| members.py   |->| members.db |
+--------------+  +------------+

+-----------------+   +------------+
| display_bridge  |-->| service.db |
+-----------------+   +------------+
        ^
        |  Preparation tab
+-----------------+   +-------------+
| tab_library     |-->| library.db  |
+-----------------+   +-------------+
+-----------------+   +------------------+
| tab_welcome     |-->| welcome_note.db  |
+-----------------+   +------------------+
```

## 8. Risk

- `data_transfer.import_database_archive` (1458) overwrites live databases. **Critical**.
- `secure_db.py` controls members encryption. **Critical**.
- Schema edits in `tab_library.py` (219) and `display_bridge.py` (108) affect every song and service. **High**.

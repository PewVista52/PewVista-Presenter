# API_REFERENCE.md

Public function reference for the modules that other code calls most. Signatures are copied from grep output (line numbers in brackets). Where side effects were not read in source, the entry says "Verify in source" instead of guessing.

**Coverage:** This file covers `app_paths.py`, `licensing.py`, `auto_update.py`, `display_bridge.py`, `windows_update.py`, and `data_transfer.py`. Other modules are listed by definition in [MODULE_INDEX.md](./MODULE_INDEX.md). Private functions (names starting with `_`) are not documented.

---

## app_paths.py

**get_app_base_path() -> Path** [54]
- Purpose: Returns the application root folder.
- Side effects: none.

**get_installation_settings(app_base_path=None) -> dict** [70]
- Purpose: Reads `installation.json` (shared, not user-editable from the app).
- Side effects: read only.
- Files: `installation.json`.

**get_app_data_path(app_base_path=None) -> Path** [81]
- Purpose: Returns the data folder. Dev uses `Data\`; installed uses `C:\ProgramData\The Light Ministries`.
- Side effects: none.
- Rule: Never point dev at the installed data folder.

**resolve_background_file(value, app_base_path=None, data_path=None) -> Path | None** [99]
- Purpose: Resolves a background image setting to a file path.
- Side effects: none.

**get_branding_settings(app_base_path=None) -> dict** [140]
- Purpose: Reads branding (`church_name`, `default_background_path`, `custom_icon_path`). `branding.json` overrides `installation.json`.
- Files: `branding.json`, `installation.json`.

**save_branding_settings(values: dict[str, str], app_base_path=None) -> None** [157]
- Purpose: Writes branding to `branding.json`.
- Side effects: writes `branding.json` in the data folder.
- Rule: Updates must never touch this file.

**get_default_background_path / get_app_icon_path** [191, 207] (`get_app_display_name` removed as dead code)
- Purpose: Branding getters with bundled fallbacks.
- Side effects: none.

---

## licensing.py

**enforcement_enabled() -> bool** [203]
- Purpose: Whether licence checks are enforced.

**get_machine_id() -> str** [214]
- Purpose: Stable ID for this PC. Used when a token is bound to a machine.
- Side effects: none (verify in source for any machine-key read).

**get_license_file_path() -> Path** [232]
- Purpose: Where the signed licence token is stored.

**verify_token(token, machine_id=None) -> dict** [274]
- Purpose: Verifies a signed token and checks it matches this machine.
- Side effects: none.

**sign_token(payload, private_key) -> str** [314]
- Purpose: Signs a licence payload. Used by the licence-issuing side.
- Security: The private key must not ship with the app. Verify in source where the key is loaded.

**invalidate_status_cache() -> None** [326]
- Purpose: Clears the cached licence status.

**get_license_status(force=False) -> LicenseStatus** [332]
- Purpose: Current licence state (trial, active, grace, expired).
- Side effects: may read the licence file and cache the result.
- Rules: 15-day trial, 30-day offline grace, `MAX_DEVICES = 1` (constants 52–69).

**install_token(token) -> LicenseStatus** [413]
- Purpose: Verifies and saves a token.
- Side effects: writes the licence file; invalidates the cache (verify in source).

**remove_token() -> None** [433]
- Side effects: deletes the licence file.

**activate_subscription(subscription_id) -> LicenseStatus** [485]
- Purpose: Activates a Paystack subscription.
- Side effects: network call to the licence server; may write the licence file.

**create_paystack_checkout(email, church_name="", ...) -> ...** [501]
- Purpose: Creates a Paystack checkout session.
- Side effects: network call to Paystack.
- Note: Verify the full signature in source (arguments were cut off in grep).

**refresh_license() -> bool** [532]
- Purpose: Refreshes the licence from the server.
- Side effects: network call; may write the licence file.

**deactivate_this_pc() -> None** [556]
- Side effects: server call to free the device slot; verify in source for local deletion.

**start_background_refresh(on_change=None) -> threading.Thread** [571]
- Purpose: Starts a background thread that refreshes the licence.
- Side effects: starts a thread. `on_change` is called from that thread, so UI updates must go through the UI queue (`drain_ui_callback_queue`, main.py 1687).

**get_watermark_text() -> str** [592]
- Purpose: Watermark text for unlicensed output.

**load_or_create_signing_key(key_path=None) / default_signing_key_path()** [610, 605]
- Side effects: may create a signing key file. Verify in source. Do not commit keys.

**issue_manual_token(machine_id, customer, days=31, private_key=None, ...) -> ...** [635]
- Purpose: Issues a token by hand (admin use).

**get_pricing_config() -> dict** [755]
- Purpose: Pricing from the local pricing file, with the live cache.
- Files: pricing file path [669], live cache path [673].

**fetch_live_pricing_config(urls=None, timeout=8.0) -> dict** [780]
- Side effects: network call. Falls back to cache or defaults.

**calculate_license_pricing(capabilities=None, ...)** [846], **calculate_modular_price_zar(...)** [822], **calculate_addon_upgrade_pricing(...)** [887]
- Purpose: Price calculations. Pure functions. Verify full argument lists in source.

**save_pricing_config(price, paystack_subscribe_url=None, ...) / save_price_text(price)** [980, 1025]
- Side effects: writes the pricing file.

**publish_pricing_electronically(secret_key=None) -> dict[str, str]** [1035]
- Side effects: publishes pricing over the network. Uses the Paystack key.

**load_paystack_secret_key(config_path=None) -> str** [1149]
- Purpose: Reads the Paystack secret key from config.
- Security: Never log or commit the returned value.

**save_paystack_secret_key(secret_key, config_path=None) -> Path** [1166]
- Side effects: writes the key to the config file.

**load_paystack_payout_bank(config_path=None) -> dict[str, str]** [1187]
- Purpose: Returns the payout bank details from config.

**verify_paystack_reference(reference_or_code, secret_key=None) -> dict** [1236]
- Purpose: Confirms a Paystack payment.
- Side effects: network call to Paystack.

**check_paystack_connection(secret_key=None) -> dict** [1312]
- Side effects: network call.

**build_license_request / parse_license_request_details / parse_license_request** [1353, 1397, 1441]
- Purpose: Build and parse a licence request text block. Pure functions.

---

## auto_update.py

**is_newer(remote_version, local_version) -> bool** [38]
- Pure comparison.

**check_due() -> bool** [71]
- Purpose: True when the 20-hour check interval has passed.
- Side effects: reads the last-check time (verify in source for the file).

**fetch_feed(feed_url=None, timeout=15.0) -> dict** [87]
- Side effects: network call to the update feed.

**check_for_update(local_version, feed_url=None) -> dict | None** [109]
- Purpose: Returns the newer release entry, or None.
- Side effects: network call via `fetch_feed`.

**download_update(feed, destination: Path, progress=None) -> Path** [123]
- Side effects: writes the update archive to `destination`.

**read_package_version(update_zip: Path) -> str** [161]
- Side effects: read only.

**write_feed(release_directory: Path, base_url, notes="") -> Path** [177]
- Purpose: Writes `latest.json` for a release. Used by the release build.
- Side effects: writes `latest.json` in `release_directory`.

---

## display_bridge.py

Queue functions all read and write `Data\display_queue_bridge.json`. Most return the full queue state dict.

**get_display_queue_bridge_path() -> Path** [27], **get_service_db_path() -> Path** [41]
- Purpose: Returns `Data\display_queue_bridge.json` and `Data\service.db`.

**validate_persistence_storage() -> list[str]** [156]
- Purpose: Returns problems found in storage. Read only.

**load_display_queue_state() -> dict** [495]
- Side effects: read only.

**save_display_queue_state(state, record_snapshot=False) -> dict** [543]
- Side effects: writes the queue file. With `record_snapshot=True`, also records history (verify in source).

**append_display_queue_item(item)** [576], **upsert_display_queue_item(item, *, match_title=False)** [590]
- Side effects: write the queue file.

**remove_display_queue_item(item_id)** [674], **move_display_queue_item(item_id, step)** [689]
- Side effects: write the queue file.

**set_display_queue_item_active(item_id, active)** [713], **toggle_display_queue_item_active(item_id)** [758]
- Side effects: write the queue file. These change what the secondary screen shows.

**set_display_queue_item_selected_verse(item_id, selected_verse_index)** [737]
- Side effects: writes the queue file.

**clear_display_queue_items()** [792], **reset_active_display_queue_file()** [804]
- Side effects: clear the queue file. Destructive to the current queue.

**save_service_entry(...)** [816]
- Purpose: Saves a service to `Data\service.db`.
- Side effects: DB write. Verify full arguments in source.

**cleanup_duplicate_service_entries() -> int** [930]
- Side effects: deletes duplicate DB rows. Destructive.

**delete_service_entry(service_entry_id) -> bool** [951]
- Side effects: deletes a row.

**list_service_history_entries(limit=100)** [970], **list_saved_service_entries(limit=100)** [1020], **list_service_entries_by_schedule(service_date, service_time)** [1063]
- Side effects: read only.

**load_service_entry_by_schedule(service_date, service_time, service_entry_id=None)** [1108]
- Side effects: read only.

**restore_display_queue_from_service_entry(service_entry_id)** [1174], **restore_display_queue_from_service_schedule(...)** [1212]
- Side effects: overwrites the current display queue file.

---

## windows_update.py

**get_installed_application_identity(install_directory) -> str** [28]
- Side effects: read only.

**apply_optional_update_data(install_directory, data_directory) -> tuple[str, ...]** [46]
- Purpose: Applies optional data pieces during update.
- Side effects: may write into the install directory. Verify in source.

**run_release_build(workspace, progress, *, data_keys=(), background_paths=(), data_directory=None) -> Path** [95]
- Purpose: Builds a release package.
- Side effects: writes staging files. Do not run unless the user asks for a release build (see [AI_CONTEXT.md](./AI_CONTEXT.md)).

**is_protected_update_path(path: PurePosixPath) -> bool** [158]
- Purpose: True for paths an update must never overwrite (`data`, `config`, `.update-backups`, `.test-installation`; `PROTECTED_ROOTS` 25).
- Pure function.

**prepare_update_archive(archive_path, install_directory, installer_path, progress=None, staging_directory=None) -> PreparedUpdate** [176]
- Side effects: extracts into a staging folder.

**launch_prepared_update(update, install_directory, process_id) -> None** [258]
- Side effects: starts the update process. The app will exit. Destructive if the update fails mid-way.

**run_elevated_preparation(archive_path, output_directory, install_directory) -> int** [280]
- Side effects: runs with elevation.

**discard_prepared_update(update) -> None** [301]
- Side effects: deletes the staging folder.

---

## data_transfer.py

**checkpoint_databases(data_directory=None) -> None** [40]
- Side effects: SQLite checkpoint on each DB.

**run_daily_backup(data_directory=None) -> tuple[str, ...]** [70]
- Side effects: writes backup files into the data folder (verify folder in source).

`available_databases` was removed as dead code.
- Side effects: read only.

**export_database_archive(...)** [609], **export_service_days_archive(...)** [1275]
- Side effects: writes an archive file. Verify full arguments in source.

**list_service_dates(data_directory=None)** [676]
- Side effects: read only.

**copy_legacy_backgrounds(app_root, data_root) -> dict[str, str]** [1007]
- Side effects: copies image files into the data folder.

**migrate_legacy_backgrounds(app_root, data_root) -> int** [1055]
- Side effects: copies files. Verify whether originals are removed.

**importable_databases(archive_path) / importable_service_dates(archive_path)** [1430, 1441]
- Side effects: read only.

**import_database_archive(...)** [1458], **import_service_days_archive(...)** [1605]
- Side effects: **overwrites live database tables** from the archive. Destructive. Verify full arguments and backup step in source before changing.

---

## Unverified items

- Full argument lists for functions marked "verify in source."
- Side effects marked "verify in source" have not been read line by line.

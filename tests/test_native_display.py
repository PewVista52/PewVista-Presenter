"""Regression tests for the secondary display backend selection (OBS only)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tkinter as tk

import mirror as mirror_module
from mirror import SECONDARY_BACKEND_OBS, get_secondary_output_backend, save_secondary_output_backend


class BackendSelectionTests(unittest.TestCase):
    """What: Verify OBS is the only secondary backend and its settings file merges safely.

    Why included: The OBS websocket password lives in the same file as the backend key,
    so saving the backend must never erase it.
    Where used: run_reliability_checks.bat release gate.
    """

    def test_backend_is_always_obs_and_save_keeps_password(self) -> None:
        """What: Default and legacy "native" values both resolve to OBS; saves keep the password.

        Returns: None; asserts read/write behavior in a disposable data folder.
        """
        with tempfile.TemporaryDirectory(prefix="PewVistaBackend-") as directory:
            base = Path(directory)
            self.assertEqual(get_secondary_output_backend(base), SECONDARY_BACKEND_OBS)
            settings_file = base / "Data" / "obs_secondary_settings.json"
            settings_file.parent.mkdir(parents=True, exist_ok=True)
            settings_file.write_text(json.dumps({"output_backend": "native", "password": "keep-me"}), encoding="utf-8")
            self.assertEqual(get_secondary_output_backend(base), SECONDARY_BACKEND_OBS)
            save_secondary_output_backend(base, SECONDARY_BACKEND_OBS)
            merged = json.loads(settings_file.read_text(encoding="utf-8"))
            self.assertEqual(merged["password"], "keep-me")
            self.assertEqual(merged["output_backend"], SECONDARY_BACKEND_OBS)


class MirrorBackendRoutingTests(unittest.TestCase):
    """What: Verify mirror.py always creates the OBS controller.

    Why included: The built-in window is disabled; a stale "native" setting must not
    bring it back.
    Where used: run_reliability_checks.bat release gate.
    """

    def test_controller_always_uses_obs_factory(self) -> None:
        """What: Even with a stale "native" value saved, the OBS factory is used.

        Returns: None; asserts the factory chosen.
        """
        created: list[str] = []
        fake_callbacks = {"close": lambda: None, "set_hot_backgrounds": lambda _paths: None}

        def fake_obs(**_kwargs):
            created.append("obs")
            return dict(fake_callbacks)

        with tempfile.TemporaryDirectory(prefix="PewVistaRoute-") as directory:
            base = Path(directory)
            settings_file = base / "Data" / "obs_secondary_settings.json"
            settings_file.parent.mkdir(parents=True, exist_ok=True)
            settings_file.write_text(json.dumps({"output_backend": "native"}), encoding="utf-8")
            root = tk.Tk()
            root.withdraw()
            controller = None
            try:
                controller = mirror_module.MirrorDisplayController(
                    root,
                    get_app_base_path=lambda: base,
                    get_display_config=lambda: {"window_mode": "projector", "output_backend": SECONDARY_BACKEND_OBS,
                        "display_bounds": {"x": 0, "y": 0, "width": 320, "height": 180}},
                    get_preview_size=lambda: (320, 180),
                    resolve_background_path=lambda path: path,
                    serialize_overlay_font=lambda font: None,
                    build_hot_background_paths=lambda paths: [],
                    font_value_factory=lambda: ("Segoe UI", 12, "normal"),
                )
                with patch.object(mirror_module, "create_obs_secondary_mirror_window", fake_obs):
                    self.assertIsNotNone(controller.ensure_secondary_controller())
                self.assertEqual(created, ["obs"])
            finally:
                if controller is not None:
                    controller.close()
                root.destroy()


if __name__ == "__main__":
    unittest.main()

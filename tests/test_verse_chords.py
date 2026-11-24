import contextlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import tab_library


class ChordHelperTests(unittest.TestCase):
    def test_transpose_handles_sharps_flats_and_slash_chords(self):
        self.assertEqual(tab_library.transpose_chord_name("G", 1), "G#")
        self.assertEqual(tab_library.transpose_chord_name("B", 1), "C")
        self.assertEqual(tab_library.transpose_chord_name("Bb", 1), "B")
        self.assertEqual(tab_library.transpose_chord_name("Db", 0), "C#")
        self.assertEqual(tab_library.transpose_chord_name("C/E", -1), "B/D#")
        self.assertEqual(tab_library.transpose_chord_name("Am7", 2), "Bm7")

    def test_word_slots_give_offsets_across_lines(self):
        verse = "Amazing grace\nhow sweet"
        slots = tab_library.lyric_word_slots(verse)
        self.assertEqual(slots, [(0, "Amazing"), (8, "grace"), (14, "how"), (18, "sweet")])
        self.assertTrue(all(verse[at:at + len(word)] == word for at, word in slots))


class ChordStorageTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = Path(self._tmp.name) / "library.db"
        patcher = mock.patch.object(tab_library, "get_library_db_path", return_value=self.db_path)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._tmp.cleanup)

    def test_chords_round_trip_through_save_and_load(self):
        tab_library.ensure_library_schema()
        verses = ["Amazing grace", "How sweet"]
        chords = [[{"at": 0, "chord": "G"}], [{"at": 4, "chord": "C"}]]
        song_id = tab_library.save_song_record(None, "Test", "G", verses, "", verse_chords=chords)
        song = next(s for s in tab_library.load_all_songs() if s["id"] == song_id)
        self.assertEqual(song["verse_chords"][0], [{"at": 0, "chord": "G"}])
        self.assertEqual(song["verse_chords"][1], [{"at": 4, "chord": "C"}])

    def test_migration_keeps_existing_songs_from_older_schema(self):
        old = sqlite3.connect(self.db_path)
        with contextlib.closing(old):
            old.execute(
                "CREATE TABLE songs (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, "
                "song_key TEXT NOT NULL DEFAULT '', verses_json TEXT NOT NULL DEFAULT '[]', "
                "created_at TEXT NOT NULL, updated_at TEXT NOT NULL, background_path TEXT NOT NULL DEFAULT '', "
                "font_settings_json TEXT NOT NULL DEFAULT '{}')"
            )
            old.execute(
                "INSERT INTO songs (title, song_key, verses_json, created_at, updated_at) "
                "VALUES ('Old Song', 'D', ?, 'now', 'now')",
                (json.dumps(["Line one"]),),
            )
            old.commit()
        tab_library.ensure_library_schema()
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            row = conn.execute("SELECT title, song_key, verse_chords_json FROM songs").fetchone()
        self.assertEqual(row, ("Old Song", "D", "[]"))


class ChordWordLinesTests(unittest.TestCase):
    def test_each_chord_attaches_to_its_word_across_lines(self) -> None:
        lines = tab_library.build_chord_word_lines(
            "Amazing grace\nhow sweet",
            [{"at": 8, "chord": "C"}, {"at": 14, "chord": "G"}],
        )
        self.assertEqual(lines, [[("Amazing", ""), ("grace", "C")], [("how", "G"), ("sweet", "")]])

    def test_verse_without_chords_gives_plain_words(self) -> None:
        lines = tab_library.build_chord_word_lines("one\ntwo", [])
        self.assertEqual(lines, [[("one", "")], [("two", "")]])


class SharedChordLayoutTests(unittest.TestCase):
    def test_chord_rows_sit_above_lyric_rows_without_overlap(self) -> None:
        import dataclasses

        import numpy as np
        from PIL import Image

        from overlay_layout import fit_overlay_layout, render_chord_lyric_overlay

        lines = [[("Amazing", "G"), ("grace", "C")], [("how", "Am"), ("sweet", "D")]]
        text = "\n".join(" ".join(word for word, _ in line) for line in lines)
        layout = fit_overlay_layout(
            text, ("Segoe UI", 48), 640, 360, scroll_enabled=False,
            stroke_width=0, padding=18, min_text_size=12, line_spacing_ratio=0.28,
        )
        chord_only_layout = dataclasses.replace(layout, fill_color="#00000000", stroke_color="#00000000")
        chord_layer = render_chord_lyric_overlay(640, 360, chord_only_layout, lines, stroke_width=0, chord_color="#FFFFFF")
        lyric_layer = render_chord_lyric_overlay(640, 360, layout, [[(word, "") for word, _ in line] for line in lines], stroke_width=0)
        self.assertIsInstance(chord_layer, Image.Image)
        chord_alpha = np.array(chord_layer)[:, :, 3]
        lyric_alpha = np.array(lyric_layer)[:, :, 3]
        self.assertGreater(chord_alpha.sum(), 0)
        self.assertGreater(lyric_alpha.sum(), 0)
        self.assertEqual(int(np.logical_and(chord_alpha > 0, lyric_alpha > 0).sum()), 0)

    def test_long_chorded_verse_shrinks_to_stay_on_screen(self) -> None:
        import numpy as np

        from overlay_layout import fit_chord_overlay_layout

        word_line = [("Forever", "G"), ("and", "C"), ("ever", "D"), ("amen", "Em")]
        lines = [list(word_line) for _ in range(14)]
        width, height = 1920, 1080
        fit_kwargs = dict(
            scroll_enabled=False, stroke_width=0, padding=18, min_text_size=12, line_spacing_ratio=0.28,
        )
        layout, chord_layer = fit_chord_overlay_layout(
            lines, ("Segoe UI", 48), width, height, **fit_kwargs,
        )
        self.assertIsNotNone(chord_layer)
        self.assertLess(layout.font_value[1], 48)
        alpha = np.array(chord_layer)[:, :, 3]
        ys = np.nonzero(alpha.any(axis=1))[0]
        self.assertGreater(ys.min(), 0)
        self.assertLess(ys.max(), height - 1)


if __name__ == "__main__":
    unittest.main()

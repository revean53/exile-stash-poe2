"""Unit tests for Stash Screenshot Import recognition, diffing, and compliance."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image
from PySide6.QtWidgets import QApplication

from capture.hotkey_manager import MOD_NOREPEAT, parse_hotkey
from core.currency_manager import CurrencyManager
from core.map_tracker import MapTracker
from recognition.stash_reader import StashReader
from ui.import_review_dialog import ImportReviewDialog, compute_snapshot_diffs
from ui.main_window import MainWindow

SAMPLE_SCREENSHOT = Path(
    r"C:\Users\reveann\.gemini\antigravity-cli\brain\a3818de7-204f-4e8c-b3a5-9db4b39857f1\.user_uploaded\uploaded_media_1796018605230.jpg"
)


class StashImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.reader = StashReader()
        cls.cm = CurrencyManager()

    def test_hotkey_parser_includes_mod_norepeat(self) -> None:
        parsed = parse_hotkey("Ctrl+Shift+S")
        self.assertIsNotNone(parsed)
        mods, vk = parsed
        self.assertTrue(mods & MOD_NOREPEAT)
        self.assertEqual(vk, ord("S"))
        self.assertIsNone(parse_hotkey("InvalidKeyXYZ"))

    def test_tab_verification_rejects_non_currency_image(self) -> None:
        bright_tab = Image.new("RGB", (600, 600), (140, 140, 140))
        rep = self.reader.read_stash(bright_tab)
        self.assertFalse(rep.is_valid_tab)
        self.assertIn("Currency", rep.error_message)

    def test_recognition_on_real_screenshot_and_unknown_never_guesses_zero(self) -> None:
        if not SAMPLE_SCREENSHOT.exists():
            self.skipTest("Real screenshot fixture not present")
        img = Image.open(SAMPLE_SCREENSHOT).convert("RGB")
        rep = self.reader.read_stash(img)
        self.assertTrue(rep.is_valid_tab)
        self.assertEqual(rep.slots["divine"].quantity, 514)
        self.assertEqual(rep.slots["greater-exalted-orb"].quantity, 5)
        self.assertEqual(rep.slots["perfect-exalted-orb"].quantity, 0)
        self.assertEqual(rep.slots["perfect-chaos-orb"].quantity, 0)
        # Unreadable low-res JPEG slots must be 'unknown', never guessed 0
        self.assertIn(rep.slots["exalted"].quantity, (281, "unknown"))

    def test_diff_separates_positive_loot_and_negative_map_cost(self) -> None:
        before = {"divine": 2, "exalted": 100, "chaos": "unknown"}
        after = {"divine": 5, "exalted": 85, "chaos": 50}
        pos, cost = compute_snapshot_diffs(before, after)
        self.assertEqual(pos, {"divine": 3})
        self.assertEqual(cost, {"exalted": 15})
        self.assertNotIn("chaos", pos)
        self.assertNotIn("chaos", cost)

    def test_review_dialog_blocks_confirm_until_unknown_resolved(self) -> None:
        before = {"counts": {"divine": 2, "exalted": "unknown"}, "confidences": {"divine": 0.95, "exalted": 0.2}}
        after = {"counts": {"divine": 4, "exalted": 50}, "confidences": {"divine": 0.95, "exalted": 0.9}}
        dlg = ImportReviewDialog(self.cm, None, before, after)
        self.assertFalse(dlg.confirm_btn.isEnabled())
        # Resolve 'unknown' cell in row 1, col 1
        edit = dlg.table.cellWidget(1, 1)
        edit.setText("70")
        self.assertTrue(dlg.confirm_btn.isEnabled())
        dlg._on_confirm()
        self.assertEqual(dlg.result_positives, {"divine": 2})
        self.assertEqual(dlg.result_costs, {"exalted": 20})
        dlg.close()

    def test_pair_consistency_validation(self) -> None:
        s = {"league": "Runes of Aldur", "region": {"x": 0, "y": 0, "w": 600, "h": 600}, "resolution": [1920, 1080]}
        self.assertTrue(MainWindow.validate_snapshot_pair(s, dict(s))[0])
        self.assertFalse(MainWindow.validate_snapshot_pair(s, {**s, "league": "Standard"})[0])
        self.assertFalse(MainWindow.validate_snapshot_pair(s, {**s, "resolution": [2560, 1440]})[0])
        self.assertFalse(MainWindow.validate_snapshot_pair(s, {**s, "region": {"x": 10, "y": 0, "w": 600, "h": 600}})[0])

    def test_map_tracker_gross_cost_net_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tracker = MapTracker(Path(tmp) / "history.json")
            s = tracker.save_session(
                name="T15 Test",
                league="Runes of Aldur",
                currencies={"divine": 3},
                total_divine=2.8,
                total_exalted=1400.0,
                total_items=3,
                duration_seconds=1800.0,
                gross_divine=3.0,
                cost_divine=0.2,
                net_divine=2.8,
            )
            tracker2 = MapTracker(Path(tmp) / "history.json")
            loaded = tracker2.list_sessions()[0]
            self.assertEqual(loaded.gross_divine, 3.0)
            self.assertEqual(loaded.cost_divine, 0.2)
            self.assertEqual(loaded.net_divine, 2.8)
            self.assertAlmostEqual(loaded.divine_per_hour, 5.6, places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)

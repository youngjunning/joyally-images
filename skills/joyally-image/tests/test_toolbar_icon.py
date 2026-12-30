import importlib.util
from pathlib import Path
import unittest

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "audit_toolbar_icon.py"
SPEC = importlib.util.spec_from_file_location("joyally_toolbar_icon_audit", SCRIPT)
assert SPEC and SPEC.loader
TOOLBAR_ICON = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TOOLBAR_ICON)


class ToolbarIconTests(unittest.TestCase):
    def test_tile_and_mark_have_independent_bounds(self):
        icon = Image.new("RGBA", (16, 16), (255, 255, 255, 127))
        icon.paste("teal", (1, 1, 15, 15))
        icon.paste("white", (4, 3, 12, 13))
        result = TOOLBAR_ICON.audit(icon, "teal")
        self.assertEqual(result["outer"]["span"], [14, 14])
        self.assertEqual(result["mark_estimate"]["margins_ltrb"], [4, 3, 4, 3])
        self.assertEqual(result["mark_estimate"]["coverage_pct"], 31.2)

    def test_sparse_shape_and_missing_mark(self):
        icon = Image.new("RGBA", (32, 32))
        icon.paste("black", (15, 0, 17, 32))
        self.assertEqual(TOOLBAR_ICON.audit(icon)["outer"]["coverage_pct"], 6.2)
        self.assertIsNone(TOOLBAR_ICON.audit(icon, "black")["mark_estimate"])

    def test_invalid_inputs(self):
        for size in [(16, 16), (32, 16)]:
            with self.assertRaises(ValueError):
                TOOLBAR_ICON.audit(Image.new("RGBA", size))

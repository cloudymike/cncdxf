"""Offline checks for configurable experimental stock depth."""
from decimal import Decimal
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
from stock_profile import final_z_for_stock, depth_text
from validate_gcode import Limits, validate
from test_validate_gcode import GOOD


class StockProfileTests(unittest.TestCase):
    def test_current_default(self):
        self.assertEqual(final_z_for_stock(), Decimal("-2.1"))
        self.assertEqual(depth_text(final_z_for_stock()), "-2.1")
        self.assertEqual(Limits().min_z, -2.1)

    def test_custom_depth_and_export_precision(self):
        self.assertEqual(final_z_for_stock("2.2", "0.05"), Decimal("-2.25"))
        self.assertEqual(final_z_for_stock("1.5875", "0.1"), Decimal("-1.688"))
        self.assertEqual(final_z_for_stock("1.9", "0"), Decimal("-1.9"))

    def test_invalid_dimensions(self):
        for t, o in (("0", ".1"), ("-1", ".1"), ("NaN", ".1"),
                     ("1.9", "-.1"), ("1.9", "inf"), ("oops", ".1"),
                     ("27", ".1"), ("1e9999", "0")):
            with self.subTest(t=t, o=o), self.assertRaises(ValueError):
                final_z_for_stock(t, o)

    def test_new_default_depth_boundary(self):
        code = GOOD.replace("G1 Z-.5", "G1 Z-2.1")
        self.assertTrue(validate(code).passed)
        self.assertFalse(validate(code.replace("Z-2.1", "Z-2.101")).passed)
        self.assertFalse(validate(code, Limits(min_z=-1.7)).passed)

    def test_cli_depth_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"synthetic.txt"
            p.write_text(GOOD.replace("G1 Z-.5", "G1 Z-2.25"))
            cmd = [sys.executable, str(ROOT/"tools/validate_gcode.py"), str(p)]
            def run(*args):
                return subprocess.run(cmd+list(args), capture_output=True, text=True)
            self.assertEqual(run().returncode, 1)
            self.assertEqual(run("--stock-thickness-mm","2.2","--overcut-mm",".05").returncode, 0)
            self.assertEqual(run("--min-z","-2.25").returncode, 0)
            self.assertEqual(run("--min-z","-2.25","--stock-thickness-mm","2.2").returncode, 2)
            self.assertEqual(run("--overcut-mm","nan").returncode, 2)


if __name__ == "__main__":
    unittest.main()

import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from batch_dxf2gcode import ReviewProfile, add_profile_arguments, selected_profile


class MaterialProfiles(unittest.TestCase):
    def test_default_and_legacy_and_independent_override(self):
        p = argparse.ArgumentParser()
        add_profile_arguments(p)
        default = ROOT / "config/profiles/basswood_1p9_1p6.json"
        legacy = ROOT / "config/profiles/basswood_1p9_1p6_legacy.json"
        self.assertEqual(selected_profile(p.parse_args([])), ReviewProfile.from_file(default))
        self.assertEqual(float(ReviewProfile.from_file(legacy).final_z), -2.0)
        self.assertEqual(float(ReviewProfile.from_file(default).final_z), -2.1)
        self.assertEqual(float(selected_profile(p.parse_args(["--profile",str(legacy),"--stock-thickness-mm","2.0"])).final_z), -2.1)
        self.assertEqual(float(selected_profile(p.parse_args(["--profile",str(default),"--overcut-mm","0.05"])).final_z), -1.95)
        self.assertEqual(float(selected_profile(p.parse_args([])).final_z), -2.1)

    def test_invalid_profile(self):
        data = dict(schema_version=1, stock_thickness_mm="1.9", overcut_mm="0.2", tool_diameter_mm=1.6)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"profile.json"
            for changes in ({"schema_version":2},{"extra":1},{"overcut_mm":"NaN"},{"tool_diameter_mm":True},{"stock_thickness_mm":0},{"tool_diameter_mm":9}):
                with self.subTest(changes=changes):
                    p.write_text(json.dumps(data|changes))
                    with self.assertRaises(ValueError):
                        ReviewProfile.from_file(p)

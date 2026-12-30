"""Offline regression tests; never accesses live CNC configuration."""
from pathlib import Path
import subprocess
import tempfile
import unittest
import sys

SCRIPT = Path(__file__).resolve().parents[1]/"tools/configure_cubiko_2024.py"
# Minimal synthetic fragments: test transformation logic, not DXF2GCODE parsing.
MAIN = """[Version]
config_version = 9.12
[Paths]
import_dir = old
output_dir = old
project_dir = old
autosave_path = True
[Plane_Coordinates]
std_scale = 1.0
[Depth_Coordinates]
axis3_retract = 15.0
axis3_safe_margin = 3.0
axis3_start_mill_depth = 0.0
axis3_slice_depth = -1.5
axis3_mill_depth = -3.0
[Feed_Rates]
f_g1_plane = 400.0
f_g1_depth = 150.0
[General]
automatic_cutter_compensation = False
tool_units = mm
[Cutter_Compensation]
done_by_machine = True
[Route_Optimisation]
default_TSP = False
[Layer_Options]
id_float_separator = :
[Tool_Parameters]
    [[1]]
        diameter = 2.0
[Custom_Actions]
"""
POST = """[Version]
config_version = 8.1
[General]
output_format = .ngc
output_text = G-CODE for LinuxCNC
abs_export = True
code_begin = G64
code_end = M2
repeat_drill_move = True
[Program]
tool_change = T%tool_nr M6
pre_shape_cut = M3 M8
post_shape_cut = M9 M5
lin_mov_drill = G1 Z%ZE%nl
"""
class TestInstaller(unittest.TestCase):
    def test_preview_apply_repeat_and_version_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root/"mock"; project = root/"portable project"
            main = cfg/"config/config.cfg"; post = cfg/"postpro_config/postpro_config.cfg"
            main.parent.mkdir(parents=True); post.parent.mkdir(parents=True)
            main.write_text(MAIN); post.write_text(POST)
            custom = post.with_name("cubiko_grbl.cfg")
            command = [sys.executable,str(SCRIPT),"--config-root",str(cfg),"--project",str(project)]
            def invoke(*args):
                return subprocess.run(command+list(args),capture_output=True,text=True)
            self.assertEqual(invoke().returncode,0)
            self.assertFalse(project.exists()); self.assertFalse(custom.exists())
            self.assertEqual(main.read_text(),MAIN)
            result = invoke("--apply")
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn("axis3_retract = 12.0",main.read_text())
            self.assertIn("id_float_separator = !",main.read_text())
            self.assertIn("axis3_mill_depth = -2.0",main.read_text())
            self.assertIn(str(project/"designs"),main.read_text())
            self.assertEqual(post.read_text(),POST)
            self.assertIn("repeat_drill_move = True",custom.read_text())
            self.assertNotIn("M6",custom.read_text())
            self.assertEqual(len(list((project/"config/dxf2gcode").glob("backup-*"))),1)
            self.assertEqual(invoke("--apply").returncode,0)
            self.assertEqual(len(list((project/"config/dxf2gcode").glob("backup-*"))),1)
            original = main.read_text()
            preview = invoke("--stock-thickness-mm","2.2","--overcut-mm","0.05")
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertIn("axis3_mill_depth = -2.25", preview.stdout)
            self.assertEqual(main.read_text(), original)
            self.assertNotEqual(invoke("--stock-thickness-mm","nan","--apply").returncode,0)
            self.assertEqual(main.read_text(), original)
            self.assertEqual(invoke("--stock-thickness-mm","2.2","--overcut-mm","0.05","--apply").returncode,0)
            self.assertIn("axis3_mill_depth = -2.25", main.read_text())
            legacy_preview = invoke("--layer-separator", ":")
            self.assertEqual(legacy_preview.returncode, 0, legacy_preview.stderr)
            self.assertIn("+id_float_separator = :", legacy_preview.stdout)
            self.assertIn("id_float_separator = !", main.read_text())
            self.assertNotEqual(invoke("--layer-separator", "*", "--apply").returncode, 0)
            self.assertEqual(invoke("--layer-separator", ":", "--apply").returncode, 0)
            self.assertIn("id_float_separator = :", main.read_text())
            self.assertEqual(invoke("--apply").returncode, 0)
            self.assertIn("id_float_separator = !", main.read_text())
            custom.write_text("custom user content")
            self.assertNotEqual(invoke("--apply").returncode,0)
            self.assertEqual(custom.read_text(),"custom user content")
            main.write_text(MAIN.replace("9.12","9.10"))
            self.assertNotEqual(invoke("--apply").returncode,0)

if __name__=="__main__":
    unittest.main()

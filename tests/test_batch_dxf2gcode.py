"""Unit tests for the isolated batch wrapper (no external CAM or GUI needed)."""
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from batch_dxf2gcode import (export_review, isolated_profile, run_cam,
                            POST_HEADER, FORMAT_HEADER, REVIEW_HEADER)


class BatchWrapperTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "example.dxf"
        self.source.write_text("test input")
        self.destination = self.root / "test.nc"

    def test_profile_uses_disposable_paths_and_one_postprocessor(self):
        with patch.dict(os.environ, {"HOME": "/never-use", "XDG_CONFIG_HOME": "/never-use",
                                     "DISPLAY": ":99", "QT_QPA_PLATFORM": "wayland"}):
            env = isolated_profile(self.root / "sandbox")
        home = Path(env["HOME"])
        self.assertEqual(home, self.root / "sandbox/home")
        profile = Path(env["XDG_CONFIG_HOME"]) / "dxf2gcode"
        main = (profile / "config/config.cfg").read_text()
        for expected in ("automatic_cutter_compensation = False", "done_by_machine = False",
                         "axis3_retract = 12.0", "axis3_mill_depth = -2.0",
                         "id_float_separator = !", str(self.root / "sandbox/project/designs")):
            self.assertIn(expected, main)
        self.assertEqual([p.name for p in (profile / "postpro_config").iterdir()],
                         ["cubiko_grbl.cfg"])
        self.assertEqual(env["QT_QPA_PLATFORM"], "xcb")
        self.assertNotIn("DISPLAY", env)

    @staticmethod
    def fake_cam(command, work, env, timeout):
        assert command[:5] == ["xvfb-run", "-a", "dxf2gcode", "--quiet", "--export"]
        assert Path(command[-1]).read_text() == "test input"
        assert Path(env["HOME"]).is_relative_to(work)
        Path(command[-2]).write_text(
            f"(Generated with: DXF2GCODE)\n{POST_HEADER}\n{FORMAT_HEADER}\nM5 M2\n"
        )
        return "fake log"

    @patch("batch_dxf2gcode.shutil.which", return_value="/fake/program")
    def test_export_never_overwrites_and_cleans_temporary_profile(self, _):
        with patch("batch_dxf2gcode.run_cam", side_effect=self.fake_cam) as cam:
            self.assertEqual(export_review(self.source, self.destination), "fake log")
            work = cam.call_args.args[1]
            self.assertFalse(work.exists())
            self.assertTrue(self.destination.read_text().startswith(REVIEW_HEADER))
            with self.assertRaises(FileExistsError):
                export_review(self.source, self.destination)
            cam.assert_called_once()

    @patch("batch_dxf2gcode.shutil.which", return_value="/fake/program")
    def test_missing_output_or_wrong_dialect_does_not_publish(self, _):
        def wrong(command, *args):
            Path(command[-2]).write_text("(Used Postprocessor: postpro_config.cfg)\nM2\n")
            return ""
        for fake in (lambda *args: "", wrong):
            with self.subTest(fake=fake), patch("batch_dxf2gcode.run_cam", side_effect=fake):
                with self.assertRaises(RuntimeError):
                    export_review(self.source, self.destination)
                self.assertFalse(self.destination.exists())

    @patch("batch_dxf2gcode.shutil.which", return_value=None)
    def test_missing_dependencies_fail_closed(self, _):
        with self.assertRaisesRegex(RuntimeError, "Missing xvfb-run"):
            export_review(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_process_timeout_and_nonzero_exit(self):
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            run_cam([sys.executable, "-c", "import time; time.sleep(30)"],
                    self.root, os.environ.copy(), 1)
        with self.assertRaisesRegex(RuntimeError, r"failed \(7\)"):
            run_cam([sys.executable, "-c", "raise SystemExit(7)"],
                    self.root, os.environ.copy(), 5)


if __name__ == "__main__":
    unittest.main()

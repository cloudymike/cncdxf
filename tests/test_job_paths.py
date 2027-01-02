"""Job layout and exclusive publication without CAM or hardware."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from job_paths import JobPaths


class JobPathTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.job = self.root / "trial 02.v1"
        self.paths = JobPaths.new(self.job)
        self.paths.publish({"evidence/review.json": b"{}"})

    def test_basename_and_invalid_paths(self):
        paths = JobPaths.existing(self.job)
        self.assertEqual(paths.milling, self.job / "trial 02.v1_milling.nc")
        self.assertEqual(paths.air, self.job / "trial 02.v1_aircut.nc")
        for path in (Path("."), Path("/"), self.root / ".." / "trial",
                     self.root / "bad\nname", self.root / " ", self.root / ("x"*250),
                     self.root / "missing" / "job"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                JobPaths.new(path)
        alias = self.root / "alias"
        alias.symlink_to(self.job)
        with self.assertRaises(ValueError):
            JobPaths.existing(alias)
        with self.assertRaises(FileExistsError):
            JobPaths.new(alias)

    def test_mixed_or_redirected_evidence_refused(self):
        legacy = self.job / "review.json"
        legacy.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Mixed"):
            JobPaths.existing(self.job)
        legacy.unlink()
        self.paths.evidence.rename(self.root / "elsewhere")
        self.paths.evidence.symlink_to(self.root / "elsewhere")
        with self.assertRaisesRegex(ValueError, "symbolic"):
            JobPaths.existing(self.job)

    def test_failed_publication_preserves_existing_files(self):
        paths = self.paths
        paths.air_report.write_bytes(b"original")
        with self.assertRaises(FileExistsError):
            paths.publish_air("air", "report")
        self.assertEqual(paths.air_report.read_bytes(), b"original")
        self.assertFalse(paths.air.exists())
        paths.air.write_bytes(b"original air")
        with self.assertRaises(FileExistsError):
            paths.publish_air("air", "report")
        self.assertEqual(paths.air.read_bytes(), b"original air")
        other = JobPaths.new(self.root / "other")
        with self.assertRaises(FileNotFoundError):
            other.publish({"source.dxf": b"test", "missing/file": b""})
        self.assertFalse(other.root.exists())

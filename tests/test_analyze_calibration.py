"""All data generated below is synthetic and used only in memory/temp files."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from analyze_calibration import FIELDS, DataError, analyze, read_csv, markdown

SCRIPT = Path(__file__).resolve().parents[1]/"tools/analyze_calibration.py"


def row(test_id="synthetic-1", **overrides):
    result = dict(zip(FIELDS, [""]*len(FIELDS)))
    result.update(test_id=test_id,date="2026-12-28",material="synthetic basswood",
                  thickness_mm="1.59",tool_id="16",diameter_mm="1.6",rpm_commanded="10000",
                  feed_xy_mm_min="250",feed_z_mm_min="40",stepdown_mm=".5",
                  final_z_mm="-1.7",retract_mm="12",feature="square X",
                  nominal_dimension_mm="20",measured_dimension_mm="20.05",edge_quality="good",
                  burning="no",tearout="no",chatter="no",tab_width_mm="2",
                  tab_remaining_mm=".4",gcode_path="synthetic.txt",gcode_sha256="a"*64,
                  result="pass",notes="Synthetic fixture, never machine evidence")
    result.update(overrides)
    return result


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.file = Path(self.temp.name)/"sample.csv"

    def write(self, rows, fields=FIELDS):
        with self.file.open("w",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        return self.file

    def report(self, rows, **kwargs):
        return analyze(read_csv(self.write(rows)),**kwargs)

    def test_empty_header_only(self):
        out=self.report([])
        self.assertEqual(out["observations"],0)
        self.assertEqual(out["profiles"],[])
        self.assertIn("No calibration observations",markdown(out))

    def test_metrics_boundary_and_candidate(self):
        out=self.report([row("a",measured_dimension_mm="20.10"),
                         row("b",measured_dimension_mm="19.90"),
                         row("c",measured_dimension_mm="20.00")])
        p=out["profiles"][0]
        self.assertEqual(p["summary"]["within_tolerance"],3)
        self.assertEqual(p["summary"]["mean_signed_error_mm"],0)
        self.assertAlmostEqual(p["summary"]["mean_absolute_error_mm"],.2/3)
        self.assertEqual(p["summary"]["max_absolute_error_mm"],.1)
        self.assertEqual(p["status"],"candidate for human review")

    def test_failure_and_missing_measurement_not_dropped(self):
        p=self.report([row("a"),row("b",result="fail",measured_dimension_mm="20.5",burning="yes"),
                       row("c",result="aborted",measured_dimension_mm="")])["profiles"][0]
        s=p["summary"]
        self.assertEqual(s["observations"],3)
        self.assertEqual(s["measured_count"],2)
        self.assertEqual(s["outside_tolerance"],1)
        self.assertEqual(s["nonpass_rows"],2)
        self.assertEqual(s["adverse_flags"],1)
        self.assertEqual(p["status"],"further evidence required")

    def test_exact_setup_groups_and_feature_nominal_groups(self):
        p=self.report([row("a"),row("b",feed_xy_mm_min="200"),
                       row("c",thickness_mm="1.60"),row("a",feature="circle",nominal_dimension_mm="10",measured_dimension_mm="10"),
                       row("a",feature="circle",nominal_dimension_mm="6",measured_dimension_mm="6")])["profiles"]
        self.assertEqual(len(p),3)
        self.assertEqual(max(len(x["features"]) for x in p),3)

    def test_distinct_tests_not_observation_count(self):
        p=self.report([row("a",measured_dimension_mm="20.01"),row("a",measured_dimension_mm="20.02"),
                       row("a",measured_dimension_mm="20.03")])["profiles"][0]
        self.assertEqual(p["summary"]["distinct_tests"],1)
        self.assertEqual(p["summary"]["observations"],3)
        self.assertEqual(p["status"],"further evidence required")

    def test_unknown_edges_observations_and_hash(self):
        p=self.report([row("a",gcode_sha256="",tearout="",edge_quality=""),row("b"),row("c")])["profiles"][0]
        self.assertEqual(p["summary"]["unknown_flags"],1)
        self.assertEqual(p["summary"]["missing_provenance"],1)
        self.assertEqual(p["summary"]["edge_not_confirmed_good"],1)
        self.assertEqual(p["status"],"further evidence required")

    def test_one_feature_lacks_replicates(self):
        p=self.report([row("a"),row("b"),row("c"),row("a",feature="square Y")])["profiles"][0]
        self.assertEqual(p["summary"]["distinct_tests"],3)
        self.assertEqual(p["status"],"further evidence required")

    def test_outside_profile_limit_is_retained_not_candidate(self):
        p=self.report([row(x,retract_mm="5") for x in "abc"])["profiles"][0]
        self.assertEqual(p["summary"]["observations"],3)
        self.assertIn("outside project",str(p["reasons"]))
        self.assertEqual(p["status"],"further evidence required")

    def test_invalid_rows(self):
        for kwargs in ({"measured_dimension_mm":"NaN"},{"rpm_commanded":"inf"},{"diameter_mm":"-1"},
                       {"final_z_mm":"1.7"},{"error_mm":"3"},{"result":"pass","measured_dimension_mm":""},
                       {"test_id":""},{"date":"bad"},{"burning":"maybe"},{"gcode_sha256":"bad"},
                       {"tab_width_mm":""},{"tab_remaining_mm":"2"},{"rpm_commanded":"1e999999"},
                       {"tool_id":"Ⅳ"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(DataError):
                read_csv(self.write([row(**kwargs)]))

    def test_conflicting_test_identity_and_duplicate(self):
        for data in ([row("a"),row("a",feed_xy_mm_min="200")],
                     [row("a"),row("a",notes="changed note only")]):
            with self.subTest(data=data), self.assertRaises(DataError):
                read_csv(self.write(data))

    def test_bad_header_and_row_width(self):
        self.file.write_text("unknown,columns\n1,2\n")
        with self.assertRaises(DataError):
            read_csv(self.file)
        self.write([])
        with self.file.open("a") as f:
            f.write("only,three,fields\n")
        with self.assertRaises(DataError):
            read_csv(self.file)

    def test_cli_json_source_unchanged(self):
        path=self.write([row("a"),row("b"),row("c")])
        before=path.read_bytes()
        r=subprocess.run([sys.executable,str(SCRIPT),str(path),"--format","json"],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)["observations"],3)
        self.assertEqual(path.read_bytes(),before)
        r=subprocess.run([sys.executable,str(SCRIPT),str(path),"--tolerance-mm","-1"],capture_output=True)
        self.assertEqual(r.returncode,2)


if __name__=="__main__":
    unittest.main()

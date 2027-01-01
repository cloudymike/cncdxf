"""Diagnostic tests: HTTP objects mocked; no ports, UGS session, or CNC access."""
import contextlib
import http.client
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cnc_diagnostics import (
    HOST, STATUS_PATH, TIMEOUT_SECONDS, MAX_BYTES,
    get_experimental_status, inspect_console, inspect_status, main,
)

PAYLOAD = b'{"state":"Idle","machineCoord":{"x":12,"y":3,"z":-4},"workCoord":{"x":2,"y":3,"z":4},"feedSpeed":0,"spindleSpeed":0}'


class DiagnosticTests(unittest.TestCase):
    @patch("cnc_diagnostics.http.client.HTTPConnection")
    def test_one_fixed_get(self, factory):
        connection = factory.return_value
        response = connection.getresponse.return_value
        response.status = 200
        response.getheader.return_value = "application/json; charset=utf-8"
        response.read.return_value = PAYLOAD
        result = get_experimental_status(8080, disconnected_confirmed=True)
        factory.assert_called_once_with(HOST, 8080, timeout=TIMEOUT_SECONDS)
        self.assertEqual(HOST, "127.0.0.1")
        self.assertEqual(STATUS_PATH, "/api/v1/status/getStatus")
        connection.request.assert_called_once_with(
            "GET", STATUS_PATH, headers={"Accept": "application/json"})
        response.read.assert_called_once_with(MAX_BYTES + 1)
        connection.close.assert_called_once()
        self.assertEqual(result["reported_fields"]["state"], "Idle")
        self.assertEqual(result["missing_fields"], [])

    @patch("cnc_diagnostics.http.client.HTTPConnection")
    def test_disconnected_and_port_guard(self, factory):
        for port, confirmation in ((8080, False), (0, True), (65536, True), ("8080", True), (True, True)):
            with self.subTest(port=port, confirmation=confirmation), self.assertRaises(ValueError):
                get_experimental_status(port, disconnected_confirmed=confirmation)
        factory.assert_not_called()

    @patch("cnc_diagnostics.http.client.HTTPConnection")
    def test_no_retry_on_failure_or_redirect(self, factory):
        for status, media_type, payload in (
            (302, "application/json", PAYLOAD),
            (404, "application/json", PAYLOAD),
            (200, "text/html", PAYLOAD),
            (200, "application/json", b'{}'),
            (200, "application/json", b'a' * (MAX_BYTES + 1)),
        ):
            factory.reset_mock()
            connection = factory.return_value
            response = connection.getresponse.return_value
            response.status = status
            response.getheader.return_value = media_type
            response.read.return_value = payload
            with self.subTest(status=status, media_type=media_type), self.assertRaises(ValueError):
                get_experimental_status(8080, disconnected_confirmed=True)
            connection.request.assert_called_once()
            connection.close.assert_called_once()
            if status != 200:
                response.read.assert_not_called()

    @patch("cnc_diagnostics.http.client.HTTPConnection")
    def test_transport_exception_closes(self, factory):
        connection = factory.return_value
        for error in (TimeoutError("timeout"), ConnectionRefusedError("refused"),
                      http.client.RemoteDisconnected("lost")):
            factory.reset_mock()
            connection.request.side_effect = error
            with self.subTest(error=error), contextlib.redirect_stderr(io.StringIO()) as err, \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["probe", "--port", "8080", "--confirm-disconnected"]), 1)
                self.assertIn("Diagnostic unavailable", err.getvalue())
                self.assertEqual(out.getvalue(), "")
            connection.request.assert_called_once()
            connection.close.assert_called_once()

    def test_status_parser_no_default_values(self):
        result = inspect_status(b'{"state":"Alarm","undocumented":"preserved"}')
        self.assertEqual(result["reported_fields"], {"state": "Alarm"})
        self.assertEqual(result["raw_status"]["undocumented"], "preserved")
        self.assertIn("machineCoord", result["missing_fields"])
        for payload in (b"not json", b"[]", b'{"state": NaN}', b'{"state":1e999}',
                        b'{"state":0,"state":1}', b'{"not_status":1}', b"\xff"):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                inspect_status(payload)

    @patch("cnc_diagnostics.http.client.HTTPConnection")
    def test_offline_combined_report(self, factory):
        with tempfile.TemporaryDirectory() as directory:
            console = Path(directory) / "console.txt"
            status = Path(directory) / "status.json"
            transcript = "<Alarm|MPos:1,2,3>\nALARM:1\n[G92:0,0,0]\n[GC:G0 G54]\n"
            console.write_text(transcript)
            status.write_bytes(PAYLOAD)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["inspect", "--console", str(console),
                                       "--status-json", str(status)]), 0)
            report = json.loads(out.getvalue())
            self.assertTrue(report["diagnostic_only"])
            self.assertFalse(report["machining_approved"])
            self.assertEqual(report["source"], "saved-evidence-offline")
            self.assertEqual(report["console"]["raw_console"], transcript)
            self.assertEqual(report["console"]["error_lines"], ["ALARM:1"])
            self.assertEqual(report["console"]["status_lines"], ["<Alarm|MPos:1,2,3>"])
            self.assertEqual(report["console"]["offset_lines"], ["[G92:0,0,0]"])
            self.assertEqual(report["console"]["modal_lines"], ["[GC:G0 G54]"])
            self.assertEqual(report["pendant"]["reported_fields"]["state"], "Idle")
            self.assertEqual(console.read_text(), transcript)
            self.assertEqual(status.read_bytes(), PAYLOAD)
        factory.assert_not_called()

    @patch("cnc_diagnostics.http.client.HTTPConnection")
    def test_cli_refuses_unsafe_options(self, factory):
        for argv in (
            [], ["inspect"], ["probe", "--port", "8080"],
            ["probe", "--port", "8080", "--confirm-disconnected", "--host", "example.com"],
            ["probe", "--port", "8080", "--confirm-disconnected", "--path", "/"],
            ["probe", "--port", "8080", "--confirm-disconnected", "--method", "POST"],
        ):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(argv)
        factory.assert_not_called()

    def test_empty_incomplete_console_is_evidence_not_snapshot(self):
        result = inspect_console(b"error:2\n")
        self.assertEqual(result["status_lines"], [])
        self.assertEqual(result["error_lines"], ["error:2"])


if __name__ == "__main__":
    unittest.main()

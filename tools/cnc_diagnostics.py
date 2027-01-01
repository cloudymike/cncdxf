#!/usr/bin/env python3
"""Optional UGS diagnostic evidence, never a machine snapshot or approval."""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

# Third-party client source documents this exact route; UGS 2.1.17 not verified.
# No other URL, path, command, method, serial access, or request body is accepted.
STATUS_PATH = "/api/v1/status/getStatus"
HOST = "127.0.0.1"
TIMEOUT_SECONDS = 3
MAX_BYTES = 256 * 1024
OBSERVED_FIELDS = ("state", "machineCoord", "workCoord", "feedSpeed", "spindleSpeed")
WARNING = (
    "DIAGNOSTICS ONLY — not live-state verification, a machine snapshot, or machining approval. "
    "A UGS response does not establish G54, G92, TLO, modal state, homing, or travel."
)


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_limited(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Diagnostic input too large (256 KiB limit)")
    return data


def inspect_status(data):
    if len(data) > MAX_BYTES:
        raise ValueError("Status payload too large (256 KiB limit)")
    obj = json.loads(data.decode("utf-8"), parse_constant=reject_constant,
                     object_pairs_hook=unique_keys)
    if not isinstance(obj, dict):
        raise ValueError("Expected status JSON object")
    # Also reject overflowed numbers (e.g. 1e999) at any nesting level.
    json.dumps(obj, allow_nan=False)
    found = {key: obj[key] for key in OBSERVED_FIELDS if key in obj}
    if not found:
        raise ValueError("No recognized Pendant status fields")
    return {
        "reported_fields": found,
        "missing_fields": [key for key in OBSERVED_FIELDS if key not in obj],
        "raw_status": obj,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def inspect_console(data):
    """Preserve pasted evidence, including alarms/non-Idle status; not a parser for preflight."""
    raw = data.decode("utf-8")
    lines = [line.strip() for line in raw.splitlines()]
    return {
        "status_lines": [line for line in lines if re.fullmatch(r"<[^<>]+>", line)],
        "offset_lines": [line for line in lines if re.match(r"\[(?:G54|G92|TLO):", line)],
        "modal_lines": [line for line in lines if line.startswith("[GC:")],
        "error_lines": [line for line in lines if re.search(r"(?i)(?:^|\s)(?:alarm|error):", line)],
        "raw_console": raw,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def get_experimental_status(port, *, disconnected_confirmed=False):
    """Perform one candidate endpoint request for a disconnected local test only."""
    if disconnected_confirmed is not True:
        raise ValueError("Experiment requires confirmation that the CNC is physically disconnected")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Port must be in 1..65535")
    # HTTPConnection has no automatic redirects, environment proxy, or retries.
    connection = http.client.HTTPConnection(HOST, port, timeout=TIMEOUT_SECONDS)
    try:
        connection.request("GET", STATUS_PATH, headers={"Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Unexpected HTTP status {response.status}; no retry or redirect")
        media_type = (response.getheader("Content-Type") or "").split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            raise ValueError("Expected application/json response")
        return inspect_status(response.read(MAX_BYTES + 1))
    finally:
        connection.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    offline = modes.add_parser("inspect", help="inspect saved evidence offline; no network")
    offline.add_argument("--console", type=Path, help="saved UGS console transcript")
    offline.add_argument("--status-json", type=Path, help="saved Pendant JSON response")
    probe = modes.add_parser("probe", help="experimental one-shot local GET; disconnected CNC only")
    probe.add_argument("--port", type=int, required=True, help="actual local Pendant HTTP port")
    probe.add_argument("--confirm-disconnected", action="store_true", required=True,
                       help="confirm CNC physically disconnected; endpoint not verified for UGS 2.1.17")
    args = parser.parse_args(argv)
    result = dict(schema_version=1, diagnostic_only=True, machining_approved=False,
                  warning=WARNING, collected_at_utc=datetime.now(timezone.utc).isoformat())
    try:
        if args.mode == "inspect":
            if not (args.console or args.status_json):
                parser.error("inspect requires --console or --status-json")
            result["source"] = "saved-evidence-offline"
            if args.console:
                result["console"] = inspect_console(read_limited(args.console))
            if args.status_json:
                result["pendant"] = inspect_status(read_limited(args.status_json))
        else:
            result["source"] = "experimental-disconnected-loopback-probe"
            result["endpoint"] = STATUS_PATH
            result["ugs_version_verified"] = False
            result["pendant"] = get_experimental_status(
                args.port, disconnected_confirmed=args.confirm_disconnected)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, UnicodeError, http.client.HTTPException, RecursionError) as exc:
        print(f"Diagnostic unavailable: {exc}. No fallback or machine action attempted.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

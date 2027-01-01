# Optional UGS diagnostics (experimental)

Purpose: help investigate a failed or unexpected cut without adding controller
interaction to the normal workflow. None of this replaces the existing offline
`cnc_job.py` snapshot and air/cut checks, physical preflight, or proof of safe
travel. No new requirement for routine work.

## Use now: collect saved evidence

After stopping safely and with motion ceased, save a copy of the UGS console
transcript (including errors/alarms and whatever state reports are available)
as a local file. The diagnostic tool needs no UGS connection. It preserves raw
evidence and separates status, G54/G92/TLO, modal, and error lines. Unlike the
preflight parser, it accepts incomplete or non-Idle evidence for debugging.
For example:

```bash
python3 tools/cnc_diagnostics.py inspect --console projects/reviews/ugs-console.txt
```

If a Pendant JSON response is available, inspect it offline as well:

```bash
python3 tools/cnc_diagnostics.py inspect \
    --console projects/reviews/ugs-console.txt \
    --status-json projects/reviews/ugs-status.json
```

Either file alone is accepted. Output is JSON on stdout; save to a new local
file if desired. Missing status fields are explicit, not filled with zeroes.
The tool records input hashes and raw evidence, not a fresh machine state.
Keep diagnostic files in ignored `projects/reviews/`; review raw content for
private paths or other sensitive data before sharing. Do not use this JSON as a
machine snapshot, feed it to preflight, or infer motion permission from it.

## Research: how might UGS expose state?

- [UGS upstream discussion #2072](https://github.com/winder/Universal-G-Code-Sender/discussions/2072)
  confirms a web/HTTP API (maintainer response).
- [UGS project website](https://winder.github.io/ugs_website/) describes the web
  pendant for monitoring and control. This is not a read-only server.
- A [2019 Fab Academy experiment](https://fabacademy.org/2019/labs/vancouver/students/peter-holm/assignment15.html)
  describes retrieving state through a GET status endpoint and demonstrates why
  HTTP method alone is not a safety boundary (other GET routes can control motion).
- Third-party [UGS-MCP client, pinned revision ec3f442](https://glama.ai/mcp/servers/zackpeters93/ugs-mcp/blob/ec3f4425c8406078c2ca5d1492a956cea355a182/ugs_mcp/ugs_client.py)
  uses `GET /api/v1/status/getStatus` and reads fields named `state`,
  `machineCoord`, `workCoord`, `feedSpeed`, `spindleSpeed`. This is evidence for
  a candidate route, not upstream verification for the owner's UGS **2.1.17**.
  The exact version's implementation and response schema could not be independently
  verified; no actual UGS response or hardware interaction was tested here.

A status response may help explain differences between displayed machine/work
positions, feed, spindle and state. It is not evidence of active G54, G92, TLO,
all modal state, reliable homing, actual travel, or the physical setup. In
particular, machine minus work position is not sufficient to distinguish G54
from other offsets. Continue using fresh console reports for preflight.

## Optional disconnected-only candidate probe

Start with offline inspection. If investigating the Pendant, **physically disconnect
the CNC from the computer first** (no motion possible). Do not enable network
services on a connected machine for this experiment. With UGS running disconnected,
verify whether your installed version has the Pendant and what local port it uses.
Only on a trusted local system, with the machine disconnected, a one-shot
experimental probe can be made:

```bash
python3 tools/cnc_diagnostics.py probe --port PORT --confirm-disconnected
```

Replace `PORT` with the actual port reported by your installed UGS, not an assumed
default. The flag is an operator assertion, not a sensor. Confirm the installed
version and compare the response against the actual UI (while disconnected).
If the endpoint is absent or the response differs, stop and capture the details;
do not try random endpoints or infer a working integration. The raw response
can help establish schema before designing any future integration.

The client has a literal IPv4 loopback address, one fixed GET path, no request
body, no configurable host/URL/path/method, no serial client, no automatic
redirect or retry, a 3-second socket timeout, a 256 KiB response limit, and
requires a successful JSON object. This restricts the *client*, not the Pendant
server. UGS may listen on network interfaces and expose control routes; do not
expose the Pendant on a shared network or change firewall/security settings as
part of this workflow. If listening cannot be restricted appropriately, skip
this experiment. Do not install an extra control bridge or open another serial
connection while UGS owns the port.

Tests use mock HTTP only. Until the version and route behavior are verified,
the probe is deliberately not supported on a physically connected CNC. Any
future live integration needs a separate reviewed change and validation. The
normal job flow remains unchanged.

# Controller snapshots
Owner supplied these UGS console outputs in the CNC setup conversation. Transcribed verbatim, including firmware-specific labels and spelling. The date/time of query was not recorded in the output. These are observations, not an executable restore script or proof that they are original factory defaults. Do not replay the settings or change firmware. Re-query read-only `$I`, `$$`, `$G` if comparison is needed.

The [2026-12-29 air-cut session snapshot](aircut_session_2026-12-29.json)
records owner-reported XYZ MPos/G54, idle state and zero G92/TLO. Its
machine limits are explicitly nominal-unverified assumptions, not factory
or measured usable bounds. Refresh the readings and independently verify
travel for each use; see [air-cut workflow](../../docs/aircut.md). It is
not a controller command or a restore script.

The Test 02 [air-start](square_test02_aircut_start_2026-12-29.json) and
[post-air/machining-start](square_test02_aircut_end_2026-12-29.json)
snapshots record the reported recalibrated G54, zero G92/TLO and XYZ
positions. A prior report with nonzero G92 is transcribed in
[the Test 02 record](../../docs/results/square_20mm_test02_2026-12-29.md)
and is intentionally not validator-ready. These are historical nominal
bounds and owner readings only; never replay them or reuse them as a
fresh session without actual readback and physical verification.

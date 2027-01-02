"""Disposable exact-coupon comparison. Programmed estimates only, no machining approval."""
import json
import math
from pathlib import Path
import tempfile

from batch_dxf2gcode import continuous_export
import pocket_coupon as coupon


def measure(code, strategy, mode="full", clearance=None):
    """Only the screened coupon dialect, with separate Z and XY blocks."""
    path = coupon.screen_path(code, coupon.layout(), strategy, mode, clearance)
    limits = coupon.Limits(fixture=coupon.load_fixture(coupon.FIXTURE),
                           min_z=-2.1, spindle_strategy=strategy)
    _, report, _ = coupon.generate(code, coupon.OFFSET, limits)
    xy = z = feed = None
    vertical = cutting = feed_s = dwell_s = rapid_s = 0
    rapids = 0
    path_arcs = 0
    for line in code.splitlines():
        w = dict(coupon.parse_line(line)[0])
        feed = w.get("F", feed)
        g = w.get("G")
        if g == 4:
            dwell_s += w["P"]
        if "Z" in w:
            distance = abs(w["Z"] - z) if z is not None else 0
            vertical += distance
            z = w["Z"]
            rapid_distance = distance
        elif "X" in w:
            end = w["X"], w["Y"]
            distance = math.dist(xy, end) if xy else 0
            # Equal independent axis limits, coordinated linear rapid.
            rapid_distance = max(abs(a-b) for a, b in zip(xy, end)) if xy else 0
            if g == 2:
                i, j = w["I"], w["J"]
                # Exact screen guarantees two semicircles per ring and quarter corners.
                angle = math.pi if path_arcs < 310 else math.pi / 2
                path_arcs += 1
                distance = angle * math.hypot(i, j)
            if z < 0:
                cutting += distance
            xy = end
        else:
            continue
        if g == 0:
            rapids += 1
            rapid_s += 60 * rapid_distance / 2000
        else:
            feed_s += 60 * distance / feed
    return dict(motions=report.moves, rapids=rapids, arcs=report.arc_moves,
                cycles=path["spindle_cycles"], vertical_mm=vertical, cutting_xy_mm=cutting,
                feed_s=feed_s, dwell_s=dwell_s, rapid_s=rapid_s,
                estimated_s=feed_s + dwell_s + rapid_s)


def compare(baseline):
    continuous = continuous_export(baseline, coupon.PROFILE)
    rows = {"baseline": measure(baseline, "per_shape"),
            "continuous": measure(continuous, "continuous")}
    for mode, height in (("local", 1), ("radial", None)):
        linked = coupon.linked_export(continuous, mode, height)
        rows[mode] = measure(linked, "continuous", mode, height)
    return {name: dict(values={k: round(v, 3) for k, v in row.items()},
                       delta_from_baseline={k: round(v - rows["baseline"][k], 3)
                                            for k, v in row.items()})
            for name, row in rows.items()}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        job = Path(tmp) / "coupon"
        coupon.prepare(job)
        print(json.dumps(compare((job / "coupon_milling.nc").read_text()), indent=2))

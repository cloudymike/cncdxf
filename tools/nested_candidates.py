"""Exact repository DXF/plan pairs for the bounded nested-retention experiments."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Do not admit modified bytes or arbitrary imported geometry to the deeper profile.
PREFLIGHT = ("05_decorative_frame", "07_lantern_window")
REVIEW = PREFLIGHT + ("03_flower", "04_butterfly")


def reference_pair(source_sha256, plan_bytes, *, preflight=False):
    """Return the exact checked-in pair; None for unknown or modified inputs."""
    for name in PREFLIGHT if preflight else REVIEW:
        source = ROOT / "designs/examples" / (name + ".dxf")
        plan = ROOT / "config/tabs" / (name + "_nested.json")
        plans = [plan]
        if name == "07_lantern_window":
            plans.append(plan.with_name(name + "_nested_07mm.json"))
        if hashlib.sha256(source.read_bytes()).hexdigest() == source_sha256:
            for candidate in plans:
                if candidate.read_bytes() == plan_bytes:
                    return source, candidate
    return None

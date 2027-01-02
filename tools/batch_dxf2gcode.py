#!/usr/bin/env python3
"""Generate an offline, UNAPPROVED DXF2GCODE review export in an isolated profile."""
from __future__ import annotations

import argparse
import json
import os
import math
import re
from dataclasses import dataclass
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile

from configure_cubiko_2024 import prepare, replace
from spindle_strategy import STRATEGIES, check_strategy, shape_cycles
from validate_gcode import Limits, parse_line, validate
from stock_profile import DEFAULT_THICKNESS_MM, DEFAULT_OVERCUT_MM, final_z_for_stock

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "config/dxf2gcode/original"
POST_HEADER = "(Used Postprocessor: cubiko_grbl.cfg)"
FORMAT_HEADER = "(Output format description: G-CODE for Cubiko GRBL)"
REVIEW_HEADER = "(BATCH REVIEW ONLY - NOT APPROVED FOR MACHINING)\n"


@dataclass(frozen=True)
class ReviewProfile:
    stock_thickness_mm: str = DEFAULT_THICKNESS_MM
    overcut_mm: str = DEFAULT_OVERCUT_MM
    tool_diameter_mm: float = 1.6

    def __post_init__(self):
        final_z_for_stock(self.stock_thickness_mm, self.overcut_mm)
        if (isinstance(self.tool_diameter_mm, bool) or
                not math.isfinite(self.tool_diameter_mm) or
                not 0.8 <= self.tool_diameter_mm <= 3.0):
            raise ValueError("Review tool diameter must be 0.8–3.0 mm")

    @classmethod
    def from_file(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        required = {"schema_version", "stock_thickness_mm", "overcut_mm", "tool_diameter_mm"}
        if not isinstance(data, dict) or set(data) != required or type(data["schema_version"]) is not int or data["schema_version"] != 1:
            raise ValueError("Expected schema-1 profile with stock thickness, overcut and tool diameter")
        if not all(type(data[key]) in (str, int, float) for key in required - {"schema_version"}):
            raise ValueError("Profile dimensions must be decimal strings or numbers")
        return cls(str(data["stock_thickness_mm"]), str(data["overcut_mm"]), float(data["tool_diameter_mm"]))

    @property
    def final_z(self):
        return final_z_for_stock(self.stock_thickness_mm, self.overcut_mm)


def add_profile_arguments(parser):
    # Leave individual defaults as None: they must not override a selected JSON.
    defaults = ReviewProfile()
    parser.add_argument("--profile", type=Path, metavar="JSON",
                        help="schema-1 material/tool profile; omit for built-in defaults; explicit flags override individual fields")
    parser.add_argument("--stock-thickness-mm", metavar="MM",
                        help=f"stock thickness (built-in: {defaults.stock_thickness_mm} mm)")
    parser.add_argument("--overcut-mm", metavar="MM",
                        help=f"nonnegative cut-through allowance into sacrificial backing (built-in: {defaults.overcut_mm} mm)")
    parser.add_argument("--tool-diameter-mm", type=float, metavar="MM",
                        help=f"installed cutter diameter (built-in: {defaults.tool_diameter_mm} mm; supported: 0.8–3.0 mm)")


def selected_profile(args):
    base = ReviewProfile.from_file(args.profile) if args.profile else ReviewProfile()
    return ReviewProfile(
        base.stock_thickness_mm if args.stock_thickness_mm is None else args.stock_thickness_mm,
        base.overcut_mm if args.overcut_mm is None else args.overcut_mm,
        base.tool_diameter_mm if args.tool_diameter_mm is None else args.tool_diameter_mm,
    )


def isolated_profile(work: Path, *, automatic_compensation: bool = False,
                     review_profile: ReviewProfile = ReviewProfile()) -> dict[str, str]:
    """Use the same version-checked preparation as the installer, without applying it."""
    if type(automatic_compensation) is not bool:
        raise ValueError("Automatic compensation must be boolean")
    home = work / "home"
    config = home / ".config"
    profile = config / "dxf2gcode"
    project = work / "project"
    for folder in (profile / "config", profile / "postpro_config",
                   project / "designs", project / "gcode", project / "projects",
                   home / ".cache", home / ".local/share", home / ".local/state",
                   work / "runtime"):
        folder.mkdir(parents=True)
    (work / "runtime").chmod(0o700)
    main, post = prepare(
        (ORIGINAL / "config.cfg").read_text(),
        (ORIGINAL / "postpro_config.cfg").read_text(),
        project, review_profile.final_z,
    )
    # Only the default tool (tool 1) is used for neutral-layer review DXFs.
    # Do not globally replace other table entries or touch the live profile.
    main, count = re.subn(r"(?m)^(    \[\[1\]\]\n        diameter = )[^\n]+$",
                          lambda m: m[1] + str(review_profile.tool_diameter_mm), main)
    if count != 1:
        raise ValueError("Default tool diameter entry not found")
    if automatic_compensation:
        main = replace(main, "automatic_cutter_compensation", "True")
    (profile / "config/config.cfg").write_text(main)
    # Quiet mode on some releases uses the first postprocessor. Supply only
    # the Cubiko dialect in this disposable profile, not the LinuxCNC default.
    (profile / "postpro_config/cubiko_grbl.cfg").write_text(post)
    env = os.environ.copy()
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "QT_QPA_PLATFORM",
                "QT_QPA_PLATFORM_PLUGIN_PATH", "QT_PLUGIN_PATH",
                "DBUS_SESSION_BUS_ADDRESS", "PYTHONPATH", "PYTHONHOME"):
        env.pop(key, None)
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(config),
               XDG_CACHE_HOME=str(home / ".cache"),
               XDG_DATA_HOME=str(home / ".local/share"),
               XDG_STATE_HOME=str(home / ".local/state"),
               XDG_RUNTIME_DIR=str(work / "runtime"),
               QT_QPA_PLATFORM="xcb", LC_ALL="C.UTF-8")
    return env


def run_cam(command: list[str], work: Path, env: dict[str, str], timeout: int) -> str:
    """Bound the whole xvfb-run process group, including Qt and Xvfb."""
    with subprocess.Popen(command, cwd=work, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace",
                          start_new_session=True) as process:
        try:
            log, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.communicate()
            raise RuntimeError(f"DXF2GCODE timed out after {timeout}s") from None
        if process.returncode:
            raise RuntimeError(f"DXF2GCODE failed ({process.returncode}):\n{log[-4000:]}")
        return log


def continuous_export(code, profile):
    """Only remove verified intermediate post/pre-shape commands."""
    limits = Limits(min_z=float(profile.final_z))
    original = validate(code, limits)
    if not original.passed:
        raise ValueError(f"Native export rejected: {original.errors[0].message}")
    lines = code.splitlines(keepends=True)
    blocks = [(n, words) for n, raw in enumerate(lines, 1)
              if (words := parse_line(raw)[0])]
    omit = shape_cycles(blocks, "per_shape")
    result = "".join(raw for n, raw in enumerate(lines, 1) if n not in omit)
    screened = validate(result, Limits(min_z=limits.min_z, spindle_strategy="continuous"))
    if not screened.passed:
        raise ValueError(f"Continuous export rejected: {screened.errors[0].message}")
    return result


def export_review(source: Path, destination: Path, *, timeout: int = 60,
                  automatic_compensation: bool = False,
                  review_profile: ReviewProfile = ReviewProfile(),
                  spindle_strategy: str = "per_shape") -> str:
    """Export a review path; experimental compensation is explicit and defaults OFF."""
    check_strategy(spindle_strategy)
    source = source.expanduser().resolve(strict=True)
    destination = destination.expanduser().absolute()
    if source.suffix.lower() != ".dxf" or not source.is_file():
        raise ValueError("Input must be a DXF file")
    if destination.suffix.lower() != ".nc":
        raise ValueError("Review output must have an .nc extension")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Refusing to overwrite {destination}")
    if not destination.parent.is_dir():
        raise ValueError("Output directory must already exist")
    if type(timeout) is not int or not 1 <= timeout <= 300:
        raise ValueError("Timeout must be an integer from 1 to 300 seconds")
    for program in ("xvfb-run", "xauth", "Xvfb", "dxf2gcode"):
        if shutil.which(program) is None:
            raise RuntimeError(f"Missing {program}; install dxf2gcode xvfb xauth")
    with tempfile.TemporaryDirectory(prefix="cubiko-batch-") as tmp:
        work = Path(tmp)
        env = isolated_profile(work, automatic_compensation=automatic_compensation,
                               review_profile=review_profile)
        input_path = work / "project/designs/input.dxf"
        output_path = work / "project/gcode/review.nc"
        shutil.copyfile(source, input_path)
        log = run_cam(["xvfb-run", "-a", "dxf2gcode", "--quiet",
                       "--export", str(output_path), str(input_path)], work, env, timeout)
        if not output_path.is_file() or output_path.is_symlink():
            raise RuntimeError(f"DXF2GCODE produced no regular output file:\n{log[-4000:]}")
        code = output_path.read_text(encoding="utf-8-sig")
        lines = {line.strip() for line in code.splitlines()}
        if POST_HEADER not in lines or FORMAT_HEADER not in lines:
            raise RuntimeError("Export did not identify the Cubiko GRBL postprocessor")
        if "(Generated with: DXF2GCODE)" not in lines:
            raise RuntimeError("Export missing DXF2GCODE provenance")
        if spindle_strategy == "continuous":
            code = continuous_export(code, review_profile)
        # The user must explicitly validate the actual path; even a valid
        # untabbed or uncompensated path is not a safe machining program.
        with destination.open("x", encoding="utf-8") as out:
            mode = "ON" if automatic_compensation else "OFF"
            out.write(REVIEW_HEADER + f"(EXPERIMENT: AUTOMATIC COMPENSATION {mode})\n" + code)
    return log


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--experimental-auto-compensation", action="store_true",
                        help="enable automatic compensation only in the disposable review profile")
    parser.add_argument("--spindle-strategy", choices=STRATEGIES, default="per_shape")
    add_profile_arguments(parser)
    args = parser.parse_args()
    try:
        log = export_review(args.source, args.destination, timeout=args.timeout,
                            automatic_compensation=args.experimental_auto_compensation,
                            review_profile=selected_profile(args), spindle_strategy=args.spindle_strategy)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Export failed: {exc}\n")
    if log.strip():
        print(log.rstrip())
    mode = "ON (experimental)" if args.experimental_auto_compensation else "OFF"
    print(f"REVIEW ONLY — {args.destination} (automatic compensation {mode}; not machining approval)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Preview or explicitly install the Cubiko profile for DXF2GCODE 20240509."""
from pathlib import Path
from datetime import datetime
import argparse
import difflib
import os
import tempfile
import re
import shutil
from stock_profile import DEFAULT_THICKNESS_MM, DEFAULT_OVERCUT_MM, final_z_for_stock, depth_text

def replace(text, key, value):
    pattern = rf'(?m)^([ \t]*{re.escape(key)}[ \t]*=[ \t]*).*$'
    result, count = re.subn(pattern, lambda m: m[1] + str(value), text)
    if count != 1:
        raise ValueError(f'{key}: expected one entry, found {count}')
    return result

def version(text, expected):
    if not re.search(rf'(?m)^\s*config_version\s*=\s*{re.escape(expected)}\s*$', text):
        raise ValueError(f'Expected configuration version {expected}')

def update(text, values):
    for key, value in values.items():
        text = replace(text, key, value)
    return text

def prepare(a, b, project, final_z=None, layer_separator="!"):
    if layer_separator not in ("!", ":"):
        raise ValueError("Layer separator must be ! (DXF-compatible) or : (legacy)")
    if final_z is None:
        final_z = final_z_for_stock()
    version(a, '9.12')
    version(b, '8.1')
    a = update(a, dict(import_dir=project/'designs', output_dir=project/'gcode', project_dir=project/'projects', autosave_path='False', axis3_retract='12.0', axis3_safe_margin='1.0', axis3_start_mill_depth='0.0', axis3_slice_depth='-0.5', axis3_mill_depth=depth_text(final_z), f_g1_plane='250.0', f_g1_depth='40.0', done_by_machine='False', automatic_cutter_compensation='False', default_TSP='False', tool_units='mm', std_scale='1.0', id_float_separator=layer_separator))
    tools = '[Tool_Parameters]\n'
    for n in [1,8,10,12,14,16,18,20,22,24,30]:
        tools += f'    [[{n}]]\n        diameter = {1.6 if n == 1 else n/10:.1f}\n        speed = 10000.0\n        start_radius = 0.2\n\n'
    a, count = re.subn(r'(?ms)^\[Tool_Parameters\][^\n]*\n.*?(?=^\[Custom_Actions\])', lambda m: tools, a)
    if count != 1:
        raise ValueError('Tool table boundaries not found')
    b = update(b, dict(output_format='.nc', output_text='G-CODE for Cubiko GRBL', abs_export='True', code_begin='G17 G40 G54 G94 M5', code_end='M5 M2', tool_change='(Tool %tool_nr - verify installed bit)%nlS%speed%nl', pre_shape_cut='M3%nlG4 P2%nl', post_shape_cut='M5%nl'))
    return a,b

def write_atomic(path, content):
    fd, tmp = tempfile.mkstemp(prefix=".cubiko-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(content)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parents[1],
                        help="repository root (default: parent of tools/)")
    parser.add_argument("--config-root", type=Path, default=Path.home()/".config/dxf2gcode",
                        help="DXF2GCODE profile root")
    parser.add_argument("--stock-thickness-mm", default=DEFAULT_THICKNESS_MM,
                        help="measured stock thickness (default 1.9 mm)")
    parser.add_argument("--overcut-mm", default=DEFAULT_OVERCUT_MM,
                        help="proposed penetration into suitable backing (default 0.2 mm)")
    parser.add_argument("--layer-separator", choices=("!", ":"), default="!",
                        help="DXF layer parameter separator (default !; : for legacy drawings)")
    parser.add_argument("--apply", action="store_true", help="actually install; close DXF2GCODE first")
    parser.add_argument("--replace-custom", action="store_true", help="permit replacing a different Cubiko postprocessor after backup")
    args = parser.parse_args()
    project, root = args.project.expanduser().resolve(), args.config_root.expanduser().resolve()
    if any(ch in str(project) for ch in "\n\r,;#"):
        parser.error("Unsupported characters in project path")
    main, post = root/"config/config.cfg", root/"postpro_config/postpro_config.cfg"
    custom = post.with_name("cubiko_grbl.cfg")
    try:
        if any(p.is_symlink() or p.parent.is_symlink() for p in (main, post, custom)):
            raise ValueError("Refusing symlink configuration paths")
        old_main, old_post = main.read_text(), post.read_text()
        final_z = final_z_for_stock(args.stock_thickness_mm, args.overcut_mm)
        print(f"Provisional final work Z: {depth_text(final_z)} mm; verify backing, travel and actual stock before machining.")
        a,b = prepare(old_main, old_post, project, final_z, args.layer_separator)
        print(f"Layer parameter separator: {args.layer_separator!r}; update parameterized drawing names to match.")
        old_custom = custom.read_text() if custom.exists() else None
        changes = [(p, old, new) for p, old, new in [(main,old_main,a),(custom,old_custom,b)] if old != new]
        for p,old,new in changes:
            print("".join(difflib.unified_diff((old or "").splitlines(True),new.splitlines(True),
                    fromfile=str(p), tofile=str(p)+" (proposed)")),end="")
        if not changes:
            print("Already configured; no changes.")
            return
        if old_custom is not None and old_custom != b and not args.replace_custom:
            if args.apply:
                raise ValueError("Existing Cubiko file differs: review diff; use --replace-custom only if intended")
            print("Existing Cubiko file differs; --replace-custom required for apply.")
        if not args.apply:
            print("Preview only; no files written.")
            return
        backup = project/"config/dxf2gcode"/("backup-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        if root == project or root in project.parents:
            raise ValueError("Project cannot be inside active configuration root")
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(root,backup)
        print("Backup:",backup)
        for folder in ("designs/calibration","gcode","projects","tools","tests"):
            (project/folder).mkdir(parents=True,exist_ok=True)
        completed = []
        try:
            for p,old,new in changes:
                write_atomic(p,new)
                completed.append((p,old))
        except Exception:
            for p,old in reversed(completed):
                if old is None:
                    p.unlink()
                else:
                    write_atomic(p,old)
            raise
        print("Installed profile; original LinuxCNC file retained:",post)
        print("No repository snapshots overwritten. Review generated code before machining.")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Error: {exc}\n")

if __name__ == "__main__":
    run()

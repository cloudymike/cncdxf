# Native Ubuntu software setup

## Owner-verified baseline
| Component | Version |
|---|---|
| Ubuntu | 26.04.1 LTS, resolute |
| DXF2GCODE | 20240509-2build1 |
| LibreCAD | 2.2.0.2-1build3 |
| Inkscape | 1.4.3-0ubuntu2 |
| UGS | Installed; exact version not recorded |
| DXF2GCODE main/postprocessor formats | 9.12 / 8.1 |

```sh
sudo apt update
sudo apt install librecad dxf2gcode inkscape
dpkg-query -W librecad dxf2gcode inkscape
```

UGS: https://winder.github.io/ugs_website/ . Use the owner's existing working installation.

The prior 2019 DXF2GCODE release used 9.10/7 files. Following the Ubuntu upgrade, the old profile did not start; it was moved aside and a clean default profile regenerated. Do not migrate by changing version numbers. Close the GUI before editing, preserve a backup, and do not put backup .cfg files in the active postprocessor folder: the 2024 source enumerates every matching extension and loads them.

## Existing profile (no installation necessary)
Active files:
- `~/.config/dxf2gcode/config/config.cfg`
- `~/.config/dxf2gcode/postpro_config/postpro_config.cfg` (LinuxCNC)
- `~/.config/dxf2gcode/postpro_config/cubiko_grbl.cfg`

The owner verified both export choices and parameter persistence. The active retract value was separately verified as 12.0. Capture the active files and original clean backup into the repository, then compare; do not copy stale snapshots back onto the active profile. Paths in the captured main file are host-specific.

## Deliberate future install
For a new machine, start and close the same DXF2GCODE release once to generate defaults. Preview the updated installer:
```sh
python3 tools/configure_cubiko_2024.py
```
Only when intentionally installing, close the GUI, review the preview and execute with `--apply`. The installer uses its repository location (or `--project`) and checks versions, backs up the active configuration, preserves LinuxCNC, and modifies only the two planned active files. It refuses replacing a different existing Cubiko file unless `--replace-custom` is supplied. Main tool table is intentionally replaced on apply; preserve special tools before using this installer. Never run apply merely to initialize Git.

## Verification
- Both export choices appear: LinuxCNC (*.ngc), Cubiko GRBL (*.nc).
- Default 1.6 mm bit and ten unique diameters (plus tool 1 alias); mm, 10000 RPM, 250/40 feeds, -0.5 step, -1.7 provisional final, +12 retract.
- CAM compensation enabled by setting `done_by_machine=False`; automatic compensation and TSP disabled; explicitly select appropriate side and order.
- Restart and confirm persistence. Export a test file and review every movement before using UGS.
- Known X11 workaround and shutdown exception: [known issues](known_issues.md).

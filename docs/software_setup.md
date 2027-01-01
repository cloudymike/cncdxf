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

The newly proposed 1.9 mm batch uses default final Z -2.1 mm, not the
historical active profile's -1.7 mm. The owner-captured snapshot remains
unchanged; [proposed reference configuration](../config/dxf2gcode/cubiko/config_1p9mm_proposed.cfg)
is a comparison file, not a live capture or installation instructions.
For another batch, preview with explicit measured thickness and overcut:

```sh
python3 tools/configure_cubiko_2024.py --stock-thickness-mm 1.9 --overcut-mm 0.2
```

Both arguments are optional; the example uses the current defaults.
Review the diff, actual material, backing and clearances before any
deliberate apply. The installer does not measure the machine.

## Verification
- Both export choices appear: LinuxCNC (*.ngc), Cubiko GRBL (*.nc).
- Default 1.6 mm bit and ten unique diameters (plus tool 1 alias); mm, 10000 RPM, 250/40 feeds, -0.5 step, proposed -2.1 final for the 1.9 mm batch, +12 retract (previous active -1.7; verify before use).
- CAM compensation enabled by setting `done_by_machine=False`; automatic compensation and TSP disabled; explicitly select appropriate side and order.
- Restart and confirm persistence. Export a test file and review every movement before using UGS.
- Known X11 workaround and shutdown exception: [known issues](known_issues.md).

## Parameterized retention layers

The installer now defaults to `id_float_separator = !` for DXF-compatible
parameterized layer names. This is a proposed profile change, not a new
owner-verified live setting. Preview the entire diff before applying;
existing colon-prefixed parameterized layer names require migration or
the explicit legacy option `--layer-separator ':'`. Historical config
snapshots are intentionally unchanged. See [retention tabs](retention_tabs.md)
for the dedicated square and the verification procedure.

## Restore an installer backup

Close DXF2GCODE. Backups created by an explicit installer apply are
complete copies of the configuration root in
`config/dxf2gcode/backup-YYYYMMDD-HHMMSS-ffffff/` (local, ignored by Git).
Select a backup intentionally; inspect the main and postprocessor versions
before restoring. A 2019 profile is not compatible with this 2024 release.

```sh
cd ~/cncdxf
ls -ldt config/dxf2gcode/backup-*/
backup="$HOME/cncdxf/config/dxf2gcode/backup-XXXX"  # replace XXXX
find "$backup" -type f
grep -H config_version "$backup"/config/*.cfg "$backup"/postpro_config/*.cfg
```

Once the backup contents and versions (9.12/8.1) are confirmed, preserve
the existing configuration and restore the entire snapshot, not an
overlay that could leave additional .cfg files behind:

```sh
active="$HOME/.config/dxf2gcode"
if [ -d "$backup/config" ] && [ -d "$backup/postpro_config" ]; then
    mv "$active" "${active}.before-restore-$(date +%Y%m%d-%H%M%S)" &&
    cp -a "$backup" "$active"
fi
```

Restart and verify export choices, tool table, -2.1 mm default depth for the
current backed stock (or the explicitly selected profile), +12 mm retract and compensation settings. An older
backup may not include the Cubiko postprocessor or may use different
machining settings; restore does not reinstall the application.
The new [batch exporter](batch_dxf2gcode.md) does not modify the active
configuration and needs no restore.

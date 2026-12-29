# Known issues

- Ubuntu 24.04 / DXF2GCODE 20191025: earlier customized postprocessor was not visible; superseded by 2024 configuration.
- Old configuration prevented startup after migration; clean default regeneration worked.
- Wayland emitted QSocketNotifier and QWindow::requestActivate warnings. Owner verified launching under X11 (`QT_QPA_PLATFORM=xcb /usr/bin/dxf2gcode`) eliminated them.
- Owner's shell alias: `alias dxf2gcode='QT_QPA_PLATFORM=xcb /usr/bin/dxf2gcode'` in ~/.bash_aliases. Do not append duplicate aliases.
- Python 3.14 shutdown still reports `RuntimeError: wrapped C/C++ object of type MessageBox has been deleted` during logging cleanup (also appeared with Python 3.12). Exit status 0 and parameter persistence verified. No source patch applied.
- Postprocessor selection is verified, not G-code correctness. In particular check the start/end positioning order, dwell, arc rounding and software compensation, and ensure no M6/G41/G42/G64/coolant instructions appear in actual export.

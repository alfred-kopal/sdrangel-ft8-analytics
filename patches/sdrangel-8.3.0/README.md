# SDRangel 8.3.0 - Local Patch Series 001-013

## Upstream

Repository: https://github.com/f4exb/sdrangel
Release: v8.3.0
Commit: 86cd1c1fc0c411b4854d3a9f1ff23a469b1ffada

## Patch order

| Number | Description |
|---|---|
| 01 | SDRplay dual receiver selection |
| 02 | FT8/FT4 raw telegram logging |
| 03 | FT8 linker correction |
| 04 | Sample buffer integrity |
| 05 | Immutable decoder jobs |
| 06 | Physical hardware identity |
| 07 | Core sample origin context |
| 08 | SDRplay origin registration |
| 09 | FT8 sample origin propagation |
| 10 | Channel reference snapshot |
| 11 | DSP signal path reset |
| 12 | Replay archive suppression |
| 13 | OpenGL ES shader precision qualifiers |

Apply all patches in numerical order to the pinned
upstream revision. Verify SHA256SUMS before applying.

The Windows library submodule is intentionally
uninitialized for the Linux reference build.

## Validation

### openSUSE Tumbleweed - Patch Series 001-012

- Complete Linux Release build with Qt5
- 141 GUI plugins
- 136 server plugins
- 55 synthetic origin and baseband runtime tests passed
- Dual SDRplay RSP1B production operation verified
- JSONL schema 3 and physical receiver assignment verified

Physical replay transitions and live channel migration
require further validation.

### Kubuntu 26.04.1 LTS - Patch Series 001-013

- Linux kernel 7.0.0-48-generic
- KDE Plasma 6.6.7
- Qt 6.10.2
- GCC 15.2
- Successful SDRangel 8.3.0 Release build
- 112 GUI plugins and 107 server plugins
- Dual SDRplay RSP1B operation verified
- FT8 reception verified
- Satellite Tracker and Map functionality verified
- WebEngine and 3D model rendering verified
- No shader, glTF or decompression errors during validation
- Configuration and preset persistence verified

## Patch 013 - OpenGL ES shader precision

This patch explicitly declares mediump precision for the
f_color varying in the vertex and fragment shaders in
`sdrgui/gui/glshadercolors.cpp`.

The modification addresses shader precision compatibility
encountered during the migration to the Qt6-based Kubuntu
reference environment.

Patches 001-012 remain unchanged.

See [Issue #1](https://github.com/alfred-kopal/sdrangel-ft8-analytics/issues/1)
for migration background and project objectives.

## Disclaimer

These patches are unofficial local modifications,
not an upstream SDRangel release.

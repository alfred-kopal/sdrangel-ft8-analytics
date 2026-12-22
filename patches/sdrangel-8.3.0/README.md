# SDRangel 8.3.0 - Local Patch Series 001-014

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
| 14 | APT decoder CMake dependency detection |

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

## Patch 014 - APT decoder CMake dependency detection

The upstream FindAptDec.cmake module uses
FindPackageHandleStandardArgs with the package name
`AptDec`. This sets `AptDec_FOUND` and `APTDEC_FOUND`,
while the APT demodulator build condition checks
`APT_FOUND`.

Consequently, a correctly installed APT decoder library
can be detected successfully while both the GUI and
server demodulator plugins are excluded from the build.

Patch 014 propagates the detection result to `APT_FOUND`.

The patch preserves automatic dependency detection and
does not require a forced `APT_FOUND` cache entry.

### Validation of Patch 014

- Original detection failure reproduced
- Positive detection test with APTDec passed
- Negative detection test without APTDec passed
- GUI and server APT demodulator targets verified
- Both APT plugins compiled, linked and loaded successfully
- Satellite Tracker GUI and server targets retained

### Kubuntu 26.04.1 LTS - Patch Series 001-014

Reference build validated on 22 December 2026.

- Linux kernel 7.0.0-48-generic
- KDE Plasma 6.6.7 and Wayland
- Qt 6.10.2
- GCC 15.2.0
- CMake 4.2.3 and Ninja 1.13.2
- SDRplay API 3.15
- Release build completed successfully
- 125 GUI plugins and 120 server plugins
- All 219 plugins from the previous Kubuntu build retained
- 26 additional plugins installed
- All 245 plugins passed individual Qt plugin loading tests
- Runtime library resolution verified for 247 files
- Dual SDRplay RSP1B production operation verified
- FT8 raw telegram logging and hardware identity verified
- UTC timestamps and JSONL schema version 3 verified
- Map, Satellite Tracker and OpenGL display verified

### Reference Git trees

| Patch series | Git tree |
|---|---|
| 001-012 | `85754317e4479b02e32f04d2dd01b4eea7237eeb` |
| 001-013 | `6fe35c94d424e9c94a559f336410b4cf7bd5cb76` |
| 001-014 | `15df4af9ba96bda466ee0832d6eadf39c69e167d` |

These identifiers describe the patched upstream source
trees. The build environment and external dependencies
are documented separately.

### Validation scope

Plugin loading was verified for the complete inventory.
Individual reception and decoding tests remain pending
for some optional plugins.

Compiler diagnostics in the upstream ACARS ASN.1 and
Map asset conversion code remain under investigation.

## Disclaimer

These patches are unofficial local modifications,
not an upstream SDRangel release.

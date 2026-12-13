# SDRangel 8.3.0 - Local Patch Series 001-012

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

Apply all patches in numerical order to the pinned
upstream revision. Verify SHA256SUMS before applying.

The Windows library submodule is intentionally
uninitialized for the Linux reference build.

## Validation

- Complete Linux Release build with Qt5
- 141 GUI plugins
- 136 server plugins
- 55 synthetic origin and baseband runtime tests passed
- Dual SDRplay RSP1B production operation verified
- JSONL schema 3 and physical receiver assignment verified

Physical replay transitions and live channel migration
require further validation.

These patches are unofficial local modifications,
not an upstream SDRangel release.

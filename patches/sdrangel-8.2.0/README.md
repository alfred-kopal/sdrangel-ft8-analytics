# SDRangel 8.2.0 Raw FT8/FT4 Logging Extension

## Purpose

This extension provides structured raw telegram logging without
changing the existing FT8Message ABI or legacy text logging.

- FT8: 174-bit corrected LDPC codeword.
- FT4: 91 bits available from the decoder callback.
- FT4 payload is already demasked by the decoder.
- Decoder metadata and disposition are preserved.
- JSONL schema version: 2.
- Daily UTC filenames include channel, mode and process ID.
- Logging follows the existing Log Messages setting.

## Patches

1. 0001-ft8-ft4-raw-telegram-logging.patch
   Functional raw telegram logging extension.

2. 0002-demodft8-linker-as-needed.patch
   Target-specific Linux/GCC linker optimization.

## Validated Build Environment

- openSUSE Tumbleweed 20261203
- SDRangel 8.2.0-1.2.x86_64
- GCC/G++ 16.2.1
- CMake 4.5.1
- Qt 5.15.19
- patchelf 0.19.2
- Unix Makefiles
- Release, -O3, LTO enabled
- 24-bit RX DSP chain
- x86_64-native

## Apply Patches

Run from the original SDRangel 8.2.0 source directory.
Set PATCH_DIR to the absolute directory containing these patches.

    git apply --check "$PATCH_DIR/0001-ft8-ft4-raw-telegram-logging.patch"
    git apply "$PATCH_DIR/0001-ft8-ft4-raw-telegram-logging.patch"

    git apply --check "$PATCH_DIR/0002-demodft8-linker-as-needed.patch"
    git apply "$PATCH_DIR/0002-demodft8-linker-as-needed.patch"

## Build

A configured and compatible SDRangel build environment is required.
The following commands reuse an existing build configuration.

    cmake -S . -B ../build
    cmake --build ../build --target demodft8 --parallel 8

Build artifact:

    ../build/lib/plugins/libdemodft8.so

## Prepare Deployment

Do not modify the original build artifact.

    mkdir -p ../deploy/ft8-v2
    cp ../build/lib/plugins/libdemodft8.so ../deploy/ft8-v2/
    patchelf --set-rpath /usr/lib64/sdrangel ../deploy/ft8-v2/libdemodft8.so
    env -u LD_LIBRARY_PATH ldd -r ../deploy/ft8-v2/libdemodft8.so

All dependencies and symbols must resolve successfully.
No dependency may reference the local build directory.

## Deployment

Stop SDRangel before replacing its plugin.

Verify that the installed package version matches the build.
Preserve the original package plugin before deployment.
Never overwrite an existing original reference backup.

Installation command:

    sudo install -m 755 ../deploy/ft8-v2/libdemodft8.so /usr/lib64/sdrangel/plugins/libdemodft8.so

Restart SDRangel and enable Log Messages.

Raw logs are written below the SDRangel application data directory:

    ft8/logs_v2/

Verify that JSONL records are being generated and imported.

## Rollback

Stop SDRangel.

Restore the original plugin from the verified reference backup.
On the original development system this is located at:

    ~/Projekte/sdrangel-satellite/backup/ft8-reference-20261207-145051/system/libdemodft8.so

Verify its SHA-256 checksum against the original reference manifest
before restoration.

Restart SDRangel and verify legacy logging.

The V2 database and existing raw logs remain unaffected.

## Validation Results

Validated on 2026-12-07:

- Forward and reverse patch verification successful.
- Patched C++ source reproduced byte-for-byte.
- CMake automatically generates --as-needed.
- Plugin relink successful.
- Deployment binary reproduced byte-for-byte.
- Dynamic dependency and symbol resolution successful.
- 2,564 FT8 records verified against their original raw bits.
- No CRC errors in the validated FT8 sample.

Validated deployment artifact:

- Size: 532920 bytes.
- Direct shared library dependencies: 12.
- RUNPATH: /usr/lib64/sdrangel.
- SHA-256:
  21f572dc7fe19681d3952ca1ad09aaa702fb76a6e0c8db9c9db50afdadce0554

## Limitations

- A complete clean build on another system is not yet validated.
- FT4 runtime validation and CRC verification are pending.
- FT4 LDPC parity bits are not available through the current callback.
- FT8 LDPC parity verification is pending.
- SDRangel package updates may overwrite the modified plugin.
- Rebuild and revalidate against each new SDRangel release.
- The existing decoder callback lifetime behavior is unchanged.
- Practical rollback testing is pending.

## Licensing

The SDRangel patches remain subject to the applicable upstream GPL
license terms. They are separate from the Python analytics
application and its MIT license.

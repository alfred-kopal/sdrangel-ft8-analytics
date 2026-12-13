# SDRangel Build Manager

Portable Linux adaptation of Build Manager V2.0.1.

The reference profile pins SDRangel 8.3.0 and all twelve local
patches, including their SHA256 checksums and patched Git tree.

## Requirements

Python 3.11+, Git, CMake, a C++ toolchain, Qt5, binutils,
Linux util-linux tools and the required SDRangel dependencies.

Provide an existing local upstream SDRangel checkout containing
the pinned commit. Do not initialize the Windows submodule.

## Usage

    python3 initialize_profile.py --repo /path/to/sdrangel
    ./build-sdrangel.sh status
    ./build-sdrangel.sh --jobs 4 all

Run these commands from this directory.

Nonstandard library locations may be supplied during profile
initialization using repeated --cmake-option=-DNAME=VALUE and
--runtime-library-dir arguments.

Optional plugins depend on the installed host libraries.
Use --strict-plugin-inventory to require the exact reference
inventory of 141 GUI and 136 server plugins.

The build manager never replaces a running SDRangel installation,
starts receivers or changes the analytics database.

Generated profiles, source trees, builds and installations
are excluded from Git.

The original reference installation was successfully built
and tested. The portable adaptation requires separate validation
on additional Linux distributions.

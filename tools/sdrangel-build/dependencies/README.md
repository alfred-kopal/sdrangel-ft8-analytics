# SDRangel Dependency Manager

Version 1.0.0

The Dependency Manager builds and verifies the external source
dependencies used by the SDRangel 8.3.0 Kubuntu reference profile.

It provides the dependency installation directory consumed by the
[SDRangel Build Manager](../README.md).

The Dependency Manager prepares external libraries. The Build
Manager prepares, builds and installs SDRangel in an isolated
workspace.

## Reference environment

| Component | Reference configuration |
|---|---|
| Operating system | Kubuntu 26.04.1 LTS |
| Architecture | Linux x86_64 |
| SDRangel | 8.3.0 |
| Reference profile | `8.3.0-kubuntu-014` |
| Local SDRangel patches | 001-014 |
| Dependency Manager | 1.0.0 |
| Build Manager | 2.1.1 |
| GCC | 15.2.0 |
| CMake | 4.2.3 |
| Ninja | 1.13.2 |
| Qt | 6.10.2 |

These versions describe the validated reference environment.
Other distributions and toolchain versions require separate
validation.

## Dependency manifest

The machine-readable
[manifest-kubuntu.json](manifest-kubuntu.json)
records the source repositories, pinned revisions, build options,
required installation artifacts, source patches and reference
system package versions.

The manifest also records the RNNoise model archive and its
expected SHA256 checksum.

Manifest format version 1 covers nine source dependencies,
three pinned submodules, two compatibility patches and
17 system package reference versions.

## Source dependencies

| Dependency | Purpose | Build system |
|---|---|---|
| sgp4 | Satellite orbit propagation | CMake / Ninja |
| ggmorse | Morse decoding | CMake / Ninja |
| libacars | ACARS message processing | CMake / Ninja |
| rnnoise | Neural network audio denoising | Autotools / Make |
| mbevocoder | Software digital voice processing | CMake / Ninja |
| inmarsatc | Inmarsat-C decoding and parsing | CMake / Ninja |
| cspice | Astronomical and spacecraft geometry | CMake / Ninja |
| aptdec | APT weather image decoding | CMake / Ninja |
| libsigmf | SigMF recording and playback support | CMake / Ninja |

The MBEVocoder reference build produces a position-independent
static library. The other dependencies provide shared libraries
used by the SDRangel reference installation.

## System prerequisites

The reference build requires Python 3.11 or newer, Git, a C/C++
toolchain, CMake, Ninja, GNU Make, Autotools, pkg-config and
standard Linux command-line utilities.

On Kubuntu, the following packages provide the principal build
tools and system dependencies used by the dependency workflow.

```bash
sudo apt install \
    build-essential \
    python3 \
    git \
    cmake \
    ninja-build \
    pkg-config \
    autoconf \
    automake \
    libtool \
    libtool-bin \
    binutils \
    util-linux \
    ca-certificates \
    libcm256cc-dev \
    libserialdv-dev \
    libjansson-dev \
    libxml2-dev \
    zlib1g-dev \
    libpng-dev \
    libsndfile1-dev
```

The complete SDRangel application requires additional development
packages, including Qt and the libraries associated with the
selected SDR hardware and optional plugins.

The proprietary SDRplay API must be installed separately when
SDRplay hardware support is required.

The Dependency Manager does not install operating system packages
or hardware drivers.

Internet access is required for initial retrieval of external
repositories and the RNNoise model archive.

## Directory layout

Choose a dedicated dependency root directory owned by the current
user. An absolute path is recommended.

```text
dependencies/
├── sgp4/install/
├── ggmorse/install/
├── libacars/install/
├── rnnoise/install/
├── mbevocoder/install/
├── inmarsatc/install/
├── cspice/install/
├── aptdec/install/
└── libsigmf/install/
```

The manager also maintains installation metadata, a lock file
and an RNNoise model cache.

Keep the dependency directory available for the lifetime of
SDRangel installations linked against its shared libraries.

Moving or deleting this directory can invalidate embedded
runtime library paths.

## Quick start

Run the following commands from
`tools/sdrangel-build/dependencies` in the analytics repository.

Choose a new directory for the first build.

```bash
export DEPS="$HOME/sdrangel-build/kubuntu-014/dependencies"
```

Inspect the proposed build plan.

```bash
./build-dependencies.sh --root "$DEPS" --dry-run all
```

Build all nine dependencies.

```bash
./build-dependencies.sh --root "$DEPS" --jobs 4 all
```

Verify the resulting installations.

```bash
./build-dependencies.sh --root "$DEPS" verify
```

A complete reference installation should report the following
summary.

```text
MISSING         0
UNMANAGED       0
VERIFIED        9
INVALID         0
```

## Command-line interface

Global options precede the selected command.

| Command | Purpose |
|---|---|
| `status` | Inspect the current installation state |
| `verify` | Verify managed installations |
| `all` | Build missing dependencies and reuse verified installations |
| `build NAME` | Process one selected dependency |

| Option | Purpose |
|---|---|
| `--root PATH` | Dependency root directory |
| `--jobs N` | Parallel build jobs, default 4 |
| `--dry-run` | Display the proposed build plan |
| `--version` | Display the manager version |
| `--help` | Display command-line help |

### Inspect installations

```bash
./build-dependencies.sh --root "$DEPS" status
```

### Build a single dependency

```bash
./build-dependencies.sh --root "$DEPS" --jobs 4 build rnnoise
```

### Check whether a rebuild is necessary

```bash
./build-dependencies.sh --root "$DEPS" --dry-run all
```

Verified installations should be listed as `SKIP VERIFIED`.

## Installation states

| State | Meaning |
|---|---|
| `MISSING` | The dependency installation is absent |
| `UNMANAGED` | An installation exists without the required manager metadata |
| `VERIFIED` | The managed installation passed verification |
| `INVALID` | The installation failed integrity or consistency checks |

Existing unmanaged or invalid installations require review.
The manager protects them against automatic replacement.

For an independent rebuild, select a new dependency root.
Preserve existing installations while applications still depend
on them.

## Source and artifact integrity

The dependency workflow includes the following checks and
safeguards.

- Pinned upstream Git revisions.
- Pinned revisions for required submodules.
- SHA256 verification of local compatibility patches.
- Verification of patched Git trees.
- RNNoise model version and archive checksum verification.
- Temporary source, build and staging directories.
- Verification of required installation artifacts.
- Recorded checksums for managed installation artifacts.
- Detection of modified managed artifacts.
- Protection against unintended replacement of installations.
- Locking of concurrent manager operations.

Successful installations can be reused by subsequent builds.

The recorded checksums cover the artifacts specified by the
manifest. They do not constitute a complete integrity inventory
of every file installed by an upstream project.

## Compatibility patches

Two external source patches are included.

| Component | Purpose |
|---|---|
| [APTDec](patches/aptdec/README.md) | GCC 15 compatibility and sample count validation |
| [FlatBuffers](patches/libsigmf/README.md) | Remove unused variables from the Rust generator used by the libsigmf build |

The FlatBuffers patch applies to the pinned FlatBuffers
submodule of the SDRangel libsigmf fork.

These patches have independent checksums, upstream revision
references, Git tree identifiers and license documentation.

They are maintained separately from the
[SDRangel application patches](../../../patches/sdrangel-8.3.0/README.md).

## RNNoise model

The reference configuration uses RNNoise v0.2 and model
`0b50c45`.

The expected archive is:

```text
rnnoise_data-0b50c45.tar.gz
```

SHA256:

```text
4ac81c5c0884ec4bd5907026aaae16209b7b76cd9d7f71af582094a2f98f4b43
```

The manager verifies the model version and archive checksum
before extracting the required model files.

Previously cached archives are checked before reuse.

## Reference build considerations

### SGP4

The reference configuration disables examples and tests.
FetchContent is configured for disconnected operation to avoid
downloading GoogleTest during the reference build.

### libsigmf

The reference build uses pinned FlatBuffers and JSON sources.
The FlatBuffers compiler is built to generate the required
SigMF headers.

The validated installation includes the SDRangel-specific
generated header, FlatBuffers headers and JSON headers.

### MBEVocoder

The reference configuration builds a static library with
position-independent code.

Its integration was verified using the link commands for the
GUI and server variants of the DSD demodulator and DSE
modulator.

### CM256CC

The tested Kubuntu development package was version `1.1.2-1`,
while its pkg-config metadata reported `1.1.0`.

The SDRangel reference profile explicitly selects
`CM256CC_DIR=/usr` to accommodate this discrepancy.

### SerialDV

The tested system package provides support for communication
with compatible AMBE hardware.

The reference build also includes the separate MBEVocoder
software library.

## Build Manager integration

After successful dependency verification, change to the parent
directory.

```bash
cd ..
```

Register the Kubuntu profile using a local SDRangel checkout
containing the pinned upstream commit.

```bash
python3 initialize_profile.py \
    --repo "$HOME/src/sdrangel" \
    --profile 8.3.0-kubuntu-014 \
    --dependencies "$DEPS" \
    --strict-plugin-inventory
```

Adjust the upstream checkout path to the local environment.

After successful profile registration, continue with step 4
of the Kubuntu build procedure in the
[Build Manager documentation](../README.md).

Profile registration is required only once for the current
Build Manager installation.

## Logging

The Bash wrapper creates timestamped log files in:

```text
${XDG_STATE_HOME:-$HOME/.local/state}/sdrangel-build/
```

The wrapper forwards the manager output to the terminal and
records the exit status.

Inspect the log before retrying a failed build.

## Reference validation

The following results were obtained on the Kubuntu reference
system on 22 December 2026.

| Verification | Result |
|---|---|
| Source dependency builds | 9/9 |
| Required submodule revisions | 3/3 |
| Compatibility patches | 2/2 |
| Required manifest artifacts | 21/21 |
| Managed installations verified | 9/9 |
| Verified installations reused in dry run | 9/9 |
| SDRangel GUI plugins | 125/125 |
| SDRangel server plugins | 120/120 |
| Dynamic dependency checks | 247/247 |
| Isolated Qt plugin instantiation | 245/245 |
| Additional compiler warnings compared with the production build | 0 |

The validation included a complete isolated rebuild on the
reference host. Validation on an independently provisioned
machine remains outstanding.

Different installation prefixes produce different embedded
runtime paths. Binary identity across installations has not
been established.

## Operational boundaries

Run the manager as an ordinary user.

The dependency workflow does not start SDRangel, access SDR
receivers, deploy a production profile or modify the analytics
database.

Keep production and experimental dependency roots separate.

## Licensing

External projects retain their respective licenses and copyright
notices. Source repositories and pinned revisions are recorded in
the dependency manifest.

License files accompanying the compatibility patches are
included in their respective patch directories.

Consult the upstream licensing and redistribution terms before
distributing compiled external libraries or hardware drivers.

## Related documentation

- [SDRangel Build Manager](../README.md)
- [Local SDRangel patch series](../../../patches/sdrangel-8.3.0/README.md)
- [Project README](../../../README.md)

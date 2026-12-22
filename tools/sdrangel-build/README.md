# SDRangel Build Manager

Version 2.1.1

The SDRangel Build Manager provides isolated, revision-pinned
Linux builds of SDRangel with the local modifications maintained
by the SDRangel FT8 Analytics project.

It supports the original openSUSE Tumbleweed reference profile
and the additional Kubuntu 26.04.1 LTS reference profile.

Each profile specifies an upstream revision, an ordered patch
series, patch checksums, a patched Git tree and CMake options.

An optional strict plugin inventory check verifies that the
installed plugins match the selected reference environment.

## Scope

The Build Manager performs the following operations.

- Register a reference profile from a local upstream checkout.
- Verify upstream revisions and patch integrity.
- Prepare an isolated source tree.
- Configure and compile SDRangel.
- Install into a dedicated workspace.
- Verify selected artifacts and dynamic dependencies.
- Check the expected plugin inventory when requested.
- Verify required sample origin symbols.

The Build Manager does not deploy SDRangel into a production
environment, replace desktop launchers, start receivers or
modify the FT8 analytics database.

External source dependencies for the Kubuntu profile are
prepared separately by the
[Dependency Manager](dependencies/README.md).

## Supported reference profiles

| Property | openSUSE | Kubuntu |
|---|---|---|
| Profile | `8.3.0-local004` | `8.3.0-kubuntu-014` |
| Distribution | openSUSE Tumbleweed | Kubuntu 26.04.1 LTS |
| Architecture | x86_64 | x86_64 |
| SDRangel | 8.3.0 | 8.3.0 |
| Qt | Qt5 | Qt 6.10.2 |
| Generator | Unix Makefiles | Ninja |
| Local patches | 001-012 | 001-014 |
| Reference CMake options | 136 | 152 |
| GUI plugins | 141 | 125 |
| Server plugins | 136 | 120 |
| Total plugins | 277 | 245 |
| Default profile | Yes | No |

The original profile remains the default to preserve existing
command-line behavior.

Select the Kubuntu profile explicitly during registration and
subsequent Build Manager operations.

## Upstream revision

Both reference profiles use the following upstream release.

| Property | Value |
|---|---|
| Repository | https://github.com/f4exb/sdrangel |
| Release | v8.3.0 |
| Commit | `86cd1c1fc0c411b4854d3a9f1ff23a469b1ffada` |

### Verified patched Git trees

| Patch series | Git tree |
|---|---|
| 001-012 | `85754317e4479b02e32f04d2dd01b4eea7237eeb` |
| 001-013 | `6fe35c94d424e9c94a559f336410b4cf7bd5cb76` |
| 001-014 | `15df4af9ba96bda466ee0832d6eadf39c69e167d` |

The Windows library submodule remains intentionally
uninitialized for the Linux reference profiles.

See the [local patch documentation](../../patches/sdrangel-8.3.0/README.md)
for patch descriptions, application order and validation history.

## Reference files

| File | Purpose |
|---|---|
| [build_manager.py](build_manager.py) | Build and installation management |
| [initialize_profile.py](initialize_profile.py) | Reference profile registration |
| [build-sdrangel.sh](build-sdrangel.sh) | Bash command-line entry point |
| [reference-profile.json](reference-profile.json) | openSUSE reference configuration |
| [reference-plugins.json](reference-plugins.json) | openSUSE plugin inventory |
| [reference-profile-kubuntu.json](reference-profile-kubuntu.json) | Kubuntu reference configuration |
| [reference-plugins-kubuntu.json](reference-plugins-kubuntu.json) | Kubuntu plugin inventory |
| [manifest-kubuntu.json](dependencies/manifest-kubuntu.json) | Kubuntu source dependency manifest |

## Requirements

The common build environment requires the following components.

- Linux x86_64.
- Python 3.11 or newer.
- Git.
- Bash.
- CMake.
- A compatible C and C++ toolchain.
- GNU Make or Ninja, according to the selected profile.
- GNU binutils.
- Linux util-linux tools.
- Qt development packages matching the selected profile.
- SDRangel development dependencies and optional hardware libraries.

The Kubuntu reference environment uses GCC 15.2.0,
CMake 4.2.3 and Ninja 1.13.2.

The reference versions describe the tested environment.
Minimum supported versions for every dependency have not
been independently established.

Hardware-specific development libraries determine which
optional device plugins can be built.

The SDRplay reference configuration requires a separately
installed SDRplay API and its development headers.

## Workspace organization

The following directories are maintained relative to the
Build Manager directory.

```text
tools/sdrangel-build/
├── build_manager.py
├── initialize_profile.py
├── build-sdrangel.sh
├── reference-profile.json
├── reference-plugins.json
├── reference-profile-kubuntu.json
├── reference-plugins-kubuntu.json
├── dependencies/
├── profiles/
└── work/
```

Registered profiles and generated build workspaces are local
artifacts excluded from version control.

A typical workspace contains the following components.

```text
work/<profile>-<manifest-id>/
├── source/
├── build/
├── install/
├── logs/
├── build-success.json
└── install-success.json
```

The workspace identifier is derived from the registered
manifest.

Different dependency locations or build options can result
in different workspace identifiers.

Keep the workspace and its external dependency directories
at their configured locations while using the installation.

## Kubuntu build procedure

### 1. Obtain the upstream source

Prepare a local SDRangel checkout containing the pinned
upstream release.

```bash
mkdir -p "$HOME/src"

git clone \
    --branch v8.3.0 \
    --single-branch \
    https://github.com/f4exb/sdrangel.git \
    "$HOME/src/sdrangel"
```

Verify the upstream revision.

```bash
git -C "$HOME/src/sdrangel" rev-parse HEAD
```

Expected result:

```text
86cd1c1fc0c411b4854d3a9f1ff23a469b1ffada
```

The Build Manager applies the local patches in its own
isolated source tree.

Do not apply the application patches manually to the
upstream checkout for this procedure.

### 2. Prepare external dependencies

Install the required system development packages and prepare
the external libraries according to the
[Dependency Manager documentation](dependencies/README.md).

From the root of the analytics repository:

```bash
cd tools/sdrangel-build

export DEPS="$HOME/sdrangel-build/kubuntu-014/dependencies"

./dependencies/build-dependencies.sh \
    --root "$DEPS" \
    --jobs 4 \
    all
```

Verify all managed installations.

```bash
./dependencies/build-dependencies.sh \
    --root "$DEPS" \
    verify
```

The reference installation contains nine verified source
dependencies.

### 3. Register the Kubuntu profile

Profile registration is required only once for a given profile
in the current Build Manager installation.

If registration was already completed while following the
Dependency Manager documentation, continue with step 4.

Run the following command from `tools/sdrangel-build`.

```bash
python3 initialize_profile.py \
    --repo "$HOME/src/sdrangel" \
    --profile 8.3.0-kubuntu-014 \
    --dependencies "$DEPS" \
    --strict-plugin-inventory
```

The registration process verifies the upstream commit,
applies the ordered patch series in a validation checkout
and verifies the resulting Git tree.

The dependency root is expanded into the registered profile.

The strict inventory option requires the installed plugins
to match all 245 entries in the Kubuntu reference inventory.

For systems with a different set of optional hardware
libraries, omit `--strict-plugin-inventory` during initial
registration and review the resulting plugin inventory.

### 4. Inspect the registered profile

```bash
./build-sdrangel.sh \
    --profile 8.3.0-kubuntu-014 \
    status
```

Review the reported profile, upstream revision, patch list
and workspace location.

### 5. Build and install

```bash
./build-sdrangel.sh \
    --profile 8.3.0-kubuntu-014 \
    --jobs 6 \
    all
```

The job count can be adjusted to the available CPU and
memory resources.

The reference build uses Ninja and the Release configuration.

The manager controls the installation prefix and resolves
installation path placeholders within the isolated workspace.

The Kubuntu profile contains 152 reference CMake options.
The manager supplies the installation prefix as an additional
option, resulting in 153 options for the validated build.

### 6. Verify completion

```bash
./build-sdrangel.sh \
    --profile 8.3.0-kubuntu-014 \
    status
```

A successful build and installation should report verified
source integrity and both success markers.

```text
Source: VERIFIED
Build marker: True
Install marker: True
```

Review the workspace logs and installation directory before
using the resulting application.

## openSUSE build procedure

The original openSUSE reference profile remains available
under its existing identifier.

Prepare the Qt5 build environment and the required external
libraries before registering the profile.

Run the following commands from `tools/sdrangel-build`.

```bash
python3 initialize_profile.py \
    --repo "$HOME/src/sdrangel" \
    --strict-plugin-inventory
```

```bash
./build-sdrangel.sh status
```

```bash
./build-sdrangel.sh --jobs 4 all
```

The explicit profile identifier is also supported.

```bash
./build-sdrangel.sh \
    --profile 8.3.0-local004 \
    status
```

The original profile uses twelve application patches,
Unix Makefiles and a reference inventory of 277 plugins.

The Kubuntu dependency manifest and its dependency root
parameter apply to the Kubuntu profile.

The original openSUSE build was validated in its original
reference environment. Profile registration and patch tree
reconstruction were subsequently regression-tested with
Build Manager 2.1.0 on Kubuntu.

A complete openSUSE rebuild using Build Manager 2.1.1
remains outstanding.

## Command-line interface

Global options precede the selected command.

| Command | Purpose |
|---|---|
| `status` | Display registered profile and workspace status |
| `prepare` | Prepare and verify the isolated source tree |
| `build` | Configure and compile the application |
| `install` | Install and verify a previously completed build |
| `all` | Run the complete build and installation workflow |
| `register` | Register an explicit source revision and patch series |

| Option | Purpose |
|---|---|
| `--profile NAME` | Select a registered profile |
| `--jobs N` | Select the parallel build job count |
| `--help` | Display command-line help |

Use `initialize_profile.py` for the supplied reference profiles.

The lower-level `register` command is intended for explicitly
defined source revisions and patch series.

### Profile initialization options

| Option | Purpose |
|---|---|
| `--repo PATH` | Local upstream SDRangel repository |
| `--profile NAME` | Select the supplied reference profile |
| `--dependencies PATH` | External dependency root for the Kubuntu profile |
| `--cmake-option` | Supply additional CMake options |
| `--runtime-library-dir` | Supply additional runtime library directories |
| `--strict-plugin-inventory` | Require an exact reference plugin inventory |

Additional CMake options and runtime library directories may
be supplied repeatedly when required by a local environment.

Such changes should be documented when comparing the resulting
build with the reference configuration.

## Build and installation integrity

The Build Manager validates the following properties during
the corresponding processing stages.

- Pinned upstream revision.
- Ordered patch application.
- SHA256 checksums of the application patches.
- Expected patched Git tree.
- Source integrity during the build workflow.
- CMake source directory and installation prefix.
- Build manifest and CMake cache checksums.
- Presence of required installation artifacts.
- Optional strict plugin inventory.
- Dynamic library resolution for selected artifacts.
- Internal SDRangel and Swagger library origin checks.
- Required sample origin symbols.

The installation procedure uses a temporary staging directory
before moving the installation into its final isolated prefix.

The manager refuses to overwrite an existing installation.

### External SDRplay API

Build Manager 2.1.1 recognizes versioned SDRplay API shared
library names as external dependencies.

The following reference library was used during validation.

```text
/usr/local/lib/libsdrplay_api.so.3.15
```

Internal SDRangel and Swagger shared libraries covered by
the origin check must resolve inside the isolated installation
prefix.

## Failure recovery

### Build failure

Inspect the configuration and compilation logs in the
workspace `logs` directory.

Correct the underlying problem before retrying the build.

```bash
./build-sdrangel.sh \
    --profile 8.3.0-kubuntu-014 \
    --jobs 6 \
    build
```

### Installation or verification failure

A successful compilation creates `build-success.json`.

When the build manifest, CMake cache and source tree remain
valid, the installation step can be repeated independently
of compilation, provided the final installation prefix is free.

```bash
./build-sdrangel.sh \
    --profile 8.3.0-kubuntu-014 \
    install
```

During reference validation, the manager preserved an
installation that failed verification in an `install-failed-*`
directory.

After correcting the library classification in Build Manager
2.1.1, the existing build was installed successfully without
recompilation.

### Existing installation

Do not remove an existing installation until its contents,
runtime dependencies and operational use have been reviewed.

Use a separate workspace for an independent reproduction test.

## Plugin inventory comparison

The two reference environments provide different combinations
of hardware support and optional functionality.

| Inventory | openSUSE | Kubuntu |
|---|---:|---:|
| GUI plugins | 141 | 125 |
| Server plugins | 136 | 120 |
| Total | 277 | 245 |
| Shared inventory entries | 233 | 233 |
| Profile-specific entries | 44 | 12 |

The Kubuntu inventory includes the following six functions
that were absent from the original openSUSE reference inventory.

| Function | GUI | Server |
|---|---|---|
| APT decoder | Yes | Yes |
| Inmarsat-C decoder | Yes | Yes |
| Morse decoder | Yes | Yes |
| Star Tracker | Yes | Yes |
| SigMF file input | Yes | Yes |
| SigMF file sink | Yes | Yes |

The openSUSE reference environment included additional
hardware-specific plugins.

The inventory comparison describes these particular builds.
Other installations can contain different combinations of
optional plugins.

## Kubuntu reference validation

A complete isolated reproduction was performed on
22 December 2026.

| Verification | Result |
|---|---|
| External source dependency builds | 9/9 |
| Required submodule revisions | 3/3 |
| External compatibility patches | 2/2 |
| SDRangel application patches | 14/14 |
| Reconstructed CMake options | 153/153 |
| Compilation errors | 0 |
| Compiler warnings | 170 |
| Additional compiler warnings compared with production | 0 |
| GUI plugin inventory | 125/125 |
| Server plugin inventory | 120/120 |
| Installed plugin inventory | 245/245 |
| Independent dynamic dependency checks | 247/247 |
| Unexpected project library paths | 0 |
| Isolated Qt plugin instantiation tests | 245/245 |
| MBEVocoder static link checks | 4/4 |
| Installation recovery without recompilation | Passed |

The independent dynamic dependency checks covered the two
application executables and every installed GUI and server
plugin, with `LD_LIBRARY_PATH` removed.

The Qt validation loaded and instantiated each plugin in a
separate process using the Qt offscreen platform.

These extended acceptance tests were performed independently
of the checks built into the Build Manager.

The production installation remained active throughout the
isolated reproduction procedure.

## Validation limits

The reference validation establishes successful source and
build reconstruction on the tested host.

The following areas require separate validation.

- Installation on an independently provisioned operating system.
- Other Linux distributions and toolchain versions.
- Functional testing of every individual plugin.
- Hardware configurations beyond the tested reference setup.
- Long-running operation of the independently reproduced build.
- Bit-for-bit reproducibility across different installation paths.

The compiler warning inventory matched the existing production
build. Individual warnings remain subject to further review.

## Production deployment

Production deployment is deliberately separate from the
build workflow.

Before adopting an isolated installation for operational use,
review the following items.

- Application configuration and preset compatibility.
- Device assignments and receiver identities.
- External library and hardware driver availability.
- Runtime library paths.
- Application data and model directories.
- Web API and MCP server port assignments.
- Backup and rollback arrangements.

The isolated build does not automatically replace an existing
production installation.

## Version history

### 2.1.1

- Corrected external SDRplay API library classification.
- Preserved internal SDRangel library origin checks.
- Validated installation recovery without recompilation.

### 2.1.0

- Added the Kubuntu reference profile.
- Added explicit reference profile selection.
- Added configurable external dependency roots.
- Added installation path placeholder resolution.
- Preserved the original openSUSE default profile.

### 2.0.1

- Original portable Linux Build Manager adaptation.
- Included the openSUSE SDRangel 8.3.0 reference profile.

## Related documentation

- [Project README](../../README.md)
- [Dependency Manager](dependencies/README.md)
- [Dependency manifest](dependencies/manifest-kubuntu.json)
- [SDRangel patch series](../../patches/sdrangel-8.3.0/README.md)

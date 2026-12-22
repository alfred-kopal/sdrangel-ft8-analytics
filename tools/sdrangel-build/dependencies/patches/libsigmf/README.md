# FlatBuffers for the SDRangel libsigmf fork - local build patch

## Upstream reference

- Repository: https://github.com/google/flatbuffers
- Commit: `d8210d5a83faa345046648e520d82b54ea724e35`
- Original Git tree: `516710ac7d394da152fe865612436db26a5f8d8e`
- Patched Git tree: `1591c3dc1ed084cd93f205beba9dfcd161f19061`

## Local modification

This local patch removes two unused variables and their
associated assignments from the FlatBuffers Rust code generator.

The patch was used to build the pinned FlatBuffers compiler
required by the SDRangel libsigmf fork.

Apply this patch inside the external/flatbuffers submodule
of the pinned libsigmf checkout.

## Validation

- Verified against the pinned upstream commit.
- Patch application and resulting Git tree verified.
- Patched source matched the Kubuntu reference build.
- Validation date: 2026-12-22.

## Licensing and attribution

The upstream source retains its original copyright and
licensing terms. The upstream license file is included
unchanged in this directory.

The local modifications are documented in the accompanying
patch file and distributed under the applicable upstream terms.

This patch is maintained independently of the upstream project.

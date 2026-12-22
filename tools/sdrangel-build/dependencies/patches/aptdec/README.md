# APTDec - local build patch

## Upstream reference

- Repository: https://github.com/srcejon/aptdec
- Commit: `d037f77cfaff946318e39293ae97fc2e68595f0f`
- Original Git tree: `942535fbfadfecbf8021c8b43f6e4cb690272115`
- Patched Git tree: `977d95400c0ed611396366aacc159608181eb1e7`

## Local modification

This local patch was used for the GCC 15.2 reference build.

- Mark binary colour palettes with the GCC nonstring attribute.
- Remove unused local variables.
- Make integer comparisons explicit.
- Validate sample counts returned by the input callback.
- Limit stereo sample extraction to the available input data.

Apply this patch at the root of the pinned APTDec checkout.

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

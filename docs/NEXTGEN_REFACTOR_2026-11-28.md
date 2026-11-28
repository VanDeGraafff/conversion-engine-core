# Next-Generation Refactor — Standalone Core Checksum Contract (2026-11-28)

## Relationship
This repo remains the reusable validation core. It does not import private or platform-specific reference case assets or depend on the commercial project's narrative documentation.

## Implemented
Checksum CLI rejects explicit expected digests with invalid hexadecimal syntax or algorithm-specific length. New verdict `invalid-expectation` exits 5. Existing 0–4 meanings remain unchanged; SHA-1 remains default for backward compatibility. Two synthetic regression cases extend the fixture suite.

## Consumer compatibility
Keep the matching implementation and exit-code meanings synchronized with `conversion-engine`. This branch is an independent draft PR; the consumer should be reviewed for integration parity before release. stdlib-only execution and the original workflow TOML shapes remain unchanged.

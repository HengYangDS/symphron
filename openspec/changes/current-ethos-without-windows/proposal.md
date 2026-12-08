## Why

The repository pins ETHOS `0.2.0-beta.11`, three releases behind the current `0.2.0-beta.14`, and its tool lock still resolves every tool for Windows and for musl Linux, which no person or runner here uses. The managed repositories follow the latest released toolchain, support no Windows, and lock only the platforms their checks and releases run on.

## What Changes

- The ETHOS pin moves to the released `0.2.0-beta.14`.
- The toolchain declares the platforms its lock covers once: `linux-arm64`, `linux-x64` and `macos-arm64`.
- The tool lock is regenerated from that declaration, so it holds no Windows or musl entries.

## Capabilities

### New Capabilities

- `toolchain`: the platforms the repository's locked toolchain supports.

### Modified Capabilities

None.

## Impact

Edited `.config/mise/config.toml` and `.config/mise/mise.lock`. Python, uv and gitleaks keep their pins, which are already the latest releases at least a day old. No source or test changes.

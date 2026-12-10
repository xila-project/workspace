# 0007. Rust 1.97 everywhere

- Status: Superseded by 0022
- Date: 2026-11-19
- Source: Recorded (https://github.com/xila-project/core/pull/704, https://github.com/xila-project/applications/blob/main/AGENTS.md, https://github.com/xila-project/platforms/blob/main/AGENTS.md)
- Crates: all
- Review trigger: esp-rs publishes a new toolchain base

## Context

Every Xila repository pins a Rust toolchain and declares a MSRV. The esp-rs Xtensa toolchain for ESP32 and ESP32-S3 is based on Rust 1.97. Cargo refuses crates whose `rust-version` is newer than the compiler. Before this decision the toolchain was pinned at 1.100.0 while the declared MSRV was 1.90, and nothing checked the declared value.

## Decision

Every Xila repository pins the toolchain at 1.97.0 and declares `rust-version = "1.97"`. No API newer than Rust 1.97 is used anywhere. Raise the version only when esp-rs publishes a new base, and update every repository at once. The nightly toolchain with `build-std` for Rust native executables stays separate.

## Impact on the design priorities

- RAM: no cost.
- Flash memory: no cost.
- CPU time: no cost.
- Security and stability: one checked compiler version across all repositories removes the false MSRV risk.
- Maintainability: one version to update in one pass instead of per repository guesses.

## Alternatives that were rejected

- Pinning 1.100.0 with a declared MSRV of 1.90: rejected. The declared value was false and unchecked. The Xtensa toolchain could not build such crates.

## Consequences

- CI installs the pinned toolchain. The workspace `mise/shared.toml` `rust_version` variable matches.
- New language features must wait for the next esp-rs base.

## References

- [chore(toolchain): pin Rust 1.97 and declare it as the MSRV](https://github.com/xila-project/core/pull/704).
- [applications AGENTS.md (section "Rust version")](https://github.com/xila-project/applications/blob/main/AGENTS.md).
- [platforms AGENTS.md (section "Rust version")](https://github.com/xila-project/platforms/blob/main/AGENTS.md).
- [native executables: Rust no_std crate and SDK sysroot](https://github.com/xila-project/core/issues/687).

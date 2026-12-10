# 0022. Rust 1.100 everywhere

- Status: Accepted, supersedes 0007
- Date: 2026-12-10
- Source: Recorded (https://github.com/xila-project/workspace/issues/56, https://github.com/xila-project/platforms/pull/414, https://github.com/xila-project/core/issues/1174)
- Crates: all
- Review trigger: esp-rs publishes a new toolchain base

## Context

Record 0007 pins every Xila repository at Rust 1.97, the base of the esp-rs Xtensa toolchain at that time. It raises the version only when esp-rs publishes a new base, and then in every repository at once.

esp-rs published the Xtensa toolchain `v1.100.0.0` as a full release on 10 November 2026. The releases `v1.98.0.0`, `v1.98.1.0` and `v1.99.0.0` were prereleases, so 1.100 is the first new base after 1.97. `esp-hal` 1.3.0 needs Rust 1.100. The upgrade to it is open work (xila-project/platforms#413).

## Decision

Every Xila repository pins the toolchain at 1.100.0, or uses a newer nightly for `build-std`, and declares `rust-version = "1.100"`. The Xtensa toolchain is `1.100.0.0`. No API newer than Rust 1.100 is used anywhere. The other rules of record 0007 stay: raise the version only when esp-rs publishes a new base, and update every repository at once. The nightly toolchain with `build-std` for Rust native executables stays separate.

## Impact on the design priorities

- RAM: no measured change in static RAM.
- Flash memory: Rust 1.100 makes code larger. Core grows by 1,464 bytes with default features, 1,112 bytes with `graphics` and 808 bytes with `multicast_dns` (xila-project/core#1175). The WebAssembly applications grow by 304 to 4,868 bytes, mostly from larger Unicode tables in `core` (xila-project/applications#444).
- CPU time: no measured change.
- Security and stability: the compiler and the Espressif HAL get their fixes. One checked compiler version across all repositories stays.
- Maintainability: Cargo 1.100 reports unused dependencies. The move removed them in each repository.

## Alternatives that were rejected

- Stay at 1.97 and keep `esp-hal` 1.2: rejected. The next `esp-hal` releases need 1.100, and record 0007 says to follow the esp-rs base.
- Move only Platforms: rejected. Record 0007 needs one version in every repository, and Cargo refuses crates whose `rust-version` is newer than the compiler.

## Consequences

- Xtensa 1.100 does not report `target_feature="windowed"`. The `xila-native-loader` build script takes the call ABI from its target list only (xila-project/core#1174).
- With Rust 1.99 and later, the `Reset` handler of `xtensa-lx-rt` 0.23.0 does not reach `main`, although the firmware links. Platforms stays on `esp-hal` 1.2.3 and takes `xtensa-lx-rt` from the `esp-hal-v1.2.3` tag until the upgrade to `esp-hal` 1.3 (Platforms record 0049, xila-project/platforms#414). A successful build does not prove that Xtensa firmware starts: boot the boards after each toolchain change.
- The flash growth is accepted. The measurements are in xila-project/core#1175 and xila-project/applications#444, both closed.

## References

- [Tracking issue: move every repository to Rust 1.100](https://github.com/xila-project/workspace/issues/56).
- [Record 0007: Rust 1.97 everywhere](0007-rust-1-97-everywhere.md).
- [esp-hal 1.3 upgrade, open](https://github.com/xila-project/platforms/pull/413).

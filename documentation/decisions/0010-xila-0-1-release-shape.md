# 0010. Xila 0.1 release shape

- Status: Accepted
- Date: 2026-11-21
- Source: Recorded (https://github.com/xila-project/workspace/issues/19, https://github.com/xila-project/workspace/pull/23, https://github.com/xila-project/core/issues/276)
- Crates: all
- Review trigger: Xila 1.0 is planned

## Context

The first Xila release needed a shape: what it contains, how it is versioned and which artifacts it ships. workspace#19 records the decisions of 2026-11-21.

## Decision

Xila 0.1 is a preview release. Installing packages on the device is part of it. One Xila version covers Core, Platforms and Tools. Packages declare `major.minor` as their minimum Xila version. Native executables ship in 0.1, with the native ABI and SDK marked unstable. Flash images ship for ESP32-S3, ESP32-C6 and Arduino Nano 33 BLE. Before 1.0, a breaking change bumps the minor version and a compatible change bumps the patch. From 1.0 onward, the major versions must match and the running minor must be at least the declared minor.

## Impact on the design priorities

- RAM: not measured.
- Flash memory: the flash image set is limited to three boards to keep the release verifiable. The Arduino Nano 33 BLE image was measured at 404,116 bytes of the 448 KiB application region (88 percent) on 2026-11-22 (workspace#20). The other board images are not measured here.
- CPU time: not measured.
- Security and stability: packages declare their minimum Xila version. A device refuses a package that needs a newer system.
- Maintainability: one version for the system repositories simplifies the release workflow and the lockfiles.

## Alternatives that were rejected

- Releasing each repository with its own version from day one: rejected because cross-repository git dependencies would need ordered versioned releases.

## Consequences

- The workspace release workflow tags the pinned Core, Platforms and Tools commits.
- The release pass before 0.1 is tracked in workspace#25.

## References

- [Xila 0.1 release](https://github.com/xila-project/workspace/issues/19).
- [Final optimisation and refactoring pass before v0.1.0 (plan)](https://github.com/xila-project/workspace/issues/25).
- [ci(release): coordinate Xila tags and release assets](https://github.com/xila-project/workspace/pull/23).
- [Automate versioned release workflows](https://github.com/xila-project/core/issues/276).

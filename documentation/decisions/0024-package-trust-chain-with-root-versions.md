# 0024. Package trust chain with followed root versions and an enforced index expiry

- Status: Accepted, supersedes 0014
- Date: 2026-12-22
- Source: Recorded (https://github.com/xila-project/applications/issues/580, https://github.com/xila-project/applications/issues/581, https://github.com/xila-project/platforms/issues/625)
- Crates: all
- Review trigger: a root key changes for the first time, or a device gets a trusted clock or a trusted store

## Context

Record 0014 defined the chain with an offline root key and one key for each package. An audit on 2026-12-22 compared the record with the code. Three groups of statements in the record are wrong.

- The record says that the merged code still contains developer key files, and that the installer trusts a single developer key. The migration is complete. The installer verifies from the pinned root key, and no developer key file remains.
- The record says that the repository key signs every developer key. The same record removes these keys.
- The record says that the index expiry rejects stale metadata. No device compared the expiry with a clock.

The audit also found two gaps that the record does not name. A device accepted only a root that the pinned key signed, so a root key change needed new firmware. The applications of the seed image had no origin record, so the key continuity started only after their first upgrade.

## Decision

The four levels of record 0014 stay.

1. The offline root key signs `root.json`. This file lists the root keys and the repository keys, and the signature suites for each role.
2. The repository key signs `index.json`, each registry entry and each presentation document.
3. The registry entry pins the archive by HTTPS URL, SHA-256 and size. It also pins the package key and its generation.
4. The package key signs the manifest and its SHA-256 file inventory. The device then verifies each file hash.

These rules are new:

- The registry publishes each root version at `roots/<version>.json`. A device saves the root keys of the last accepted root. When none of them signed the current root, the device follows the versions in turn. The key that signs a root must be in the root keys of that root, so a root key change takes two versions.
- The device refuses an index after its expiry. It compares the expiry with the system clock. Board firmware starts this clock at its build date or later, so the clock is a lower bound of the time.
- The device saves the repository keys of the last accepted root. When a new root removes one of these keys, the device discards the accepted index version. A leaked repository key can thus not block a repository with a very high index version.
- The seed image contains an origin record for each application that comes from a registry. The key continuity starts with the first boot.

These rules of record 0014 do not change:

- Namespace ownership is checked only when an identifier is published for the first time.
- The pinned package key, or a rotation record that the previous key signed, must authorize an update.
- Breaking changes are allowed before 1.0, without a compatibility layer.

## Impact on the design priorities

- RAM: a device reads one root document and one signature at a time. The saved keys are in memory while a repository is synchronized. Not measured on a device.
- Flash memory: the state record grows by about 270 bytes for one hybrid root key and one hybrid repository key. The seed image grows by about 450 bytes for each application. The two values are calculated. The code size is not measured.
- CPU time: one time comparison for each index. One signature verification for each root version that a device follows.
- Security and stability: a root key can be replaced without new firmware. An index that expired before the firmware build is always refused.
- Maintainability: the registry keeps one more directory. `registry check` refuses a gap in it.

## Alternatives that were rejected

- Correct record 0014 in place: rejected. An accepted record is never rewritten.
- Replace a root key only through new firmware: rejected. A device without an update then trusts a removed key for ever.
- Give the installer its own build date for the expiry: rejected. The clock and the HTTPS client already use the same date from the board firmware.

## Consequences

- The maintainer must keep each version of `root.json` and its signature, and sign two versions to change the root key. The procedure is in `documentation/registry-trust.md` of package_manager.
- The registry must sign its index again before the expiry, or devices refuse it.
- A late clock accepts an index that expired after the firmware build. A clock too far in the future refuses a valid index until the clock is correct.
- A device that did not yet see the root that removes a root key still trusts this key.

## References

- [Record 0014](0014-package-trust-chain-revision.md).
- [package_manager#165](https://github.com/xila-project/package_manager/pull/165) and its decision record 0029, publication of the root versions.
- [registry#56](https://github.com/xila-project/registry/pull/56), the registry keeps the root versions.
- [applications#586](https://github.com/xila-project/applications/pull/586), index expiry.
- [applications#589](https://github.com/xila-project/applications/pull/589), root versions and index version on the device.
- [platforms#631](https://github.com/xila-project/platforms/pull/631), origin records in the seed image.

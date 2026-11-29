# 0014. Package trust chain with root key and pinned package key

- Status: Accepted, supersedes 0002
- Date: 2026-11-28
- Source: Recorded (https://github.com/xila-project/package_manager/issues/94, https://github.com/xila-project/registry/issues/3)
- Crates: all
- Review trigger: the on-device installer verifies from the pinned root key, or a developer key rotates

## Context

Record 0002 defined a two-key model. Since then the registry added an offline root key. A review asked whether each package should carry its own key instead of a shared publisher key. package_manager#94 records the maintainer decision of 2026-11-28.

## Decision

The device trust chain has four levels. The offline root key signs `root.json`. That file lists the allowed repository keys. The repository key signs `index.json`, every registry entry and every developer key. The index version increases and has an expiry. The registry entry pins the archive by HTTPS URL, SHA-256 and size. It also pins the package key that must sign the archive. The package signature over the manifest and its SHA-256 file inventory is verified. Then every file hash is verified.

Developer key files with namespace grants are removed. Namespace ownership is checked only when an identifier is published for the first time. The installer keeps key continuity. An update must be signed by the pinned key. Or a rotation record signed with the previous key must authorize the new key. Breaking changes are allowed before 1.0: migrate, do not keep a compatibility layer.

The most recent merged code still contains the older developer-key namespace files. The migration is tracked in package_manager#94 and registry#3. This record states the decided target.

## Impact on the design priorities

- RAM: one SHA-256 state, one Ed25519 verifier and the pinned keys. Not measured on device.
- Flash memory: not measured.
- CPU time: one extra signature verification per install. Not measured.
- Security and stability: per-package keys limit the blast radius of a leaked publisher key. The offline root key keeps the trust anchor out of CI. The index version and expiry reject stale, rolled-back or mixed metadata.
- Maintainability: fewer key files and one check at first publication simplify the registry.

## Alternatives that were rejected

- Keeping one publisher key for all packages of a developer (record 0002): rejected on 2026-11-28. A leaked publisher key would compromise every package of that publisher.
- Trusting a developer key directly as an anchor on the device: rejected. Only the root key is a trust anchor.

## Consequences

- The on-device installer must verify from the pinned root key. It still trusts a single developer key today.
- Key rotation needs rotation records signed by the previous key.

## References

- [Sign each package with its own key instead of a publisher key](https://github.com/xila-project/package_manager/issues/94).
- [Publish authenticated static package metadata and validate immutable artifacts](https://github.com/xila-project/registry/issues/3).
- [registry README.md](https://github.com/xila-project/registry/blob/main/README.md).
- [registry documentation/architecture.md](https://github.com/xila-project/registry/blob/main/documentation/architecture.md).
- [package_manager documentation/registry-trust.md](https://github.com/xila-project/package_manager/blob/main/documentation/registry-trust.md).

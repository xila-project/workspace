# 0002. Package trust model with two keys

- Status: Superseded by 0014
- Date: 2026-11-02
- Source: Recorded (https://github.com/xila-project/registry/issues/3, https://github.com/xila-project/package_manager/blob/main/documentation/registry-trust.md)
- Crates: all
- Review trigger: the trust chain changes again (see 0014)

## Context

Devices install `.xpk` application packages from a registry. A device must verify who published a package and that the archive was not modified. It must not trust the registry server or the release host.

## Decision

Two signing keys exist. The developer (publisher) key signs each `.xpk` manifest and its SHA-256 file inventory. The repository key signs the registry entries (identifier, version, archive SHA-256 and size, authorized developer key) and the developer-key list. A device trusts the repository key, then the developer key, then the package signature, then the file hashes.

## Impact on the design priorities

- RAM: one SHA-256 state and one Ed25519 verifier on the verification path; not measured on device.
- Flash memory: not measured.
- CPU time: not measured.
- Security and stability: the developer signature covers the archive end to end. A compromised registry or release host cannot swap package content.
- Maintainability: two key roles keep the trust chain short.

## Alternatives that were rejected

- Trusting the registry server or the HTTPS transport alone: rejected because any mirror could then serve modified archives.
- One single key for everything: rejected because online and offline keys need different exposure and rotation.

## Consequences

- A developer key is never a trust anchor on a device.
- The model was revised on 2026-11-28. See 0014 for the current chain.

## References

- [Publish authenticated static package metadata and validate immutable artifacts](https://github.com/xila-project/registry/issues/3).
- [package_manager documentation/registry-trust.md](https://github.com/xila-project/package_manager/blob/main/documentation/registry-trust.md).

# 0009. No version bumps before the first release

- Status: Accepted
- Date: 2026-11-19
- Source: Inferred
- Crates: all
- Review trigger: the first release of the native application ABI or of a Xila package format

## Context

No recorded decision was found. This record is inferred from the code and the history; it states the probable reasons, not a recorded decision. The native application ABI version (`XILA_ABI_VERSION` in `xila-abi-application`) stayed at 0.1 across the whole ABI build-out. core#721, core#739, core#758, core#768, core#771, core#772, core#789, core#794 and core#797 appended slots. They never bumped the version. Earlier per-pull-request minor bumps (0.2, 0.3, 0.4) were reverted to 0.1.

## Decision

Do not bump ABI or interface versions on each pull request while nothing is released. The C application ABI stays at 0.1 until its first release. Additive changes before the first release keep the current version. Only after a release exists does the "additive means minor, breaking means major" policy apply. Status and constant numbers are never reused or renumbered, in any case.

## Impact on the design priorities

- RAM: no cost.
- Flash memory: no cost.
- CPU time: no cost.
- Security and stability: one stable version number avoids mismatched SDK and firmware checks during development.
- Maintainability: version bumps become meaningful only at release time. They stop being noise in reviews.

## Alternatives that were rejected

- Per-pull-request minor bumps: rejected because nothing was released yet, so the bumps were noise.

## Consequences

- ABI slots stay append-only. The version moves only with the first release.

## References

- [feat(abi): dispatch native applications through a startup table](https://github.com/xila-project/core/pull/721).
- [feat(abi)!: release everything a cancelled native process owns](https://github.com/xila-project/core/pull/797).
- [native ABI M3: picolibc, POSIX layer and SDK archives published from Core CI](https://github.com/xila-project/core/issues/686).
- [Xila 0.1 release](https://github.com/xila-project/workspace/issues/19).

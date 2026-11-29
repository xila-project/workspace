# 0003. Application release and registry flow

- Status: Accepted
- Date: 2026-11-02
- Source: Recorded (https://github.com/xila-project/applications/blob/main/AGENTS.md, https://github.com/xila-project/registry/pull/7, https://github.com/xila-project/applications/issues/205)
- Crates: all
- Review trigger: a metadata-only change does not start an application release (applications#205)

## Context

Wasm applications ship as signed `.xpk` bundles. Devices fetch them through registry entries. One rule keeps an application release, its registry entry and the seeded device image consistent.

## Decision

Each Wasm application is released per application with release-plz, under the tag `xila.<app>-v<version>`. The bundle is signed with the developer key on `main` and attached to the GitHub release. Package metadata (summary, licence, source, homepage) lives in the developer manifest. The registry entry (JSON) is generated from the signed archive with `xila-package registry entry`; it is never written by hand. The Platforms seed image consumes the released bundles through the JSON lockfile `tools/fs_image/profiles/bundles.lock.json`, verified with the lockfile `publisher_key`.

## Impact on the design priorities

- RAM: not measured. The flow is host-side.
- Flash memory: not measured.
- CPU time: not measured.
- Security and stability: the lockfile pins each bundle by hash and publisher key. A seed image cannot pick up an unsigned or replaced bundle.
- Maintainability: one generator produces the registry entries. The entry always matches the signed archive.

## Alternatives that were rejected

- Hand-written registry entries: rejected because a hand edit can drift from the signed archive.
- Seeding images with locally built guests by default: rejected for official images. Local builds stay possible through `XILA_BUNDLES_DIR`.

## Consequences

- A metadata-only change still needs a release so that the registry entry is regenerated (applications#205).
- The seed image and the registry must be updated together when an application version changes.

## References

- [applications AGENTS.md (section "Releases")](https://github.com/xila-project/applications/blob/main/AGENTS.md).
- [feat(seed)!: move to Core/Applications main and seed images with application bundles](https://github.com/xila-project/platforms/pull/43).
- [chore(seed): pin the applications 0.2.1 bundles and size-optimize guest builds](https://github.com/xila-project/platforms/pull/204).
- [feat(registry)!: publish generated JSON entries validated by xila-package](https://github.com/xila-project/registry/pull/7).
- [Release the applications when their package manifest changes](https://github.com/xila-project/applications/issues/205).
- [Automate versioned release workflows](https://github.com/xila-project/core/issues/276).

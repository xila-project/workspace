# 0006. Break freely before the first release

- Status: Accepted
- Date: 2026-11-19
- Source: Recorded (https://github.com/xila-project/workspace/blob/main/AGENTS.md, https://github.com/xila-project/registry/pull/14)
- Crates: all
- Review trigger: the first Xila release is cut

## Context

The rule is stated in the workspace AGENTS.md section "Compatibility": before 1.0, breaking changes are allowed, and old formats and options are migrated or replaced instead of keeping compatibility layers. The maintainer decided it on 2026-11-11 (no backward-compatibility notes while Xila is not released) and confirmed it on 2026-11-24 for the registry format migration: registry#14 removed the format 1 entries instead of keeping readers for them. Nothing was released and there were no external users. The evidence is the history. core#739 landed one breaking change with no deprecation shim. The chain core#753, core#931, core#939 did the same. workspace#19 tracks the 0.1 release.

## Decision

As long as Xila is not released, breaking changes are allowed without deprecation. Prefer direct breaking changes over `#[deprecated]` shims, type aliases, old-and-new-side-by-side APIs or multi-step migrations. Rename and remove in one go. Update the callers in Applications and Platforms in follow-up pull requests. They lock Core and Applications through `Cargo.lock`. A breaking merge only bites at their next relock. Each repository's own CI must still be green before a merge.

## Impact on the design priorities

- RAM: no runtime cost. Removing shims can only reduce it.
- Flash memory: not measured. Shim removal can only reduce it.
- CPU time: no cost.
- Security and stability: CI stays green before every merge. Checks are never traded for fewer lines.
- Maintainability: this is the main gain. No compatibility layers accumulate before the first release.

## Alternatives that were rejected

- Deprecation shims and gradual migrations before 1.0: rejected because they add code that must be removed later anyway.

## Consequences

- Applies to the graphics lock rework, the error model, the LVGL migration and the ABI renumbering.
- After the first release, the normal versioning policy applies.

## References

- [workspace AGENTS.md (section "Compatibility")](https://github.com/xila-project/workspace/blob/main/AGENTS.md).
- [feat(registry): move to entry format 2, delete the format 1 entries](https://github.com/xila-project/registry/pull/14).
- [refactor(abi)!: remove the legacy C ABI](https://github.com/xila-project/core/pull/739).
- [refactor(io)!: one shared I/O error kind for file systems, the VFS and the network](https://github.com/xila-project/core/pull/753).
- [refactor(io_error)!: convert errors with From and remove duplicate aliases](https://github.com/xila-project/core/pull/931).
- [Xila 0.1 release](https://github.com/xila-project/workspace/issues/19).

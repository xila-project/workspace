# 0001. Repository ownership and dependency direction

- Status: Accepted
- Date: 2026-11-02
- Source: Recorded (https://github.com/xila-project/workspace/blob/main/AGENTS.md)
- Crates: all
- Review trigger: a new repository joins the workspace, or a new edge would make `core` or `package_manager` depend on another Xila repository

## Context

Xila is split into several public repositories. Without one written rule, each repository could add dependencies on any other repository. Cycles would block independent builds, tests and releases.

## Decision

Each repository owns one part of the system. `core` owns the kernel subsystems and the reusable libraries. `applications` owns all native and Wasm applications, the Wasm host and guest API, and the on-device `package` executable. `platforms` owns the platform drivers, the per-platform examples and the seeded filesystem image; it is the integration point. `package_manager` owns the package build, manifest, signing, verification and registry logic; it stays a leaf. `registry` holds the package registry metadata only. `workspace` orchestrates the repositories as submodules and owns the shared CI tooling.

The dependency direction is `core <- applications, platforms`, `package_manager <- applications, platforms`, `applications <- platforms`, and `platforms <- core, applications` as development dependencies only. New signing, verification, manifest or registry logic goes into `package_manager`, never into scripts in other repositories.

## Impact on the design priorities

- RAM: not measured. The rule adds no runtime cost.
- Flash memory: not measured. No runtime cost.
- CPU time: not measured. No runtime cost.
- Security and stability: one owner for the package trust logic removes duplicated verification code.
- Maintainability: one owner per concern keeps every repository buildable and releasable on its own.

## Alternatives that were rejected

- Letting each repository depend on any other repository: rejected because cycles would block independent builds and releases.
- Keeping the packaging logic in `applications` or in workspace scripts: rejected because `core` must reuse it for firmware verification without a cycle.

## Consequences

- Any new edge that makes `core` or `package_manager` depend on another Xila repository must be flagged in review.
- The known exception `core -> package_manager` in `libraries/firmware_update` must be removed later.
- Cross-repository Cargo dependencies use `branch = "main"`; `Cargo.lock` pins the exact commit.

## References

- [workspace AGENTS.md (sections "Repository responsibilities" and "Dependency direction")](https://github.com/xila-project/workspace/blob/main/AGENTS.md).

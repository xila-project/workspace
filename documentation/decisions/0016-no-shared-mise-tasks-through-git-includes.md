# 0016. No shared mise tasks through git includes

- Status: Rejected
- Date: 2026-11-28
- Source: Recorded (https://github.com/xila-project/workspace/issues/35, https://github.com/xila-project/core/issues/934, https://github.com/xila-project/platforms/issues/262, https://github.com/xila-project/applications/issues/246, https://github.com/xila-project/tools/issues/14)
- Crates: all
- Review trigger: mise ships a stable, local include mechanism

## Context

The reduction audit (rank 9) proposed sharing the identical `ci:format-toml`, `ci:lint-workflows` and `ci:toolchain` mise tasks from a pinned workspace revision. The gain was about 50 duplicated lines across four repositories.

## Decision

Rejected. mise accepts shared tasks only through `[task_config] includes` with a git URL. That requires `[settings] experimental = true` in every repository. It also needs a network fetch on the first local and CI run. Every change needs a pin update in four repositories. Instead, keep the identical tasks local in each repository and keep repository-specific checks and package lists local.

## Impact on the design priorities

- RAM: no runtime cost.
- Flash memory: no runtime cost.
- CPU time: local tasks avoid a network fetch at the start of local runs and CI jobs.
- Security and stability: no experimental mise setting and no remote task fetch at build time.
- Maintainability: the 50 duplicated lines stay, but each repository controls its own tasks without a pin dance.

## Alternatives that were rejected

- Sharing the tasks through `[task_config] includes` with a git URL: rejected for the cost in settings, network fetches and pin updates described above.

## Consequences

- The closing issues workspace#35, core#934, platforms#262, applications#246 and tools#14 record this reason.
- If mise ships a stable, local include mechanism, this decision can be revisited with a new record.
- The action `setup-rust` installs the `rust_version` variable of a repository that has no `ci:toolchain` task. A repository with a plain toolchain therefore does not keep this task.

## References

- [ci: share identical mise tasks from the workspace](https://github.com/xila-project/workspace/issues/35).
- [ci: share identical mise tasks from the workspace](https://github.com/xila-project/core/issues/934).
- [ci: share identical mise tasks from the workspace](https://github.com/xila-project/platforms/issues/262).
- [ci: share identical mise tasks from the workspace](https://github.com/xila-project/applications/issues/246).
- [ci: share identical mise tasks from the workspace](https://github.com/xila-project/tools/issues/14).

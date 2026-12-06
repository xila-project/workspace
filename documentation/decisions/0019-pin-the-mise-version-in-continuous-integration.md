# 0019. Pin the mise version in continuous integration

- Status: Accepted
- Date: 2026-12-06
- Source: Recorded (https://github.com/xila-project/workspace/issues/47, https://github.com/jdx/mise/pull/16283)
- Crates: all
- Review trigger: a newer mise release is needed, or the pinned version is older than the last mise release that fixed a download problem

## Context

Between 30 November 2026 and 1 December 2026, jobs in Core, Platforms and Applications failed at random while mise installed a tool from a GitHub release. The tools were `github:esp-rs/espup` 0.19.0, `github:trunk-rs/trunk` 0.21.14 and `aqua:rhysd/actionlint` 1.7.7. mise reported a checksum mismatch or a missing checksum entry. A rerun of the same job passed.

The cause was in mise, not in the lockfile, the cache or the release assets. The release asset network of GitHub sometimes answers a download with the nonstandard HTTP status 618 and a short error body (`jwt:expired`). Every mise version before 2026.12.0 accepted that answer as a success and saved the error body as the downloaded file. The verification step then failed. The "Actual" checksum differed in every run because the saved body differed. The error came within about 100 ms because the answer arrived at once.

mise 2026.12.0 treats such a status as an error and retries the download.

## Decision

GitHub Actions in Xila repositories install mise 2026.12.0 or newer, set explicitly with the `version` input of `jdx/mise-action`. The variable `mise_version` in `mise/shared.toml` is the single source of this version. `scripts/validate_workspace.py` fails when a workflow or composite action of the workspace uses another version. The composite actions `setup-rust` and `setup-node` take the input `mise-version`, which defaults to the same value.

## Impact on the design priorities

- RAM: none.
- Flash memory: none.
- CPU time: one download less per failed job, because no job needs a manual rerun.
- Security and stability: the mise version no longer changes between runs. A job installs the pinned release, not the newest release.
- Maintainability: one variable and one validator check. A mise update is a deliberate change of the pin in each repository.

## Alternatives that were rejected

- A retry wrapper around `mise install`: rejected. It hides the fault and does not fix the old mise versions that a restored cache can keep.
- `min_version` of `jdx/mise-action`: rejected for now. The input exists only in releases of the action newer than the version that the workspace uses. It also lets the newest mise release enter every job without review.
- Excluding the mise download directory from the cache: rejected. The cache did not cause the fault.
- A committed `mise.lock`: rejected for this fault. The lockfile entry that mise names in the error is made in memory from the release checksum. A committed lockfile does not prevent a bad download. It is still an option for reproducible tool versions (see mise lockfile documentation).

## Consequences

- Consumer repositories that call `jdx/mise-action` directly must set `version` to the value of `mise_version`. The follow-up list is in workspace#47.
- A mise update is a pull request that changes `mise_version` and every pin in one step.
- Review the pin when a mise release fixes a defect that Xila jobs show.

## References

- [CI: mise checksum mismatch when installing github tools](https://github.com/xila-project/workspace/issues/47).
- Upstream: mise pull request 16283, "retry downloads that GitHub answers with nonstandard status 618", and issues 16284, 16285 and 16287.

# Project Overview

This is the Xila **multi-repository workspace**: it orchestrates the public `xila-project` repositories as Git submodules under `repositories/`, provides shared CI tooling (composite actions, reusable workflows, pinned tool versions), and runs cross-repository integration checks against the exact pinned submodule revisions. It contains no product source code of its own. Each submodule stays independently buildable, releasable and responsible for its own unit tests, and has its own `AGENTS.md` where present. Follow that file when working inside a submodule.

Layout:

- `repositories/<name>/`: Git submodules, one per active public repository (`core`, `platforms`, `applications`, `package_manager`, `registry`, `tools`, `website`, `brand`, `media`, `package-action`, `web_interface`, `board_manager`, `wasm_application_template`, `wasm_c_application_template`, `wasm_zig_application_template`, `native_c_application_template`, `native_rust_application_template`, `native_zig_application_template`, `.github`). Private and archived repositories are deliberately excluded.
- `mise.toml`: workspace tasks. `mise/shared.toml`: version pins in `[vars]` and the Cargo wrapper; consumer repositories may include it from a pinned workspace revision, so treat its variables as a public interface.
- `scripts/validate_workspace.py`: offline validation of `.gitmodules`, gitlinks and CI invariants.
- `scripts/integration/check.sh`: cross-repository Cargo graph resolution of Platforms and `tools` (`metadata`) and native/Wasm builds, including the `xila` command line (`check`), using Platforms' `tools/dev/local_overrides.py` to patch Cargo dependencies to the local submodule sources.
- `.github/workflows/ci.yml`: the workspace's own gate (quality → integration → `required`).
- `.github/workflows/quality.yml`: reusable `workflow_call` workflow for consumer repositories; it calls `ci:format-rust`, `ci:format-toml` and `ci:lint-workflows`, which the **caller** must define, plus the optional `extra-task` input (a caller task such as `ci:quality-extra`). Consumers must pin it to a commit on workspace `main`: Actions cannot load a reusable workflow from a commit that is only on a deleted branch.
- `.github/actions/setup-rust/`, `.github/actions/setup-node/`: reusable composite actions for consumer repositories.

## Repository responsibilities

| Repository | Owns |
|---|---|
| `core` | Kernel subsystems and reusable libraries. |
| `applications` | All native and Wasm applications, the Wasm host/guest API, the on-device `package` install executable, and building/publishing Wasm application packages. |
| `platforms` | Platform drivers, per-platform examples and the seeded filesystem image; it is the integration point that assembles everything. |
| `package_manager` | Single source of truth for package build, manifest, signing, verification and registry logic: `no_std` libraries, reusable packaging workflows and the desktop `xila-package` CLI, which should expose every such feature. |
| `registry` | Package registry (metadata only, like `crates.io-index`): per-version registry entries generated from signed archives, which stay in each project's releases, plus the published developer keys; signed by the repository key. |
| `tools` | The `xila` developer command line (Cargo package `xila-tools`): image building and packaging. It provides the file system image engine library (`xila-tools-image`), which Platforms links so that images match the firmware's Core, and `xila package`, which embeds `package_manager`'s command line. Image data (profiles, shortcuts, repositories) stays in Platforms. |

## Dependency direction

`A ← B` means B depends on A.

```
core            ← applications, platforms, tools
package_manager ← applications, platforms, tools
applications    ← platforms
tools           ← platforms
platforms       ← core, applications (dev-dependencies only, for tests)
```

- `core` must not depend on another Xila repository, except Platforms test drivers as dev-dependencies. Known exception to remove later: the standalone CI probe `core/tools/verification_probe` (outside the Core Cargo workspace) pins `package_manager`'s verification crate; it belongs in `package_manager`.
- Cross-repository Cargo git dependencies use `branch = "main"`, never `rev` or `tag`; `Cargo.lock` holds the exact commit, CI builds with `--locked`, and repinning is `cargo update -p <crate>`. Every repository must use the same reference so Cargo unifies Core, Applications, package_manager and tools instead of resolving duplicate copies. Workflows that check out a matching repository read the locked commit (`tools/ci/locked_revision.py`) instead of hard-coding it.
- Exception: `native_rust_application_template` pins Core with `rev = "<full SHA>"`. Its `rust-toolchain.toml` nightly must equal the `nightly_version` in `mise.toml` of that exact Core revision (the native `build-std` exception, core#687), and `branch = "main"` would let `cargo update` move Core without the nightly. The template is a leaf that nothing depends on, so it cannot cause duplicate copies. Its README describes the update.
- `package_manager` is a leaf: it must not depend on any Xila repository, so every consumer can reuse its verification code without cycles.
- `tools` depends on Core and `package_manager` only, never on Platforms or Applications (Platforms consumes it).
- Put new signing, verification, manifest or registry logic in `package_manager` (library + CLI), not in scripts in other repositories.

## Package trust model

- **Root key** is kept offline and signs only `root.json`, which lists the allowed repository keys.
- **Repository key** signs `index.json` and every registry entry.
- **Registry entry** pins the archive (HTTPS URL, SHA-256 and size) and, for each package identifier and version, the one package key and its generation that must sign the archive.
- **Package key** signs the `.xpk` manifest and its SHA-256 file inventory.
- Devices pin the root key (`root.pub`); installation verifies root key → repository key → registry entry → package key → package signature → file hashes. The repository key is a delegate of the root key, so a new `root.json` replaces it without a firmware update. Keep the keys separate, and never treat a repository key or a package key as a trust anchor.
- **Fleet key** signs only fleet lists: the exact packages that a group of devices must run. The fleet source that serves them is separate from each registry. The fleet key selects packages, and never replaces a check of the chain above ([decision record 0025](documentation/decisions/0025-fleet-source-outside-the-registry.md)).
- Key changes use signed rotation records: a rotation binds the package identifier, the next generation and both keys, and carries the previous key's signature. An update must be signed by the pinned package key, or by a key that a rotation record signed with the previous key authorizes.

This is the chain of [decision record 0014](documentation/decisions/0014-package-trust-chain-revision.md), with the per-package keys of [package_manager#95](https://github.com/xila-project/package_manager/pull/95).

# Rules for every Xila repository

These apply in the workspace and in every submodule. A submodule's own `AGENTS.md` adds rules for that repository; when the two disagree, the submodule's file wins for code inside it.

| Repository | Instructions |
|---|---|
| `core` | [`core/AGENTS.md`](https://github.com/xila-project/core/blob/main/AGENTS.md) |
| `platforms` | [`platforms/AGENTS.md`](https://github.com/xila-project/platforms/blob/main/AGENTS.md) |
| `applications` | [`applications/AGENTS.md`](https://github.com/xila-project/applications/blob/main/AGENTS.md) |
| `package_manager` | [`package_manager/AGENTS.md`](https://github.com/xila-project/package_manager/blob/main/AGENTS.md) |
| `tools` | [`tools/AGENTS.md`](https://github.com/xila-project/tools/blob/main/AGENTS.md) |
| `website` | [`website/AGENTS.md`](https://github.com/xila-project/website/blob/main/AGENTS.md) |
| `brand` | [`brand/AGENTS.md`](https://github.com/xila-project/brand/blob/main/AGENTS.md) |
| `media` | [`media/AGENTS.md`](https://github.com/xila-project/media/blob/main/AGENTS.md) |
| `web_interface` | [`web_interface/AGENTS.md`](https://github.com/xila-project/web_interface/blob/main/AGENTS.md) |
| `board_manager` | [`board_manager/AGENTS.md`](https://github.com/xila-project/board_manager/blob/main/AGENTS.md) |
| `registry`, `package-action`, the application templates, `.github` | No file of their own: this file and their README apply |

- **Language.** Plain English in code, comments, documentation, commit messages, pull requests and issues. Spell words out in identifiers and text (`device`, not `dev`; `directory`, not `dir`; `configuration`, not `config`) unless an external API, format or existing path imposes the short form.
- **No tool attribution.** Commit messages, pull requests, issues, reviews, comments and documentation describe the change, never the tool or assistant that helped write it: no `Co-Authored-By` trailers for tools and no "Generated with" lines. Check `git log -1 --format=%B` after committing.
- **Commits and pull requests.** Conventional commit titles (`feat(scope): …`, `fix: …`, `docs: …`). One pull request per concern in each repository, against `main`, with green CI before merge; pull requests are squash-merged with the title as subject, unless the repository's own `AGENTS.md` defines another workflow (`media` commits directly to `main`). State in the description what was run to verify the change.
- **Required checks.** The branch rule "Protect main" of `core`, `platforms` and `applications` names the real jobs of the workflows, not a summary job. When you change a job name or a matrix value of such a job, the rule must change at the same time. If it does not, each pull request waits for a check that never starts. A required job has no `needs:` on a job that can be skipped, no path filter, and no `if:`. One exception applies only in a repository whose branch rule has an active merge queue (`core` and `platforms`): a job that only the queue runs has exactly `if: github.event_name != 'pull_request'` and no matrix. Activate the queue before you merge such a condition, and remove the condition before you remove the queue. If you do not, GitHub counts the skipped job as passed and nothing runs it before `main`. The rule does not name each check: before a merge, make sure that all checks pass, not only the required ones. `package_manager`, `registry` and `tools` still use the summary job `required`. To list the names: `gh api repos/xila-project/<name>/rulesets`, then `gh api repos/xila-project/<name>/rulesets/<identifier>`.
- **Cross-repository changes.** Land them upstream first, following the dependency direction above: Core and `package_manager`, then Applications and `tools`, then Platforms, then the workspace gitlinks. A downstream pull request stays a draft until the upstream one is merged, then relocks the lockfile with `cargo update -p <crate>` and builds with `--locked`.
- **Issues.** Track all work in issues; see [Issue tracking](#issue-tracking).
- **Optional features.** Put every non-essential feature behind a Cargo feature, in every repository, so that boards with little flash can leave it out. A feature is non-essential when Xila can boot, log in and run applications without it, for example shell line editing and completion, Bluetooth, crash reports, audio, neural network backends, debug transports and optional drivers. Give the Cargo feature a spelled-out name and document it in the crate README. With the feature off, the build must succeed and add no code or static data. The board crates in Platforms choose which features they enable. This rule applies only where flash memory or RAM is scarce. Code that runs only on a computer, such as the native drivers, the native example and the command lines, has each function always on, unless it needs a system library that many computers do not have. A pull request that adds a feature names the Cargo feature that gates it and checks the build with it off. See [workspace#32](https://github.com/xila-project/workspace/issues/32).
- **Cryptographic agility.** Identify the algorithm in each stored or transmitted cryptographic value and accept it only under authenticated policy. Keep algorithm dependencies, types and encoded lengths behind the operation interfaces in [decision 0020](documentation/decisions/0020-make-cryptographic-algorithms-replaceable.md).
- **Compatibility.** Before 1.0, breaking changes are allowed: migrate or replace old formats and options instead of adding compatibility layers, and say so in the pull request. Never delete or rewrite published releases and tags.
- **Secrets and privacy.** Never commit secrets, local paths, device serial numbers, network names or personal data. Scripts take secret values from files passed as arguments and never print them.
- **Hardware.** Flashing and serial-port access to physical boards are done by the maintainer or a session they authorise, never by unattended automation.

## Design priorities

Treat Xila as an optimization problem. The goal is to give the most features. Every change must respect these constraints, in this order of importance:

1. RAM and flash memory, with the same weight. Xila must run on devices with as little as 256 KB of RAM, and the firmware must fit the flash memory of each supported board.
2. CPU time, a little less important than RAM and flash memory.
3. Security and stability, a little less important than CPU time.
4. Maintainability: a small code base, a consistent style and a clear structure.

When two constraints conflict, the higher one wins. When a change trades RAM for flash memory or flash memory for RAM, compare the measured bytes: the change is acceptable when the total decreases, unless a supported board then has too little of the resource that grows. A refactor that removes code but adds RAM or flash memory needs a measured reason before merge. Do not remove a security or stability check to save lines. Measure RAM and flash memory on a 32-bit target when a change adds shared, generic or async code.

## Issue tracking

Every bug, feature, follow-up, upstream problem and design decision gets an issue, even when it is fixed right away or deliberately left alone.

**Why.** Pull requests record what changed, not what was considered and rejected. Issues keep the reasoning: measurements, the options weighed, the tradeoffs and the conditions under which a choice should change. They let anyone:

- challenge a decision later, for example when an optimisation needs it, without measuring everything again;
- find the workaround to remove when an upstream fix lands;
- pick up paused work without the original context.

**What to file.**

- **Bugs and features:** in the repository that owns the code (see [Repository responsibilities](#repository-responsibilities)).
- **Follow-ups:** for review findings, deferred scope and known limitations left by a pull request, open an issue and link it from the pull request.
- **Design decisions and tradeoffs:** for choices with alternatives, such as a memory layout, a partition size, a feature left off a board or a rendering mode, open an issue even if nothing is left to do. It holds the numbers and the reason, and says what would make the decision worth revisiting.
- **Upstream problems:** for a bug or missing feature in a third-party project, open the issue upstream and a tracking issue in the Xila repository that depends on it. Describe the use case generically upstream, without the Xila name or links to Xila code. The tracking issue links the upstream one and names the workaround in Xila.

**How.**

- **Body structure:** issues filed through the forms of `xila-project/.github` already have their fields. For other issues, use these sections: Problem, Findings (measurements with dates and the setup they were taken on), Options with their tradeoffs, Decision and why, Status.
- **State in the description:** keep the state in the description, not in comments. Edit the body, tick task lists and update the Status section. Fold useful comment content into the body.
- **Links:** link related issues and pull requests both ways. Code that holds a workaround or a deliberate limitation names its issue in a comment.
- **Paused or rejected work:** never close or drop such an issue without a reason. Mark it paused, or close it as not planned. Write the reason in the Status section, so that the decision can be found and challenged.
- **Before an optimisation or redesign:** search the issues of the repositories involved for earlier decisions on the same area. Then reopen or update those issues instead of starting over.

## Coding agents

These rules apply to coding agents that work on Xila repositories, in addition to the rules above.

- **Worktree.** Fetch `origin` first. Then create your own worktree of the target repository. The path after `worktree add` is relative to `repositories/<name>`, so `../../../` puts the worktree in a `worktrees/` directory beside the workspace checkout: `git -C repositories/<name> worktree add ../../../worktrees/<short-name> -b <branch> origin/main`. Do not work in the shared submodule checkout.
- **Scope.** Push branches only in the repositories that your task names. Open the pull requests as described in "Commits and pull requests". Do not merge unless the maintainer tells you to. Report each pull request URL and head commit.
- **Verification.** Before you open a pull request, run the tests and lints of the repository that cover your change (see "Shared machine").
- **Continuous integration.** If CI fails, fix the cause. Nothing resumes you after you stop, so keep checking `gh pr checks` until CI passes or the failure is clearly outside your change.
- **Shared machine.** Several agents build at the same time. Set `CARGO_BUILD_JOBS=4` for each Cargo or mise build. Locally, run the smallest set of tests that covers your change; CI runs the rest.
- **Disk.** Keep at least 40 GB free (`df -h /`). If less is free, stop and report. When you finish, run `cargo clean` in your worktree, then remove the worktree with `git worktree remove`. Do not run `rm -rf` on relative or unchecked paths.
- **Hardware.** Unless the maintainer authorises your session for a specific board, do not open serial ports (`/dev/ttyUSB*`, `/dev/ttyACM*`) or run flashing tools (`espflash`, `probe-rs`, `openocd`). Build the firmware and report the output files and the flash commands.
- **Autonomy.** Work until the task is complete. Stop and ask only for a decision that belongs to the maintainer.

# Build & Test Commands

- Validate workspace structure (no network, no submodules needed): `mise run workspace:validate`
- Lint GitHub Actions workflows: `mise run ci:lint-workflows`
- Initialize all submodules: `mise run repositories:initialize`; only those needed for integration: `mise run repositories:initialize-runtime`
- Show pinned revisions: `mise run repositories:status`
- Advance submodules to their tracked `main`: `mise run repositories:update` (prints a submodule log diff for review)
- Install native Linux build packages (delegates to Platforms): `mise run ci:packages-integration`
- Install locked Node dependencies for Platforms and Applications: `mise run ci:node-dependencies`
- Resolve the cross-repository Cargo graph: `mise run integration:metadata`
- Full integration build: `mise run integration:check` (slow; native check plus Wasm release builds of the demo applications)

All task names use `<namespace>:<command>`. Tasks declare their own tools, so running a task installs only what it needs.

# Architecture & Implementation Guidelines

- **Ownership boundary.** The workspace owns orchestration, shared CI tooling and integration checks only. Firmware, filesystem images, Wasm demos, package content, app sources, issue/PR templates (in `xila-project/.github`) and the native package list (in Platforms' `mise.ci.toml`) belong to their own repositories. Do not duplicate them here; delegate instead.
- **Native packages.** Never add `apt-get` to workflows or a `[bootstrap] packages` table to `mise/shared.toml`. `ci:packages-integration` must keep delegating to `cd repositories/platforms && mise -E ci run ci:packages-host`. `validate_workspace.py` enforces this and also checks that the pinned Platforms revision still provides that task and the required packages.
- **Submodule rules** (enforced by `validate_workspace.py`): each path is `repositories/<name>`, its URL is exactly `https://github.com/xila-project/<name>.git`, it tracks `branch = main`, and `.gitmodules` and the tracked gitlinks match one-to-one. `core`, `platforms`, `applications`, `package_manager`, `registry` and `tools` are required for integration. When adding or removing a repository, update `.gitmodules`, the gitlink, `REQUIRED` in the validator (if relevant), `repositories:initialize-runtime`, the CI checkout step and the README together.
- **Pinned, not floating.** CI validates the specific committed gitlink combination. Updating submodules only moves the local checkout; the gitlink change must be reviewed and committed in this repository. Never push to a submodule's remote as a side effect of workspace work.
- **Do not repin to unmerged commits.** A gitlink on `main` must point to a commit reachable from that submodule's `main`. Temporary pins to PR branches are acceptable only in a draft PR and must be repinned to the merged SHA before merge.
- **Versions.** Tool versions live in `[vars]` in `mise/shared.toml` and are referenced as `{{ vars.<name> }}`; do not hard-code versions in tasks or workflows. Pin GitHub Actions to explicit versions, and tell consumers to reference workspace actions and workflows by full commit SHA.
- **Rust version.** Every Xila repository uses one Rust version, 1.100, as both the pinned toolchain (`rust_version` here, and in each repository's mise vars) and the declared MSRV (`rust-version`). It follows the esp-rs Xtensa toolchain base. Do not use language features or std/core APIs newer than 1.100. Raise it only when esp-rs publishes a new base, and then in every Xila repository at once. The nightly with `build-std` used for Rust native executables (core#687) is a separate exception.
- **Workflow style.** Step names follow `"<Phase> | <Description>"` (e.g. `Setup | …`, `Validate | …`, `Lint | …`, `Test | …`, `Gate | …`). Keep `permissions: contents: read`, `persist-credentials: false` on checkout, and a `timeout-minutes` on every job. Run commands through `mise run` tasks rather than inline scripts.
- **Build cache.** The mr-boxington cache is enabled in the integration job (`cache-generation: v1-workspace-integration`). `scripts/integration/check.sh` runs Cargo from a shell script, so it picks `mbx` or `cargo` itself the way the mise Cargo wrapper does (`XILA_MBX=1`, set by the setup-rust action); keep every Cargo call in that script going through its `cargo` function, or the cache becomes ineffective. It uses `cache-mode: objects`: the repository root has no `Cargo.toml`, and target mode's save step runs `cargo metadata` there and fails.
- **Validator changes.** `validate_workspace.py` must remain runnable without network access and without initialized submodules (checks that need a submodule run only when it is present).

# Non-Negotiables

- Keep `.superpowers/`, `.mise/`, `target/` and `.dev-environment/` out of Git.
- Before updating submodules, confirm none has uncommitted local work. Never reset or discard changes inside a submodule without asking.
- After editing workflows, `.gitmodules`, `mise.toml` or `mise/shared.toml`, run `mise run workspace:validate` and `mise run ci:lint-workflows`. After changing integration scripts or repinning runtime submodules, run at least `mise run integration:metadata`, and `integration:check` when feasible; report what was actually run.
- Make changes to submodule code in the submodule's own repository and through its own PR, following its `AGENTS.md`; the workspace only records the resulting gitlink.
- Do not reintroduce a Docker development image; the workspace is native mise only.

## Releases

Core, Platforms and Tools share the Xila version in their Cargo workspace
manifests. Before 1.0, a breaking change bumps the minor version and compatible
changes bump the patch. Review version bumps and changelog changes in release
pull requests. Record the merged commits in the workspace release pull request.
Keep dependencies on `main` and align each `Cargo.lock` with the workspace
gitlinks.

The workspace and all three repositories use `vX.Y.Z` on the selected commits.
Platforms hosts the release downloads, checksums and notes. Applications and
package_manager use independent versions and tags. Only the application SDK,
Tools and package_manager are intended for crates.io.

See [the Xila release policy](https://github.com/xila-project/core/issues/276).

# Design decisions

Read `documentation/decisions/` before you change a design that a record covers, and add or supersede a record when you make a design choice.

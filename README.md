<h1>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/brand/header-dark.svg">
  <img src=".github/brand/header-light.svg" alt="Xila Workspace - Shared tooling and cross-repository integration." width="1280">
</picture>
</h1>

[Documentation](https://www.xila.dev/docs/) ·
[Try Xila](https://platforms.xila.dev/) ·
[Community](https://matrix.to/#/#xila:anneraud.fr)

This repository is the **multi-repository development and integration workspace**
for Xila. It replaces the legacy Docker-based development image with native
[mise](https://mise.jdx.dev/) tasks, Git submodules and shared GitHub Actions.

Each constituent repository remains independently buildable, releasable and
responsible for its own unit tests. Workspace CI validates *specific pinned
combinations* of repositories, not floating `main` branches.

## Get started

```sh
git clone --recurse-submodules https://github.com/xila-project/workspace.git
cd workspace
mise run workspace:validate
# On Debian/Ubuntu, install required native development libraries first:
mise run ci:packages-integration
mise run ci:node-dependencies
mise run integration:metadata
mise run integration:check
```

For a smaller checkout, clone normally and initialize only integration dependencies:

```sh
mise run repositories:initialize-runtime
```

The `repositories/` directory contains Git submodules of all currently active
**public** Xila organization repositories, including Core, Platforms,
Applications, the package manager, the package registry, the package action, the developer tools (the `xila` command line: image building and packaging), the board manager, the shared web interface components, the application templates, website, brand and media.
Private repositories (for example business plans) and archived repositories
are deliberately excluded. A normal clone does not automatically download
submodule content.

## Revisions and updates

All submodules are pinned by their tracked gitlink SHAs.
`mise run repositories:status` prints the current revisions.
`mise run repositories:update` explicitly checks out the latest configured
`main` revisions: **review the diff and commit the new gitlinks** after
validating compatibility. Updating a submodule does not push to that repository.

## CI architecture

- `.github/actions/setup-rust/`: reusable composite action for mise, pinned
  Rust toolchain and opt-in mr-boxington cache; the caller decides its cache
  generation/mode and retains its own `mise.ci.toml` tasks. It does not set
  `CARGO_INCREMENTAL`: Cargo 1.99 and later turn incremental compilation off
  when `CI` is set. The toolchain task has a limit of 5 minutes, so that a
  download that stops does not hold the runner until the job limit. After a
  failure or a timeout, the action removes each toolchain that the task added
  and runs the task one more time. The limit needs `setsid` and `timeout`
  (Linux); without them, the task runs one time without a limit.
- `mise_version` in `mise/shared.toml`: the mise version that every workspace
  workflow and composite action installs (input `mise-version` of the actions).
  `workspace:validate` checks each use of `jdx/mise-action`. Consumer
  repositories must use the same value, because mise versions before 2026.12.0
  save a GitHub download error as the downloaded file and fail with a checksum
  mismatch (decision 0019).
- `.github/workflows/quality.yml`: reusable formatting/actionlint workflow for
  Xila repositories, to be adopted as consumers are migrated.
- `.github/workflows/codeql.yml`: reusable CodeQL analysis for the repositories
  with Rust code. A pull request analyses every language except Rust. The run on
  `main` and the weekly run include Rust, so look at the alerts after a merge.
  The caller gives `security-events: write` and the list of languages. The
  default CodeQL configuration of GitHub must be off in the repository, because
  GitHub refuses the results of a workflow while it is on.
- `.github/workflows/ci.yml`: workspace-only integration gate using pinned
  submodules. Native dependencies are owned by Platforms' `mise.ci.toml` and
  applied through its `ci:packages-host` task from
  `mise run ci:packages-integration`; Workspace keeps no duplicate package list.
  Node tools and locked npm dependencies are installed through
  `mise run ci:node-dependencies`. Integration uses
  `platforms/tools/dev/local_overrides.py` to patch Cargo dependencies to
  locally checked-out sources.

The integration job enables the mr-boxington cache (its own cache generation,
`v1-workspace-integration`, object mode). `scripts/integration/check.sh` runs Cargo from a
shell script, so it selects `mbx` when `XILA_MBX=1` (set by the shared action)
and plain `cargo` otherwise, like the mise Cargo wrapper. Caches are saved from
pushes to `main` and only restored by pull requests, merge-queue and manual runs.

Default issue and PR templates are stored in the separate organization-wide
`xila-project/.github` repository. Do not duplicate them here.

## Vulnerability inventory

The workspace provides a reusable workflow (`.github/workflows/nanobom.yml`) that product
repositories call to upload source SBOMs to [https://vulnerabilities.xila.dev/](https://vulnerabilities.xila.dev/).
Each product repository runs its own caller workflow on push to `main`, a weekly schedule,
and manual `workflow_dispatch`. This per-repository model ensures evaluations appear
directly in each repository's Actions runs and associate findings with the commit that
introduced them.

Set the repository Actions secret `NANOBOM_TOKEN` in each caller repository to its project's
Nanobom upload token. The workflow defaults to the instance URL `https://vulnerabilities.xila.dev`
and the organization slug `xila`. Organization or repository Actions variables can override
these settings:

- `NANOBOM_URL`: overrides the Nanobom instance URL.
- `NANOBOM_ORGANIZATION`: overrides the organization slug.
- `NANOBOM_FAIL_ON`: optional finding severity threshold (`exploited`, `high`, etc.) supported by
  [nanobom-action](https://github.com/AlixANNERAUD/nanobom-action) to fail the job; defaults to empty
  (tracking only). Callers can also supply the `fail-on` input.

Product repositories add a caller workflow such as `.github/workflows/nanobom.yml`:

```yaml
name: Nanobom
on:
  push:
    branches: [main]
  schedule:
    - cron: "<pick per repo>"
  workflow_dispatch:
permissions:
  contents: read
jobs:
  inventory:
    uses: xila-project/workspace/.github/workflows/nanobom.yml@<full workspace main SHA>
    secrets:
      NANOBOM_TOKEN: ${{ secrets.NANOBOM_TOKEN }}
```

Callers must pin the reusable workflow to a full commit SHA on workspace `main` and must
never trigger it on `pull_request` (forks cannot access secrets, and source inventories describe
accepted branch commits).

Repositories without dependency lockfiles (`registry`, `.github`, and the `workspace` orchestrator
itself) do not need to call the workflow. The source inventory captures dependencies visible to
the SBOM generator (such as `Cargo.lock` or `package-lock.json`). It is not a built
firmware/container SBOM or a complete inventory of manually vendored C libraries and downloaded
assets; product repositories remain responsible for artifact-specific SBOMs.

## Ownership

The workspace owns orchestration, shared CI tooling and integration checks.
Platform firmware, filesystem images, Wasm demos, package content and app
sources remain owned by their individual repositories. This repository does
not build or publish a Docker development image.

## Shared package bootstrap dependency

The integration task delegates native Linux package installation to the pinned
Platforms submodule (`mise -E ci run ci:packages-host`). The native package
list remains owned exclusively by Platforms. This workspace revision is paired
with Platforms' proposed mise bootstrap migration (platforms PR #37). Do not
merge this workspace PR while its `repositories/platforms` gitlink points to
an unmerged PR commit; after Platforms #37 merges, repin that gitlink to the
final `platforms/main` SHA and rerun the workspace integration gate.

## Preparing a Xila release candidate

Open reviewable pull requests for the shared version and changelog changes.
Once the selected commits are on their respective `main` branches, open a
workspace pull request for the matching gitlinks. Keep the exact revisions in
the Cargo lockfiles. The first release already has version `0.1.0`.

After the workspace pull request merges, run **Xila release** from
workspace `main` with the proposed `vX.Y.Z` tag and the preceding Xila tag.
Leave the preceding tag empty for the first release. The workflow checks
versions and lockfiles, runs integration checks and assembles downloads from
successful Core and Platforms CI runs for the pinned commits. For each
released board, the downloads include the CycloneDX component inventory
(`BOARD.cdx.json`) and the license texts (`BOARD.licenses.txt`). The assembly
fails if an inventory does not describe the board images beside it. It uploads
one Actions artifact containing the downloads, checksums, revisions and notes. If
cross-repository Actions artifact access requires a separate token, configure
`XILA_ARTIFACTS_READ_TOKEN` with read access to Actions in Core and Platforms.

Download the candidate promptly, while the underlying CI artifacts are still
available. The workflow defaults to candidate validation. Select **Publish**
to publish after validation. Configure `XILA_RELEASE_TOKEN` in the
`xila-release` environment with Contents write access to workspace, Core,
Platforms and Tools. Protect that environment with a required reviewer and
restrict its deployment branches to `main`. The release job uploads and
verifies every asset on a Platforms draft before creating tags. It then
publishes the draft and includes
GitHub-generated notes for all four repositories. If tagging is interrupted,
rerun the failed publish job so the same candidate can be verified
before it finishes.

## Design decisions

The design decisions that concern several Xila repositories are recorded in
[`documentation/decisions/`](documentation/decisions/). Read that folder before you
change a design that a record covers.

- [0001. Repository ownership and dependency direction](documentation/decisions/0001-repository-ownership-and-dependency-direction.md)
- [0002. Package trust model with two keys](documentation/decisions/0002-package-trust-model-two-keys.md)
- [0003. Application release and registry flow](documentation/decisions/0003-application-release-and-registry-flow.md)
- [0004. Command line direction](documentation/decisions/0004-command-line-direction.md)
- [0005. 256 KB RAM target](documentation/decisions/0005-256-kb-ram-target.md)
- [0006. Break freely before the first release](documentation/decisions/0006-break-freely-before-the-first-release.md)
- [0007. Rust 1.97 everywhere](documentation/decisions/0007-rust-1-97-everywhere.md)
- [0008. Native versus Wasm trust model](documentation/decisions/0008-native-vs-wasm-trust-model.md)
- [0009. No version bumps before the first release](documentation/decisions/0009-no-version-bumps-before-the-first-release.md)
- [0010. Xila 0.1 release shape](documentation/decisions/0010-xila-0-1-release-shape.md)
- [0011. D2 diagrams only](documentation/decisions/0011-d2-diagrams-only.md)
- [0012. Naming and writing style rules in every repository](documentation/decisions/0012-naming-and-writing-style-rules.md)
- [0013. Prefer existing maintained crates](documentation/decisions/0013-prefer-existing-maintained-crates.md)
- [0014. Package trust chain with root key and pinned package key](documentation/decisions/0014-package-trust-chain-revision.md)
- [0015. Non-essential features behind Cargo features](documentation/decisions/0015-non-essential-features-behind-cargo-features.md)
- [0016. No shared mise tasks through git includes](documentation/decisions/0016-no-shared-mise-tasks-through-git-includes.md)
- [0017. Optimization objective and priority order](documentation/decisions/0017-optimization-objective-and-priority-order.md)
- [0018. Use the regular toolchain of each language](documentation/decisions/0018-use-the-regular-toolchain-of-each-language.md)
- [0019. Pin the mise version in continuous integration](documentation/decisions/0019-pin-the-mise-version-in-continuous-integration.md)
- [0020. Make cryptographic algorithms replaceable](documentation/decisions/0020-make-cryptographic-algorithms-replaceable.md)
- [0021. RAM and flash memory with the same weight](documentation/decisions/0021-ram-and-flash-memory-same-weight.md)
- [0022. Rust 1.100 everywhere](documentation/decisions/0022-rust-1-100-everywhere.md)
- [0025. Give each group of devices its packages from a fleet source, not from the registry](documentation/decisions/0025-fleet-source-outside-the-registry.md)
<!-- xila:footer:start -->

---

Part of **[Xila](https://www.xila.dev/)** ·
[Repositories](https://github.com/xila-project) ·
[Community](https://matrix.to/#/#xila:anneraud.fr)

Special thanks to [Martin Legand](https://www.behance.net/martinlegand) for generously designing the Xila logo.

<!-- xila:footer:end -->

# Design decisions

This folder holds the decision records of the Xila workspace. Each record is one Markdown file named `NNNN-short-title.md`. The four digits number the records in date order inside this repository. A decision that concerns several Xila repositories lives here; a decision that concerns one repository lives in that repository's own `documentation/decisions/` folder. Each record states the status, the date, the source, the crates it concerns and a review trigger. The source is Recorded with links, or Inferred when no recorded decision exists. The record then gives the context, the decision, the impact on the design priorities, the rejected alternatives, the consequences and the references. The design priorities are RAM and flash memory with the same weight, then CPU time, security and stability, and maintainability (record 0021). Never rewrite an accepted record. A change of decision is a new record. The new record supersedes the old one. The old record gets the status "Superseded by NNNN". Write records in ASD-STE100 Simplified Technical English. One idea per sentence. Short active sentences. Present tense. The same term for the same concept. No em or en dashes. Record only real decisions with a reason, not descriptions of how the code works; those belong in READMEs. Read this folder before you change a design that a record covers, and add or supersede a record when you make a design choice.

| Number | Title | Status | Date |
| --- | --- | --- | --- |
| [0001](0001-repository-ownership-and-dependency-direction.md) | Repository ownership and dependency direction | Accepted | 2026-11-02 |
| [0002](0002-package-trust-model-two-keys.md) | Package trust model with two keys | Superseded by 0014 | 2026-11-02 |
| [0003](0003-application-release-and-registry-flow.md) | Application release and registry flow | Accepted | 2026-11-02 |
| [0004](0004-command-line-direction.md) | Command line direction | Accepted | 2026-11-21 |
| [0005](0005-256-kb-ram-target.md) | 256 KB RAM target | Accepted | 2026-11-13 |
| [0006](0006-break-freely-before-the-first-release.md) | Break freely before the first release | Accepted | 2026-11-19 |
| [0007](0007-rust-1-97-everywhere.md) | Rust 1.97 everywhere | Superseded by 0022 | 2026-11-19 |
| [0008](0008-native-vs-wasm-trust-model.md) | Native versus Wasm trust model | Accepted | 2026-11-19 |
| [0009](0009-no-version-bumps-before-the-first-release.md) | No version bumps before the first release | Accepted | 2026-11-19 |
| [0010](0010-xila-0-1-release-shape.md) | Xila 0.1 release shape | Accepted | 2026-11-21 |
| [0011](0011-d2-diagrams-only.md) | D2 diagrams only | Accepted | 2026-11-24 |
| [0012](0012-naming-and-writing-style-rules.md) | Naming and writing style rules in every repository | Accepted | 2026-11-24 |
| [0013](0013-prefer-existing-maintained-crates.md) | Prefer existing maintained crates | Accepted | 2026-11-25 |
| [0014](0014-package-trust-chain-revision.md) | Package trust chain with root key and pinned package key | Superseded by 0024 | 2026-11-28 |
| [0015](0015-non-essential-features-behind-cargo-features.md) | Non-essential features behind Cargo features | Accepted | 2026-11-28 |
| [0016](0016-no-shared-mise-tasks-through-git-includes.md) | No shared mise tasks through git includes | Rejected | 2026-11-28 |
| [0017](0017-optimization-objective-and-priority-order.md) | Optimization objective and priority order | Superseded by 0021 | 2026-11-29 |
| [0018](0018-use-the-regular-toolchain-of-each-language.md) | Use the regular toolchain of each language | Accepted | 2026-11-29 |
| [0019](0019-pin-the-mise-version-in-continuous-integration.md) | Pin the mise version in continuous integration | Accepted | 2026-12-06 |
| [0020](0020-make-cryptographic-algorithms-replaceable.md) | Make cryptographic algorithms replaceable | Accepted | 2026-12-08 |
| [0021](0021-ram-and-flash-memory-same-weight.md) | RAM and flash memory with the same weight | Accepted, supersedes 0017 | 2026-12-08 |
| [0022](0022-rust-1-100-everywhere.md) | Rust 1.100 everywhere | Accepted, supersedes 0007 | 2026-12-10 |
| [0024](0024-package-trust-chain-with-root-versions.md) | Package trust chain with followed root versions and an enforced index expiry | Accepted, supersedes 0014 | 2026-12-22 |

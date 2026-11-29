# 0004. Command line direction

- Status: Accepted
- Date: 2026-11-02
- Source: Recorded (https://github.com/xila-project/tools/pull/1, https://github.com/xila-project/tools/blob/main/AGENTS.md, https://github.com/xila-project/applications/issues/18)
- Crates: all
- Review trigger: a new packaging feature appears outside `package_manager`

## Context

Xila has several command lines: `xila-package` in `package_manager`, the `xila` developer command line in `tools`, and the on-device `package` executable in `applications`. Without a rule, packaging features could be duplicated in several command lines.

## Decision

The `package_manager` builder logic becomes a library first. `xila-package` stays a standalone tool on top of it. The developer `xila` command line lives in `tools`; its `package` subcommand embeds `xila-package`. A single umbrella `xila` command line is a later goal; it lives in `platforms`, the only repository allowed to depend on everything. The on-device `package` install executable stays in `applications`.

## Impact on the design priorities

- RAM: not measured. Host and device command lines are separate.
- Flash memory: not measured.
- CPU time: not measured.
- Security and stability: one implementation of each packaging feature avoids divergent signing or verification behaviour.
- Maintainability: each command line stays thin. The logic has one owner in `package_manager`.

## Alternatives that were rejected

- Duplicating the packaging features in each command line: rejected because signing and verification would drift apart.
- Putting the umbrella command line in `package_manager`: rejected because `package_manager` is a leaf.

## Consequences

- New packaging features are exposed in `package_manager` first, then wired into the command lines.
- The umbrella command line in `platforms` remains future work.

## References

- [feat: add the xila command line with image and package subcommands](https://github.com/xila-project/tools/pull/1).
- [tools AGENTS.md (section "Dependency direction")](https://github.com/xila-project/tools/blob/main/AGENTS.md).
- [Add an optional native pkg CLI for local and repository package operations](https://github.com/xila-project/applications/issues/18).

# 0012. Naming and writing style rules in every repository

- Status: Accepted
- Date: 2026-11-24
- Source: Recorded (https://github.com/xila-project/website/issues/120, https://github.com/xila-project/website/issues/121, https://github.com/xila-project/workspace/issues/25)
- Crates: all
- Review trigger: a new public name, path or document needs an abbreviation

## Context

Names, paths and documents must stay readable and consistent across the repositories. Abbreviations such as `docs` for `documentation` or `config` for `configuration` hide meaning and collide (a `docs/` folder also conflicts with generated rustdoc output). Em dashes and en dashes break some terminals and search. The style pass of 2026-11-24 applied the rules to every page (website#121) and workspace#25 lists the naming sweep for the 0.1 release.

## Decision

In every Xila repository: spell words out in names, paths, identifiers and messages (`documentation`, `configuration`, `device`; new folders use `documentation/decisions/`, never `docs/`). Use ASD-STE100 Simplified Technical English. It applies to documentation, commit messages and pull request descriptions. One idea per sentence. Short active sentences. Present tense. The same term for the same concept. Use no em dash or en dash; use a hyphen or a comma. Keep a short form only when an external API or an established acronym imposes it (API, URL, CI).

## Impact on the design priorities

- RAM: no cost.
- Flash memory: no cost.
- CPU time: no cost.
- Security and stability: consistent messages are easier to grep and to audit in logs.
- Maintainability: this is the main gain. One spelling per concept avoids drift between repositories.

## Alternatives that were rejected

- Allowing common abbreviations (`docs`, `config`, `dev`): rejected because they hide meaning and collide with generated output and tool names.

## Consequences

- New names and paths follow the spelled-out rule. Existing `docs/` folders are not moved or renamed by this rule; a separate task does that later.
- Check every changed file for em and en dashes before you commit.

## References

- [docs(agents): adopt the simplified technical writing style for pages](https://github.com/xila-project/website/issues/120).
- [Apply the simplified technical writing style to every page](https://github.com/xila-project/website/issues/121).
- [docs: apply the simplified technical writing style to tutorials, how-to, docs and about](https://github.com/xila-project/website/pull/123).
- [Final optimisation and refactoring pass before v0.1.0 (plan)](https://github.com/xila-project/workspace/issues/25).
- [website AGENTS.md (section "Writing style")](https://github.com/xila-project/website/blob/main/AGENTS.md).

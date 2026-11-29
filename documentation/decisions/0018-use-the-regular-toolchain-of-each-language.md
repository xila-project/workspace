# 0018. Use the regular toolchain of each language

- Status: Accepted
- Date: 2026-11-29
- Source: Recorded (maintainer decision of 2026-11-29, https://github.com/xila-project/tools/issues/21)
- Crates: all
- Review trigger: Xila must build or package a project in a language whose regular toolchain cannot be driven from a host command line

## Context

Xila applications are written in Rust and C. Developers build them with the regular tools of each language: Cargo for Rust, make or CMake for C. The design of a one-command package build (tools#21) asked whether Xila should replace these tools with its own build system or read build inputs only from the compiled artifact.

## Decision

Xila uses the regular toolchain of each language. Cargo builds Rust projects. make or CMake builds C projects. Xila host tools may run these tools as subprocesses, for example to build a project before packaging it. They never replace them with a Xila build system. This rule applies to every language Xila supports. The sources of a project stay the source of truth for what is built; package metadata lives in a text file beside the sources, not in the compiled artifact.

## Impact on the design priorities

- RAM: no device impact. The rule concerns host build tools.
- Flash memory: no impact.
- CPU time: no impact.
- Security and stability: one build path per language keeps builds reproducible and auditable. Xila adds no second build engine to trust or verify.
- Maintainability: developers use the tools and the documentation of their language. Xila host tools stay thin wrappers that call the regular toolchain.

## Alternatives that were rejected

- A Xila-owned build system that compiles every language: rejected because it duplicates Cargo, make and CMake, drifts from them, and adds a large host code base to maintain.
- Reading build inputs only from the compiled artifact, for example from a WebAssembly custom section: rejected for the build step because the artifact must be built before it can be read. The metadata location is still evaluated in tools#21.

## Consequences

- Host features that need a built artifact, such as the one-command package build of tools#21, invoke Cargo, make or CMake and then read the declared output path.
- Templates and documentation tell developers to build with the regular toolchain of their language.

## References

- [Build and bundle a package with one command from Cargo or C](https://github.com/xila-project/tools/issues/21).
- [wasm_application_template](https://github.com/xila-project/wasm_application_template): Cargo, `cargo build --release --target wasm32-wasip1`.
- [native_c_application_template](https://github.com/xila-project/native_c_application_template): CMake.
- [native_rust_application_template](https://github.com/xila-project/native_rust_application_template): Cargo with a native target.

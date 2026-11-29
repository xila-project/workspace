# 0008. Native versus Wasm trust model

- Status: Accepted
- Date: 2026-11-19
- Source: Inferred
- Crates: all
- Review trigger: a target with an MPU joins the board set, or a native API must resist deliberate misuse

## Context

No recorded decision was found. This record is inferred from the code and the history; it states the probable reasons, not a recorded decision. Xila runs native code and Wasm guests on the same device. Native code on MCUs without an MPU already has full access to memory. The evidence is the graphics-lock design (core#673, core#674). It accepts a returned lock guard that could leak through `Box::leak`. Native applications are trusted. The Wasm host keeps all validation (applications#30, applications#176).

## Decision

Native applications are assumed trusted. Only Wasm applications are untrusted. Isolation and validation belong at the Wasm host boundary: guest object IDs, per-VM tables, WASI confinement. For native-facing Rust APIs, prefer the simplest ergonomic design. A returned guard is fine where a closure-scoped API would exist only to block pathological safe-code misuse. Still avoid accidental unsoundness that ordinary code could hit. Document the remaining "do not leak this" rules instead of encoding them in types.

## Impact on the design priorities

- RAM: no cost. The model avoids extra wrapper types and state.
- Flash memory: no cost. Simpler APIs compile to less code. Not measured.
- CPU time: no runtime checks on the native path. Not measured.
- Security and stability: the Wasm boundary still validates every guest access. Native misuse is out of scope because such code already has full hardware access.
- Maintainability: simpler native APIs. The confinement rules live in one place, the Wasm host.

## Alternatives that were rejected

- Guarding every native API against deliberate misuse: rejected because it adds complexity for a threat that does not exist on an MPU-less MCU.

## Consequences

- The graphics lock design uses a returned guard, accepted under this model.
- The Wasm host keeps all validation: object tables, memory bounds, WASI path confinement.

## References

- [graphics: create_window is safe but needs the graphics lock](https://github.com/xila-project/core/issues/673).
- [graphics: make the graphics lock a type, not a convention, for window access](https://github.com/xila-project/core/issues/674).
- [Enforce authenticated WASM executable integrity at load time](https://github.com/xila-project/applications/issues/30).
- [wasm: support descriptor readiness subscriptions in poll_oneoff](https://github.com/xila-project/applications/issues/176).

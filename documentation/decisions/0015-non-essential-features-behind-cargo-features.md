# 0015. Non-essential features behind Cargo features

- Status: Accepted
- Date: 2026-11-28
- Source: Recorded (https://github.com/xila-project/workspace/issues/32)
- Crates: all
- Review trigger: the default build does not fit the smallest board (Nano 33 BLE, platforms#252)

## Context

Small boards such as the Arduino Nano 33 BLE have 256 KB of RAM and limited flash. A build that links everything cannot fit. workspace#32 records the maintainer decision of 2026-11-28.

## Decision

Every non-essential feature is behind a Cargo feature, in every Xila repository. A feature that is not needed to boot, log in and run applications is non-essential. Examples: shell line editing, history and completion; Bluetooth; crash reports; audio; neural network backends; Wi-Fi on boards where it is optional; debug transports; extra drivers. Each optional feature has a Cargo feature with a spelled-out name, documented in the crate README. With the feature off, the build must succeed and pay nothing: no code, no static data. Board crates in Platforms choose what they enable; small boards enable only what they need.

## Impact on the design priorities

- RAM: features that are off allocate nothing. Not measured per board.
- Flash memory: this is the main gain. Off features link no code. Measured per board during the 0.1 size pass (workspace#20).
- CPU time: no cost when off.
- Security and stability: fewer linked components reduce the attack surface on small boards.
- Maintainability: one rule instead of per-crate defaults that drift.

## Alternatives that were rejected

- One default build for every board: rejected because it cannot fit the Nano 33 BLE (platforms#200, platforms#252).

## Consequences

- Review must check that every new non-essential feature is gated and that the default build still boots on the smallest board.

## References

- [Gate every non-essential feature behind a Cargo feature](https://github.com/xila-project/workspace/issues/32).
- [WT32-SC01 (classic): Wi-Fi does not fit with the WebAssembly runtime](https://github.com/xila-project/platforms/issues/200).
- [Arduino Nano 33 BLE firmware exceeds flash after Applications repin](https://github.com/xila-project/platforms/issues/252).

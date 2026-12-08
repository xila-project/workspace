# 0021. RAM and flash memory with the same weight

- Status: Accepted, supersedes 0017
- Date: 2026-12-08
- Source: Recorded (https://github.com/xila-project/workspace/issues/52)
- Crates: all
- Review trigger: a supported board where one of the two resources is always the limit

## Context

Record 0017 ranked RAM first and flash memory second. The RAM-first rule then rejected changes that save more flash bytes than the RAM bytes they cost. core#1163 is one example: a change that removes duplicated code and allocates a little RAM at run time loses to the RAM rule, even when it saves far more flash memory than it costs in RAM. The supported boards are short of both resources. The classic WT32-SC01 image fills most of its 3,276,800-byte flash partition. The Nano 33 BLE has 256 KiB of RAM. The maintainer decided on 2026-12-08 that RAM and flash memory have the same weight.

## Decision

The objective stays the same: give the most features. The constraints, most important first, are:

1. RAM and flash memory, with the same weight. Xila must run on devices with as little as 256 KB of RAM, and the firmware must fit the flash memory of each supported board.
2. CPU time, a little less important than RAM and flash memory.
3. Security and stability, a little less important than CPU time.
4. Maintainability: a small code base, a consistent style and a clear structure.

When two constraints conflict, the higher one wins. When a change trades RAM for flash memory or flash memory for RAM, compare the measured bytes: the change is acceptable when the total decreases, unless a supported board then has too little of the resource that grows. A refactor that removes code but adds RAM or flash memory needs a measured reason before merge. Do not remove a security or stability check to save lines. Measure RAM and flash memory on a 32-bit target when a change adds shared, generic or async code.

## Impact on the design priorities

- RAM and flash memory: the same weight, the two highest constraints. A change that adds shared, generic or async code reports its RAM cost and its flash cost, measured on a 32-bit target.
- CPU time: a little less important than RAM and flash memory.
- Security and stability: a little less important than CPU time. Checks are never traded for fewer lines.
- Maintainability: the smallest criterion: the smallest code base and a consistent style. Measurements are required when a change touches RAM or flash memory.

## Alternatives that were rejected

- Keeping RAM first (record 0017): rejected because it rejects changes that save more flash bytes than the RAM bytes they cost (core#1163).
- Ranking flash memory first: rejected because the 256 KB RAM target stays a hard limit.

## Consequences

- Every record in `documentation/decisions/` reports its impact in this order.
- Reviewers compare the measured bytes when a change trades RAM for flash memory or the reverse, and they reject the change when the total grows or when a supported board then has too little of the resource that grows.

## References

- [RAM and flash memory have the same weight in the design priorities](https://github.com/xila-project/workspace/issues/52).
- [Async functions are compiled once for each calling crate (55 KB on the WT32-SC01)](https://github.com/xila-project/core/issues/1163).

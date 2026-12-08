# 0017. Optimization objective and priority order

- Status: Superseded by 0021
- Date: 2026-11-29
- Source: Recorded (https://github.com/xila-project/platforms/pull/273, https://github.com/xila-project/workspace/issues/20, https://github.com/xila-project/workspace/issues/25)
- Crates: all
- Review trigger: a change trades one priority for another without a measurement on a 32-bit target

## Context

Xila is an optimization problem. Changes trade features against memory, CPU, security and code size. Without a written order, every review argues the trade-off from scratch. The ordered constraints are also stated in platforms#273 for the AGENTS.md files.

## Decision

The objective is to maximize the number of features. The loss is the opposite of the feature count. The constraints, most important first, are c1 to c5. c1 is RAM. c2 is flash memory, a little less than RAM. c3 is CPU time, a little less than flash. c4 is security and stability, a little less than CPU. c5 is maintainability, the least important. It means the smallest code base and a consistent style.

When a change trades one criterion for another, the higher one wins. A refactor that removes lines (c5) but adds flash or RAM (c2, c1) needs a fix before merge. Or it needs a measured justification. Measure RAM and flash on the 32-bit targets for any shared or generic code. Reject tooling or structure changes that add runtime cost. Security and stability rank above code size, so checks are never traded for fewer lines.

## Impact on the design priorities

- RAM: c1, the highest constraint. Every change reports its RAM cost on 32-bit targets first.
- Flash memory: c2, a little less than RAM. Every change reports its flash cost second.
- CPU time: c3, a little less than flash.
- Security and stability: c4, a little less than CPU. Checks are never traded for fewer lines.
- Maintainability: c5, the smallest criterion: the smallest code base and a consistent style. Measurements are required when a change touches c1 to c3.

## Alternatives that were rejected

- Treating all criteria as equal: rejected because trade-offs then depend on who reviews the change.
- Putting maintainability first: rejected because code size must never cost RAM, flash or security.

## Consequences

- Every record in `documentation/decisions/` reports its impact in this order.
- Reviewers can challenge a change by naming the higher-priority criterion it violates.

## References

- [docs(agents): state the design priorities](https://github.com/xila-project/platforms/pull/273).
- [Memory and size optimisation pass before 0.1](https://github.com/xila-project/workspace/issues/20).
- [Final optimisation and refactoring pass before v0.1.0 (plan)](https://github.com/xila-project/workspace/issues/25).

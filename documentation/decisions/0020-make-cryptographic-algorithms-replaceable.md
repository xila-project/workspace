# 0020. Make cryptographic algorithms replaceable

- Status: Accepted
- Date: 2026-12-08
- Source: Recorded ([workspace #54](https://github.com/xila-project/workspace/issues/54))
- Crates: all
- Review trigger: An algorithm is broken or scheduled for deprecation. NIST IR 8547 schedules deprecation of quantum-vulnerable public-key cryptography after 2030 and disallowance under NIST standards after 2035.

## Context

A fixed algorithm can tie together the format, the caller, the verifier and the firmware trust anchor. Replacing it then requires changes throughout the system. The package trust chain and the account password format have separate migration plans. This record defines the rule for every Xila repository.

## Decision

Every stored or transmitted cryptographic value identifies its algorithm. Use an identifier, a suite byte or a prefix in the value or its enclosing format. A suite identifies the algorithms and parameters used together. For a standard protocol, use the identifiers in that protocol. Transient random bytes have no framing. When an operation stores or transmits them as part of a cryptographic value, use that value's format.

A verifier accepts only algorithms and parameters that an authenticated policy allows for the operation or trust role. Firmware can install the initial policy. Authenticate policy updates through the existing trust chain. An incoming identifier describes how to interpret the value. It cannot grant permission to use an algorithm. Reject unknown or disallowed algorithms. A standard protocol can negotiate among locally allowed choices when it authenticates the negotiation.

Give each algorithm one implementation boundary. Give callers one project-owned interface per operation, such as hash, sign, verify, derive or random. Keep cryptographic dependencies and their types inside the implementation modules. The selected algorithm supplies key, digest and signature lengths and encoding bounds. Callers use those bounds for reads, allocation and validation. Put optional algorithms behind Cargo features.

Add the replacement beside the old algorithm with policy for the overlap. Provision the new trust anchor or an authenticated successor before removing the old one. Migrate stored values, producers and verifiers. Remove the retired algorithm after migration.

## Impact on the design priorities

- RAM: Bound buffers by the policy and encoding. Measure peak RAM on a supported 32-bit target during migration.
- Flash memory: An overlap can include two implementations. Select the required algorithms for each board and measure the release build.
- CPU time: Measure the replacement on its target boards. Check verification and derivation costs before enabling it.
- Security and stability: Authenticated policy prevents a value from authorizing a weaker algorithm. A staged transition gives devices time to receive new pins and formats.
- Maintainability: Shared operation interfaces keep algorithm dependencies and length changes in the implementation modules.

## Alternatives that were rejected

- Fix the algorithm and bump the whole format for each replacement. Every reader and writer must change together. A format bump alone cannot move a trust anchor pinned in firmware.
- Let incoming data negotiate its own policy. A sender can force a downgrade if its requested algorithm expands the allowed set.

## Consequences

- Record the allowed suites, the migration order and the retirement condition for each affected trust role.
- Where a vendor protocol or boot ROM fixes the algorithm, record the constraint and the component that must change. Use algorithm identifiers in Xila-controlled formats around that boundary.
- Workspace #54 tracks the source inventory and the gaps. Repository owners implement the migrations.

## References

- [Workspace #54](https://github.com/xila-project/workspace/issues/54).
- [Package trust chain with root key and pinned package key](0014-package-trust-chain-revision.md).
- [Package signature suite design](https://github.com/xila-project/package_manager/issues/123).
- [Core password derivation change](https://github.com/xila-project/core/pull/1166).
- [NIST IR 8547, sections 4 and 4.1](https://doi.org/10.6028/NIST.IR.8547).

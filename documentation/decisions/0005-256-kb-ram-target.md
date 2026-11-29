# 0005. 256 KB RAM target

- Status: Accepted
- Date: 2026-11-13
- Source: Inferred
- Crates: all
- Review trigger: a target with less than 256 KB RAM

## Context

No recorded decision was found. This record is inferred from the code and the history; it states the probable reasons, not a recorded decision. Xila runs on devices with as little as 256 KB of RAM, for example the nRF52840 class. The evidence is core#622 (commit 1d80eca7, 2026-11-13). That pull request made the LVGL memory pool optional instead of a fixed 128 KiB pool. That pool alone would have taken half of the RAM. core#334, core#689 and workspace#20 also name 256 KiB targets.

## Decision

The 256 KB RAM budget is a hard target for every default in every Xila repository. No large fixed reservations by default (pools, static buffers); make them opt-in and per board. Report per-object and per-instance costs on 32-bit targets, not just on x86_64 hosts. Prefer reducing the allocation count and size over swapping allocators. TLSF was measured worse than the first-fit `linked_list_allocator` for footprint and fragmentation: no per-block header, 8-byte granularity, 24-byte control struct. Wasm guests: 64 KiB pages dominate; keep the initial memory small.

## Impact on the design priorities

- RAM: this record sets the budget. LVGL allocates from Xila's shared heap, not from a fixed LVGL pool. Not measured per board.
- Flash memory: smaller buffers also reduce flash for static data. Not measured.
- CPU time: not measured.
- Security and stability: fewer large reservations reduce the risk of allocation failure at runtime.
- Maintainability: one written budget makes trade-offs explicit instead of implicit per driver.

## Alternatives that were rejected

- A fixed 128 KiB LVGL memory pool: rejected because it alone would consume half of the 256 KB budget (core#622).
- Swapping the allocator to TLSF: rejected after measurement. It was worse on footprint and fragmentation.

## Consequences

- Every new default buffer, pool or table must state its 32-bit cost or be opt-in.
- Measurements on 32-bit targets are required for shared or generic code.

## References

- [perf(graphics): optional LVGL memory pool and a bounded window event queue](https://github.com/xila-project/core/pull/622).
- [Runtime-loadable native executables, versioned ABI, SDK and optional dynamic linking](https://github.com/xila-project/core/issues/334).
- [native executables: execute in place from flash](https://github.com/xila-project/core/issues/689).
- [Memory and size optimisation pass before 0.1](https://github.com/xila-project/workspace/issues/20).

# 0005. 256 KB RAM target

- Status: Accepted
- Date: 2026-11-13
- Source: Recorded (https://github.com/xila-project/core/pull/622, https://github.com/xila-project/workspace/issues/20, https://github.com/xila-project/core/issues/334)
- Crates: all
- Review trigger: a target with less than 256 KB RAM

## Context

Xila runs on devices with as little as 256 KB of RAM, for example the nRF52840 class. The decision is recorded in core#622 (commit 1d80eca7, merged 2026-11-13): LVGL uses Xila's system allocator by default on every target, and its own TLSF allocator over one fixed pool becomes an opt-in for boards that can dedicate a memory region to the user interface. The pool was previously a fixed reservation; that pool alone would have taken half of the RAM. core#334 requires the native executable memory overhead to be measured on a 256 KiB RAM microcontroller before its milestones close. core#689 and workspace#20 also name 256 KiB targets. workspace#20 defines the measured target set: the Arduino Nano 33 BLE (nRF52840, 256 KiB of RAM, 1 MiB of flash), the ESP32-S3, the ESP32-C6, native Linux and the browser.

## Decision

The 256 KB RAM budget is a hard target for every default in every Xila repository. No large fixed reservations by default (pools, static buffers); make them opt-in and per board. Report per-object and per-instance costs on 32-bit targets, not just on x86_64 hosts. Prefer reducing the allocation count and size over swapping allocators. TLSF was measured worse than the first-fit `linked_list_allocator` for footprint and fragmentation: no per-block header, 8-byte granularity, 24-byte control struct. Wasm guests: 64 KiB pages dominate; keep the initial memory small.

## Impact on the design priorities

- RAM: this record sets the budget. LVGL allocates from Xila's shared heap, not from a fixed LVGL pool. Measured on the Arduino Nano 33 BLE (Platforms 94d7b7f, release-embedded, 2026-11-22, workspace#20): the heap runs up to 256 KiB minus the 32 KiB stack, about 222 KiB, and static RAM is 2,016 B of .data plus .bss plus a 256 B crash record. Wasm guests were measured too (workspace#20, applications#157, 2026-11-22): on x86_64 a tiny guest uses about 85 KB while running, probably mostly one 64 KiB linear memory page, and a 256 KiB guest peaks at about 540 KB of heap while loading. applications#185 (2026-11-23) cut six of the seven bundled guests from 17 initial 64 KiB pages to 2 and Digits from 18 to 3, saving 960 KiB (15 pages) of initial linear memory per guest.
- Flash memory: smaller buffers also reduce flash for static data. Measured on the same Nano 33 BLE build: 404,116 B of the 448 KiB application region (88 percent), with .text 340,328 B, .rodata 63,260 B and .data 528 B (workspace#20, 2026-11-22).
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
- [Reduce the memory footprint and heap fragmentation of LVGL and the Wasm graphics interface](https://github.com/xila-project/core/issues/617).
- [Memory and size optimisation pass before 0.1](https://github.com/xila-project/workspace/issues/20).
- [Wasm guest initial memory and stack reduction](https://github.com/xila-project/applications/pull/185).
- [Wasm load and run memory measurements](https://github.com/xila-project/applications/pull/157).
- [Runtime-loadable native executables, versioned ABI, SDK and optional dynamic linking](https://github.com/xila-project/core/issues/334).
- [native executables: execute in place from flash](https://github.com/xila-project/core/issues/689).

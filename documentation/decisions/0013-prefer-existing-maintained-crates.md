# 0013. Prefer existing maintained crates

- Status: Accepted
- Date: 2026-11-25
- Source: Recorded (https://github.com/xila-project/core/pull/877, https://github.com/xila-project/core/issues/319, https://github.com/xila-project/core/issues/538, https://github.com/xila-project/core/issues/406)
- Crates: all
- Review trigger: no maintained crate fits a protocol or format, with the measurements that prove it

## Context

Each choice is recorded in a public issue. The SNTP client runs on the `sntpc` crate 0.11 and does not reimplement the protocol (core#877, merged 2026-11-25); core#882 tracks the NTP Pool vendor zone for its default server. HTTP response heads parse with `httparse` over one fixed per-connection buffer; a push parser of 300 to 400 lines was rejected because no maintained `no_std` crate provides it (core#319). Bluetooth LE uses the TrouBLE stack (core#406) instead of a hand-written host. The time zone library is Jiff: measured jiff, chrono-tz and time-tz probes showed that filtered chrono was the smallest but its tables stop recurring transitions at 2100, so Jiff was selected with that size trade-off (core#538). Xila twice wrote its own protocol code and then replaced it. That cost a review and a rework round each time.

## Decision

Before writing an implementation, search crates.io. The scope is a protocol, stack, parser or data format (SNTP, USB, Bluetooth, time zone, HTTP and similar). The crate must fit Xila: `no_std`, no or small allocation, async-friendly, MIT or Apache licence, recent releases, real download counts. Build on the chosen crate and name it in the brief, with the traits Xila must implement. Xila writes only the adapter to its own abstractions (VFS devices, network sockets, time manager) and the policy around it. When no crate fits, say so. Give the reason and the measurements. An example is the POSIX time zone library after the jiff and chrono-tz size measurements in core#538.

## Impact on the design priorities

- RAM: reused crates are usually measured by their community. Xila still measures the adapter on 32-bit targets. Not measured here.
- Flash memory: the SNTP replacement removed about 700 lines of hand-written client code. Not measured in flash. The selected time zone library was measured before the choice: 18,300 bytes of Cortex-M code and read-only data for UTC plus Paris, 29,088 bytes for the bundled six zones, 1,963 bytes for UTC only (core#538).
- CPU time: not measured.
- Security and stability: maintained crates get upstream fixes. This is a stability gain over hand-written parsers of untrusted data.
- Maintainability: this is the main gain. Less protocol code to own and review.

## Alternatives that were rejected

- Writing every protocol in Xila: rejected twice in review (HID, SNTP). Each rework costs a review round and delays the feature.

## Consequences

- Every implementation brief for a protocol or format must include the crates.io check. It must name the chosen crate, or the reason why Xila writes its own.

## References

- [feat(network): add an SNTP client that sets UTC from the network](https://github.com/xila-project/core/pull/877).
- [time: request an NTP Pool vendor zone and use it as the SNTP default](https://github.com/xila-project/core/issues/882).
- [Add generic Bluetooth LE subsystem with VFS control API and native mock](https://github.com/xila-project/core/issues/406).
- [Parse HTTP response heads with httparse and a fixed per-connection buffer](https://github.com/xila-project/core/issues/319).
- [feat(timezone): add optional IANA civil time and DST conversion](https://github.com/xila-project/core/issues/538).

# 0013. Prefer existing maintained crates

- Status: Accepted
- Date: 2026-11-25
- Source: Inferred
- Crates: all
- Review trigger: no maintained crate fits a protocol or format, with the measurements that prove it

## Context

No recorded decision was found. This record is inferred from the code and the history; it states the probable reasons, not a recorded decision. Xila twice wrote its own protocol code and then replaced it. A hand-written SNTP client was replaced by `sntpc` 0.11 after the pull request was already open (core#882). That cost a review and a rework round. Bluetooth LE uses TrouBLE (core#406) instead of a hand-written host. HTTP heads use `httparse` (core#319).

## Decision

Before writing an implementation, search crates.io. The scope is a protocol, stack, parser or data format (SNTP, USB, Bluetooth, time zone, HTTP and similar). The crate must fit Xila: `no_std`, no or small allocation, async-friendly, MIT or Apache licence, recent releases, real download counts. Build on the chosen crate and name it in the brief, with the traits Xila must implement. Xila writes only the adapter to its own abstractions (VFS devices, network sockets, time manager) and the policy around it. When no crate fits, say so. Give the reason and the measurements. An example is the POSIX time zone library after the jiff and chrono-tz size measurements in core#538.

## Impact on the design priorities

- RAM: reused crates are usually measured by their community. Xila still measures the adapter on 32-bit targets. Not measured here.
- Flash memory: the SNTP replacement removed about 700 lines of hand-written client code. Not measured in flash.
- CPU time: not measured.
- Security and stability: maintained crates get upstream fixes. This is a stability gain over hand-written parsers of untrusted data.
- Maintainability: this is the main gain. Less protocol code to own and review.

## Alternatives that were rejected

- Writing every protocol in Xila: rejected twice in review (HID, SNTP). Each rework costs a review round and delays the feature.

## Consequences

- Every implementation brief for a protocol or format must include the crates.io check. It must name the chosen crate, or the reason why Xila writes its own.

## References

- [time: request an NTP Pool vendor zone and use it as the SNTP default](https://github.com/xila-project/core/issues/882).
- [Add generic Bluetooth LE subsystem with VFS control API and native mock](https://github.com/xila-project/core/issues/406).
- [Parse HTTP response heads with httparse and a fixed per-connection buffer](https://github.com/xila-project/core/issues/319).
- [feat(timezone): add optional IANA civil time and DST conversion](https://github.com/xila-project/core/issues/538).

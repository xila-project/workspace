# 0025. Give each group of devices its packages from a fleet source, not from the registry

- Status: Accepted (maintainer, 2026-12-25)
- Date: 2026-12-24
- Source: Recorded (https://github.com/xila-project/package_manager/issues/204)
- Crates: all
- Review trigger: a customer must know in a given time that a device reads an old list and cannot use reports, a list needs more than 32 packages, a device gets its own key, or a list must select firmware or settings

## Context

The owner of many devices selects the exact packages that each group of devices runs. A device reads this selection at an interval and applies the difference without a person.

An earlier draft put a signed list for each group in the package registry. A registry can be public. Its files would then say which group of devices runs which version. Each new owner would also need a change of the root format and of the index format.

A registry says which packages exist and who signed them (record 0014). The selection for a group of devices is other information, with another owner.

## Terms

- **Fleet**: the devices of one owner that trust the same fleet key.
- **Group**: the devices of a fleet that read the same fleet list.
- **Fleet list**: the signed file that names the exact packages of one group.
- **Fleet key**: the key that signs the fleet lists.
- **Fleet source**: the HTTPS address that serves the fleet lists. Static files are sufficient.

## Decision

- The fleet source is separate from each registry. The formats of `root.json`, `index.json` and the registry entries do not change. The registry has no role and no path for a fleet.
- A device stores the address, the fleet name, the group and the public fleet key when it joins. It has one fleet and one group.
- The fleet key is a trust anchor for the selection only. It never replaces the root key, the repository key or the package key. The device installs a package only from a registry that it already trusts, with all the checks of record 0014.
- A fleet list names the fleet, the group, the generation of the fleet key and a version. Each package has its registry, its identifier, its exact version and the SHA-256 of its archive.
- A list names a registry by its HTTPS address. Each device selects its own local names, and a root key can change. A list never adds a registry to a device.
- The device refuses a list with a lower version than its saved list. It also refuses other bytes with the same version.
- A list has no expiry date. The clock of the device has no effect on the list. Reports to a second address show a device that reads an old list.
- A change of the fleet key uses the rotation record of the package keys, with its own signature domain. The previous key signs it. The version floor belongs to one key and starts again with the new key.
- The owner prepares the first rotation record when the owner creates the key, and keeps it with a spare key in another place. After a loss of the key, the owner publishes this record.
- The signature is at the start of the list file. One request thus gives the list and its signature.
- The path of a list contains the format number. A source can serve two formats during a change.

`package_manager` owns the formats, the limits, the verification and the commands of the owner. Applications owns the device part.

| Stolen or hostile part | Result |
|---|---|
| Fleet source, or its host | It can hide a new list for ever. It can give an old signed list to a device without a saved list. It cannot make a list. |
| Fleet key only | None, because the thief cannot serve a file at the address. Publish the prepared rotation record. |
| Fleet key and fleet source | The thief selects each version that the trusted registries still list, removes packages and can change the fleet key. A visit to each device is then necessary. The thief cannot install a package that no trusted registry lists. |
| Repository key of a registry | The thief can hide an entry. The list pins the SHA-256, so the thief cannot replace an archive of a list. |

## Impact on the design priorities

- RAM: no static RAM. The verification holds one file of at most 4,161 bytes with an Ed25519 key, and one decoded list of about 4 KB (calculated). The saved list is released before the new one is read. The earlier draft needed at most 25,476 bytes for the same step (measured on a 64-bit host, without the signature and the index).
- Flash memory: no change for a device without the feature. The earlier draft added up to 312 bytes to the registry checks of each device. With the feature, the verification needs about 4 KB (estimate from 3,704 bytes for the earlier draft on thumbv7em).
- CPU time: one TLS connection for a check without a change. The earlier draft needed four.
- Security and stability: the owner needs no key of the registry. The earlier draft needed two stolen keys for an attack. This design needs one stolen key and the control of the address.
- Maintainability: one new document, and the existing rotation record, installation transaction and registry checks. The published registries, their continuous integration and their readers do not change.

## Alternatives that were rejected

- Lists in the registry, with a role in `root.json`: rejected. A public registry then shows which group runs what. An owner who uses only public packages would need a complete registry.
- A signed expiry date in each list: rejected for this version. The owner must then use an offline key at each interval. On expiry, the device can only keep its packages, so the date gives no protection to a device that has a saved list.
- A second online key that signs only the freshness: rejected for this version. It adds a key, a document, a request, a schedule and a monitor. It gives nothing if the key is on the host that serves the lists.
- The local name or the root key of a registry in the list: rejected. The local name can be different on each device. The root key changes, and a change by a third party would stop the installations of the fleet.
- A second signing key for each change, or a permanent recovery key on each device: rejected (maintainer, 2026-12-25). A small company must then protect one more key, and the device stores one more key and one more kind of record. One key is sufficient for a fleet. After a theft of the key and of the fleet source, a visit to each device is accepted.
- A server that sends commands: rejected. A server must never make a device install something that the owner did not sign.
- A list that adds a registry to a device: rejected. The fleet key could then add new publishers, and not only select packages.

## Consequences

- Each owner needs an HTTPS address with a certificate that the trust store of the device accepts.
- A person who can read the address can read the versions of a group. The address can be private.
- A registry that serves the archives still sees the network address of a device and its downloads.
- The address of a registry must be the same text in the list and on the device.
- Before the reports exist, the owner cannot see from a distance that a device reads an old list.
- A hosted service can prepare a list without the fleet key. The customer signs it. If the service signs, a person who controls the service controls the packages of the fleet.

## References

- [Record 0014](0014-package-trust-chain-revision.md), the trust chain of a package. It does not change.
- [Record 0020](0020-make-cryptographic-algorithms-replaceable.md), the identification of algorithms.
- [package_manager#204](https://github.com/xila-project/package_manager/issues/204), the complete design.

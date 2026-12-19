# 0023. Firmware updates with two slots, rollback and a signed update manifest

- Status: Proposed
- Date: 2026-12-06
- Source: Recorded (https://github.com/xila-project/core/issues/526, [firmware update specification](../specifications/firmware-update.md))
- Crates: `xila-firmware-update` (Core), the firmware manifest crate (package_manager), `xila-tools`, `xila-firmware-espressif` and the board crates (Platforms)
- Review trigger: a board gets Secure Boot or flash encryption, a board with external flash joins the board set, the firmware of the WT32-SC01 Plus exceeds 80 % of a 6 MiB slot without TLS, or the classic WT32-SC01 firmware with Wi-Fi fits twice in 4 MiB

## Context

A computer flashes the firmware of each board with nanoflash (Platforms record 0039). No board can update itself. Nothing authenticates a firmware image. A wrong firmware image needs a computer for the repair.

Core holds a portable firmware update transaction and the `/devices/system/firmware` device (Core records 0310 and 0332). Platforms holds a simulator backend. No board has a backend, a second firmware slot or a bootloader that reverts a failed update. core#526 tracks the design.

The decision concerns five repositories: the transaction is in Core, the signing and verification logic belongs to package_manager, the command line to `tools`, the layouts, bootloaders and backends to Platforms, and the release files to the workspace. The record is therefore in the workspace, like the package trust chain (record 0014). The [firmware update specification](../specifications/firmware-update.md) holds the formats, the layouts and the procedures. This record holds the choices and their reasons.

The three reference boards differ:

| Board | Flash | Firmware image | Network in the default firmware |
| --- | --- | --- | --- |
| WT32-SC01 Plus (ESP32-S3) | 16 MiB | 3,801,496 bytes; 5,036,152 bytes with TLS | Wi-Fi |
| WT32-SC01 (ESP32 revision v1.0) | 4 MiB | 1,740,783 bytes; 2,959,408 bytes with Wi-Fi | None |
| Arduino Nano 33 BLE (nRF52840) | 1 MiB | 448,432 bytes | None |

## Decision

1. **Two slots where they fit.** The WT32-SC01 Plus gets two firmware slots of 6 MiB and a storage partition of 4,063,232 bytes. The partition table moves to `0x10000`, so that a later Secure Boot bootloader fits without a second layout change. The layout has no `factory` partition.
2. **Host updates elsewhere.** The classic WT32-SC01 and the Nano 33 BLE keep one firmware partition and host updates through nanoflash. Their layouts do not change. Two slots leave 589,824 bytes of storage on the classic board and 64 KiB on the Nano. Their board crates leave the `firmware-update` Cargo feature off.
3. **Existing bootloaders.** Xila does not write a bootloader. The ESP32-S3 uses the ESP-IDF second-stage bootloader and its `otadata` states. Platforms builds it from a pinned ESP-IDF release with `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`. The firmware reads and writes the state with `esp-bootloader-esp-idf`. The Nano keeps the Arduino bootloader. MCUboot is the bootloader for a later Cortex-M board with room for a second slot.
4. **One update file.** An update file is a 192-byte signed update manifest followed by the firmware image of the platform. The manifest has a fixed binary layout: board, partition table SHA-256, Xila version, security version, image size and image SHA-256. The updater sends it to the firmware device after `root.json` and its signature.
5. **A firmware key under the root key.** A dedicated Ed25519 firmware key signs the update manifest. `root.json` lists the firmware keys, and the offline root key signs `root.json`. The device verifies `root.pub`, then the `root.json` that the updater sends, then the firmware key, then the manifest, then the image SHA-256. It takes firmware keys only from a `root.json` signed by the compiled root key. The repository key and the package keys never sign firmware.
6. **Manifest signature on every board.** The device requires the manifest signature also when Secure Boot v2 is enabled. The Secure Boot signature is a second, separate check by the bootloader.
7. **Streaming write.** The backend checks the manifest before the first write. It erases each 4 KiB sector immediately before it writes it. It reads the slot back and compares the SHA-256 before the activation. The update needs one 4,096-byte chunk buffer and no whole-image buffer.
8. **One trial boot, automatic confirmation.** A new firmware image gets one trial boot. A system component confirms it after health checks: storage mounted, every executor healthy for 60 seconds, startup application running. Any reset before the confirmation causes the rollback. The watchdog of core#1088 turns a stalled firmware into a reset. A board with `firmware-update` also enables `watchdog`.
9. **Software security version.** The update manifest has a signed `security_version`. The device refuses a value lower than the one of its running firmware. The eFuse security version of ESP-IDF is deferred.
10. **Storage is never written by an update.** The storage partition and the seeded packages stay. A storage format migration runs only after the confirmation. The firmware does not format the storage partition during a trial boot.
11. **Boot chain by maintainer decision.** Secure Boot v2 and flash encryption on the ESP32-S3 are optional for each board. eFuse writes are irreversible. No automation writes an eFuse or a UICR register. The maintainer decides for each board and does each write by hand, after over-the-air update with rollback works on the board and the procedure passes in the QEMU emulator. The classic WT32-SC01 gets no Secure Boot: its chip revision supports only Secure Boot v1.

## Impact on the design priorities

- RAM: the update path needs a 4,096-byte chunk buffer, a 192-byte manifest, a 158-byte signed message and a SHA-256 state of about 120 bytes (package_manager `verification` README, native build). The transaction owner makes no heap request (Core record 0310, native measurement). The Nano 33 BLE and the classic WT32-SC01 pay nothing: the feature is off. Peak stack of the Ed25519 verification on Xtensa: not measured.
- Flash memory: the WT32-SC01 Plus storage partition decreases from 12,517,376 to 4,063,232 bytes. Each slot holds the image with TLS with 1,255,304 bytes free. The bootloader region grows from 32 KiB to 64 KiB. The code size of the feature and the size of the custom bootloader: not measured. SHA-256 and Ed25519 are already linked for packages.
- CPU time: one Ed25519 verification and two SHA-256 passes over the image for each update. Not measured.
- Security and stability: an update is authenticated before the first write. A failed update returns to the previous firmware without a computer. Without Secure Boot, a person with physical access can still write any firmware. The firmware reports this through the guarantee bits of the firmware device.
- Maintainability: Xila owns no bootloader and no second boot state store. One manifest format serves the device, the host tools and every platform.

## Alternatives that were rejected

- Two slots on the classic WT32-SC01: 589,824 bytes of storage and 1.6 % of free space in each slot for the image without Wi-Fi. The image with Wi-Fi does not fit twice.
- A recovery image on the classic WT32-SC01: over the serial port it repeats the ROM bootloader. With Wi-Fi it costs more than 1 MiB.
- Two slots or a swap bootloader on the Nano 33 BLE: two 448 KiB slots and the bootloader use 960 KiB of 1,024 KiB.
- Slots of 4 MiB on the WT32-SC01 Plus: the image with TLS is 5,036,152 bytes. Slots of 5.5 MiB: only 12.7 % of free space, and the slot size cannot change over the air.
- The bootloader of espflash: its default configuration has no rollback states.
- A bootloader written for Xila: workspace record 0013 prefers maintained projects, and core#526 forbids a production bootloader without review.
- embassy-boot: version 0.7 verifies a signature when the application stages an update, not at boot, and needs a second slot.
- The repository key as firmware signer: it is online in the registry CI.
- A firmware public key compiled in as a second trust anchor: it cannot be revoked without an update that the same key signs.
- The Secure Boot signature as the only signature (advice of core#526): Secure Boot is optional for each board, its signature does not name the board, the layout revision or the security version, and the ROM accepts only RSA-3072.
- A JSON manifest: it needs an allocator and a JSON parser in the update path.
- The SMP protocol of mcumgr on the device: the firmware device already gives a transport-independent interface. SMP stays an option for MCUboot serial recovery.
- Confirmation by the user or by an application: an application must not be able to block or force the rollback.

## Alternative under evaluation

One firmware slot with a copy hook in the ESP-IDF bootloader (2026-12-12, [section 16 of the specification](../specifications/firmware-update.md)). The firmware stores the compressed update file in LittleFS, and a hook of the ESP-IDF bootloader copies it into the firmware partition, with a journal for power loss and a rollback from the previous file. On the WT32-SC01 Plus it keeps 12,517,376 bytes of storage instead of 4,063,232 and adds 1,344 bytes to the bootloader. On the classic WT32-SC01 only delta updates fit. Decision 1 and decision 3 stay proposed until the maintainer chooses between the two designs.

## Consequences

- The move of a WT32-SC01 Plus to the new layout is a host installation that erases the storage partition.
- Platforms builds and pins a second-stage bootloader. ESP-IDF stays outside the firmware (Platforms record 0019).
- `root.json` gets a `firmware_keys` role. The registry root needs a new signature from the offline root key.
- The `firmware_update` README in Core names ESP-IDF application functions that Xila does not link. It must follow this record.
- Release mode of flash encryption removes the host update. A board in that state depends on the update procedure for its whole life.
- Decisions that stay with the maintainer: the slot size, the location of the firmware private key, every eFuse and UICR write, hardware anti-rollback, MCUboot on the Nano 33 BLE. Section 14 of the specification lists them.

## References

- [Firmware update specification](../specifications/firmware-update.md)
- [core#526: design of portable signed firmware updates](https://github.com/xila-project/core/issues/526)
- [core#1088: hardware watchdog that supervises the executors](https://github.com/xila-project/core/issues/1088)
- [package_manager#115: signed firmware update manifest and firmware key role](https://github.com/xila-project/package_manager/issues/115)
- [tools#31: `xila firmware` commands](https://github.com/xila-project/tools/issues/31)
- [platforms#349: WT32-SC01 Plus with two firmware slots](https://github.com/xila-project/platforms/issues/349)
- [platforms#350: Secure Boot v2 and flash encryption, maintainer decision](https://github.com/xila-project/platforms/issues/350)
- [platforms#351: host updates only on the classic WT32-SC01 and the Nano 33 BLE](https://github.com/xila-project/platforms/issues/351)
- [platforms#304: release files of every board](https://github.com/xila-project/platforms/issues/304)
- Core records 0310, 0332, 0036 and 0068; Platforms records 0015, 0019, 0020, 0023 and 0039; workspace records 0001, 0013, 0014 and 0015; package_manager records 0001, 0010 and 0011
- [ESP-IDF v6.1.1: over-the-air updates](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/ota.html), [Secure Boot v2](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/security/secure-boot-v2.html), [flash encryption](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/security/flash-encryption.html), [security features enablement workflows](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/security/security-features-enablement-workflows.html)
- [MCUboot design](https://docs.mcuboot.com/design.html), [MCUboot serial recovery](https://docs.mcuboot.com/serial_recovery.html)
- [Zephyr mcumgr](https://docs.zephyrproject.org/latest/services/device_mgmt/mcumgr.html), [image management group](https://docs.zephyrproject.org/latest/services/device_mgmt/smp_groups/smp_group_1.html)
- [Embassy bootloader](https://embassy.dev/book/#_bootloader)

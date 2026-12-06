# Firmware update specification

- Status: Proposed with decision record [0019](../decisions/0019-firmware-updates-with-two-slots-and-rollback.md)
- Date: 2026-12-06
- Design issue: [core#526](https://github.com/xila-project/core/issues/526)

This document specifies firmware updates for Xila boards: the flash layouts, the update file, its signature, the update procedure, the confirmation after boot, the rollback, the anti-rollback version and the boot chain. It states what each board supports. It does not describe code that exists. Section 13 lists the implementation steps and their owners.

## 1. Terms

| Term | Meaning |
| --- | --- |
| Firmware image | The bytes that the bootloader loads from one firmware slot. |
| Firmware slot | A flash partition that holds one firmware image. A board with two slots has slot A and slot B. |
| Active slot | The slot that holds the running firmware image. |
| Inactive slot | The other slot. An update writes only this slot. |
| Update file | One file that holds a signed update manifest followed by one firmware image. |
| Update manifest | The 192-byte signed header of an update file. |
| Trial boot | The first boot of a new firmware image, before its confirmation. |
| Confirmation | The action that makes the running firmware image permanent. |
| Rollback | The return to the previous firmware image after a trial boot that was not confirmed. |
| Security version | A number in the update manifest. A device refuses a firmware image with a lower security version than its floor. |
| Host update | An update that a computer writes through the serial bootloader of the board with nanoflash. |
| Over-the-air update | An update that the running firmware writes to the inactive slot. |
| Storage partition | The LittleFS partition that holds the Xila file hierarchy, the accounts, the settings and the installed packages. |
| Seed | The storage image that a release publishes for the first installation of a board. |

## 2. Board support

| Board | Flash | Over-the-air update | Rollback | Host update | Boot chain trust |
| --- | --- | --- | --- | --- | --- |
| WT32-SC01 Plus (ESP32-S3) | 16 MiB | Yes, two slots | Yes | Yes | Optional: Secure Boot v2 and flash encryption, by maintainer decision for each board |
| WT32-SC01 (ESP32 revision v1.0) | 4 MiB | No | No | Yes | None |
| Arduino Nano 33 BLE (nRF52840) | 1 MiB | No | No | Yes | None with the Arduino bootloader |

The firmware reports its guarantees through the `GET_CAPABILITIES` command of `/devices/system/firmware` (Core `libraries/firmware_update`):

| Board configuration | Guarantee bits |
| --- | --- |
| WT32-SC01 Plus, no eFuse written | `AUTHENTICATED_UPDATE`, `FUNCTIONAL_REVERT` (3) |
| WT32-SC01 Plus, Secure Boot v2 enabled | `AUTHENTICATED_UPDATE`, `FUNCTIONAL_REVERT`, `VERIFIED_BOOT`, `HARDWARE_ROOT` (15) |
| WT32-SC01, Arduino Nano 33 BLE | No firmware update device. The `firmware-update` Cargo feature is off. |

Over-the-air update is a non-essential feature. A `firmware-update` Cargo feature gates it in every crate that holds its code ([workspace record 0015](../decisions/0015-non-essential-features-behind-cargo-features.md)). The board crates of the WT32-SC01 and the Nano 33 BLE leave it off. With the feature off, the build adds no code and no static data.

## 3. Flash layouts

All offsets and sizes are in bytes. All measurements name their source. The firmware sizes come from Platforms `examples/boards/README.md` on 2026-12-06 and from [platforms#304](https://github.com/xila-project/platforms/issues/304).

### 3.1 WT32-SC01 Plus

Current layout (Platforms record 0023): bootloader at `0x0` (32 KiB), partition table at `0x8000`, one 4 MiB firmware partition at `0x10000`, storage of 12,517,376 bytes at `0x410000`.

Measured firmware images:

| Image | Size | Source |
| --- | --- | --- |
| Default features | 3,801,496 bytes | Platforms `examples/boards/README.md` |
| With `transport_layer_security` | 5,036,152 bytes | core#1007 measurement of 2026-11-30, quoted in platforms#304 |

The image with TLS does not fit the current 4 MiB partition. An over-the-air update from an HTTPS server needs TLS. The slot size must therefore hold the image with TLS.

New layout, layout revision 2:

| Partition | Role | Offset | Size | Notes |
| --- | --- | --- | --- | --- |
| `bootloader` | Second-stage bootloader | `0x0` | `0x10000` (64 KiB) | The current bootloader is 22,032 bytes. |
| `partition-table` | Partition table | `0x10000` | `0x1000` | Moved from `0x8000`. |
| `update-state` | ESP-IDF `otadata` | `0x11000` | `0x2000` | Two sectors of 4 KiB. |
| reserved | None | `0x13000` | `0xD000` | Erased. Kept for later boot data. |
| `firmware-a` | ESP-IDF `ota_0` | `0x20000` | `0x600000` (6,291,456) | 64 KiB aligned. |
| `firmware-b` | ESP-IDF `ota_1` | `0x620000` | `0x600000` (6,291,456) | 64 KiB aligned. |
| `storage` | LittleFS | `0xC20000` | `0x3E0000` (4,063,232) | 992 blocks of 4,096 bytes. |

The layout ends at `0x1000000` (16,777,216 bytes).

Slot use: the default image uses 60.4 % of a slot. The image with TLS uses 80.0 % and leaves 1,255,304 bytes free. With Secure Boot v2, the image is padded to a multiple of 64 KiB and gets a 4 KiB signature sector: 5,036,152 bytes become 5,050,368 bytes.

The layout has no `factory` partition. The ESP-IDF anti-rollback does not support `factory` and `test` partitions. A host installation writes `firmware-a` and erases `update-state`. The bootloader then starts `ota_0`.

The partition table moves to `0x10000` now, because Secure Boot v2 and flash encryption make the bootloader larger. ESP-IDF limits a Secure Boot v2 bootloader to 64 KiB without its 4 KiB signature sector. With this layout, the signed bootloader must fit 65,536 bytes including the signature sector. Measure the bootloader before any eFuse is written (section 11). A second layout change after devices are in use would erase their storage again.

Slot size alternatives:

| Slot size | Storage size | Image with TLS | Result |
| --- | --- | --- | --- |
| 4 MiB (current partition size) | 8,257,536 bytes | Does not fit | Rejected: no HTTPS download. |
| 5.5 MiB | 5,111,808 bytes | 731,016 bytes free (12.7 %) | Possible. Less room to grow. |
| 6 MiB | 4,063,232 bytes | 1,255,304 bytes free (19.9 %) | Selected. |

The slot size cannot change over the air. The firmware grew from 2,418,128 bytes (platforms#187) to 3,801,496 bytes in two weeks. The larger slot is therefore the safer choice. The storage partition decreases from 12,517,376 to 4,063,232 bytes. The microSD card of the board (Platforms record 0031) holds large user files. The slot size is a maintainer decision (section 14).

The move from layout revision 1 to revision 2 is a host installation. It writes the bootloader, the partition table, `firmware-a` and the seed. It erases the storage partition. Back up the storage partition before the move. No compatibility layer exists for revision 1, as workspace record 0006 allows before the first release.

### 3.2 WT32-SC01 (classic)

Layout (Platforms record 0023): bootloader at `0x1000`, partition table at `0x8000`, one firmware partition of 2,359,296 bytes at `0x10000`, storage of 1,769,472 bytes at `0x250000`. The default firmware image is 1,740,783 bytes and has no Wi-Fi. The Wi-Fi image is 2,959,408 bytes and has no WebAssembly runtime ([platforms#200](https://github.com/xila-project/platforms/issues/200)).

Two slots do not fit:

- Two slots for the default image need at least `2 x 0x1B0000` bytes. The storage partition then has 589,824 bytes and each slot has 28,689 bytes free (1.6 %). The default Xila hierarchy alone needs 288 KiB of LittleFS (Platforms record 0015, same block size).
- Two slots for the Wi-Fi image need 5,918,816 bytes. The flash has 4,194,304 bytes.
- The default image has no network transport. It cannot download an update.

Decision: the classic WT32-SC01 keeps one firmware partition and host updates only ([platforms#351](https://github.com/xila-project/platforms/issues/351)). The layout does not change.

A recovery image was considered. A recovery image is a small second firmware that can only receive and write a main firmware image. On this board it would receive the image over the serial port, because the default image has no Wi-Fi. The ROM serial bootloader already provides this function, cannot be removed without eFuse writes, and costs no flash. A recovery image with Wi-Fi needs the radio library and a TCP/IP stack. The Wi-Fi image shows that these cost more than 1 MiB on this chip. The recovery image is rejected.

### 3.3 Arduino Nano 33 BLE

Layout (Platforms record 0015): Arduino bootloader in the first 64 KiB, firmware of 448 KiB at `0x10000`, LittleFS of 512 KiB at `0x80000`. The firmware uses 448,432 bytes of 458,752 (platforms#238). The default Xila hierarchy needs 288 KiB of LittleFS.

Two slots do not fit: two 448 KiB slots and the bootloader use 960 KiB of the 1,024 KiB. The board has no external flash and no network interface in the default firmware.

Decision: the Nano 33 BLE keeps one firmware partition and host updates only ([platforms#351](https://github.com/xila-project/platforms/issues/351)), through the SAM-BA writer of nanoflash (Platforms record 0039). The layout does not change. Section 11.3 gives the boot chain options.

### 3.4 Layout revision

Each board layout gets a `revision` number in its `layout.toml`. The revision increases when an offset or a size changes. The firmware build reads it and compiles it in. An update manifest names the layout revision of its firmware image. A device refuses an update file for another revision, because that firmware image would look for the storage partition at another offset. The current layouts are revision 1. The new WT32-SC01 Plus layout is revision 2.

## 4. Update file

An update file is the update manifest followed by the firmware image, with no padding:

```text
offset 0     update manifest body   128 bytes
offset 128   Ed25519 signature       64 bytes
offset 192   firmware image         image_size bytes
```

The file extension is `.xfu`. A release names the files `xila-<board>-<version>.xfu`.

### 4.1 Update manifest body

All integers are little-endian. Reserved bytes are zero. A parser refuses a manifest with a nonzero reserved byte.

| Offset | Size | Field | Value |
| --- | --- | --- | --- |
| 0 | 8 | `magic` | ASCII `XILAFWUP` |
| 8 | 2 | `format_version` | 1 |
| 10 | 1 | `image_kind` | 0: application firmware image. Other values are refused. |
| 11 | 1 | reserved | 0 |
| 12 | 4 | `layout_revision` | Layout revision of the board (section 3.4) |
| 16 | 32 | `board` | Board identifier of the nanoflash manifest, for example `wt32-sc01-plus`. 1 to 32 bytes of `a`-`z`, `0`-`9` and `-`, then zero bytes. |
| 48 | 4 | `security_version` | Section 8 |
| 52 | 2 | `version_major` | Xila version of the firmware image |
| 54 | 2 | `version_minor` | |
| 56 | 2 | `version_patch` | |
| 58 | 6 | reserved | 0 |
| 64 | 8 | `image_size` | Number of bytes of the firmware image. Not zero. |
| 72 | 32 | `image_sha256` | SHA-256 of the firmware image |
| 104 | 24 | reserved | 0 |

The manifest has a fixed size and a fixed layout. A device parses it without an allocator. The 192 bytes fit the 256-byte metadata field of the `BEGIN` command of the firmware device (Core `libraries/firmware_update`, byte ABI v1).

### 4.2 Signature

The signature is a raw 64-byte Ed25519 signature, as in the package trust chain (package_manager record 0011). The signed message is:

```text
"XILA-FIRMWARE-MANIFEST-V1\0"  (26 bytes)
128 as a 32-bit little-endian integer
the 128 bytes of the manifest body
```

The message is 158 bytes. The verifier uses strict Ed25519 verification on the exact bytes (`xila-package-verification`). The domain separator prevents the use of a firmware signature as a registry or package signature.

The signature covers the firmware image through `image_sha256`. It also covers the board, the layout revision, the size and the security version. The device takes every update decision from signed fields only.

### 4.3 Firmware image

The firmware image is the exact content of a firmware slot from offset 0:

- ESP32-S3: the ESP-IDF application image, with its appended SHA-256 digest. On a board with Secure Boot v2, it also contains the padding and the 4 KiB signature sector (section 11.1).
- Other platforms: the image format of the bootloader of the platform.

The update manifest does not replace the image format of the platform. The bootloader does not read the update manifest.

## 5. Trust chain and keys

| Key | Algorithm | Location of the private key | Signs | Trust anchor on the device |
| --- | --- | --- | --- | --- |
| Root key | Ed25519 | Offline | `root.json` | `root.pub`, compiled into the firmware |
| Repository key | Ed25519 | Registry CI | Registry index and entries | Listed in `root.json` |
| Package key | Ed25519 | Package developer | Package manifest | Pinned by the registry entry |
| Firmware key (new) | Ed25519 | Maintainer decision (section 14) | Update manifest | Listed in `root.json` as `firmware_keys` |
| Boot key (optional) | RSA-3072 | Offline | ESP32-S3 bootloader and firmware image for Secure Boot v2 | SHA-256 digest in eFuse |
| Flash encryption key (optional) | XTS-AES | Generated for each device | Nothing. It encrypts the flash. | eFuse key block |

The firmware key is a new role. `root.json` gets a `firmware_keys` list with at most 4 keys, beside `repository_keys`. The offline root key signs `root.json`. A new `root.json` therefore rotates or revokes a firmware key without a firmware update. A key must not hold two roles: a firmware key is not a root key, a repository key or a package key.

A device verifies an update manifest with this chain: `root.pub` (compiled in), then the newest `root.json` that the device trusts, then one of its firmware keys, then the manifest signature, then the SHA-256 of the firmware image. The device trusts the newest of the `root.json` compiled into the firmware and the `root.json` that the package manager stored after verification. The verifier tries each firmware key, as the registry verifier does.

Reasons for a dedicated role:

- The repository key is online in the registry CI. If it could sign firmware, a leak of that key would give native code execution on every device.
- The root key signs only `root.json`. Its use for each release would expose it.
- A firmware key that is compiled into the firmware as a second trust anchor cannot be revoked without an update that the same key signs.

Core record 0332 stays valid: the firmware device accepts no key and no slot from its caller. The backend in Platforms gets `root.pub` and the compiled `root.json` through trusted composition.

The update manifest signature is required on every board, also with Secure Boot v2. core#526 advised against a second signature beside the Secure Boot signature. This specification decides otherwise for three reasons. Secure Boot is optional for each board, and a board without it would have no authentication. The Secure Boot signature does not name the board, the layout revision or the security version. The firmware already links SHA-256 and Ed25519 for packages, so the manifest check adds little code; the exact cost is not measured.

## 6. Update procedure

The transport is not part of this specification. An updater program reads the update file from a file, an HTTPS server or another source and writes it to `/devices/system/firmware`. The firmware device and its transaction rules are in Core `libraries/firmware_update` (Core records 0310 and 0332).

1. The updater reads the first 192 bytes of the update file.
2. `BEGIN` with the image size and the 192 bytes as metadata. The backend checks, in this order: the length, the magic, the format version, the image kind, the reserved bytes, the signature, the board, the layout revision, the security version (section 8) and the image size against the slot size. It writes nothing before all checks pass.
3. The updater writes the firmware image in chunks of at most 4,096 bytes. The backend erases each 4 KiB sector of the inactive slot immediately before the first write to it. It updates a SHA-256 state with each chunk.
4. `FINISH`. The backend reads the inactive slot back from flash, computes its SHA-256 and compares it with `image_sha256`. It also checks the image header of the platform.
5. `ACTIVATE`. The backend marks the inactive slot for a trial boot. It does not restart the board.
6. The updater asks for a restart through the system lifecycle (Core record 0036).

`close` never activates. An error or a power loss before `ACTIVATE` leaves the active slot and the boot selection unchanged. The next attempt starts again from offset 0. Version 1 has no resume.

RAM bound on the device, for an image of any size:

| Item | Size |
| --- | --- |
| Chunk buffer of the updater | 4,096 bytes |
| Update manifest | 192 bytes |
| Signed message on the stack | 158 bytes |
| SHA-256 state | About 120 bytes (package_manager `verification` README, native build) |
| Whole-image buffer | None |

The stack use of the Ed25519 verification and the linked flash size are not measured on a 32-bit target. Section 15 lists them.

## 7. Trial boot, confirmation and rollback

The WT32-SC01 Plus uses the boot selection of the ESP-IDF second-stage bootloader. The firmware reads and writes `update-state` with the `esp-bootloader-esp-idf` crate (0.6, `ota` and `ota_updater` modules).

| Step | Actor | `update-state` of the new slot |
| --- | --- | --- |
| `ACTIVATE` | Firmware | Selected, state `New` |
| First boot | Bootloader | `PendingVerify`, then the bootloader starts the new slot |
| Health checks pass, `CONFIRM` | Firmware | `Valid` |
| Any reset before `CONFIRM` | Bootloader, at the next boot | `Aborted`, then the bootloader starts the previous slot |

The bootloader changes `New` to `PendingVerify` and `PendingVerify` to `Aborted` only when it is built with `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`. The bootloader that Platforms takes from espflash 4.7.0 uses the default configuration. The `esp-bootloader-esp-idf` documentation says that the espflash bootloaders "might not include OTA support". Platforms must therefore build the second-stage bootloader from a pinned ESP-IDF release with a committed configuration, and pin its digest in the board manifest as it does today (Platforms record 0039). This keeps Platforms record 0019: ESP-IDF code stays outside the firmware.

A new firmware image gets one trial boot. A reset during the trial boot causes a rollback, also when the cause is a power loss. The update can be done again.

### 7.1 Confirmation

A system component in the firmware confirms the trial boot. An application or a user does not. The component sends `CONFIRM` when all these conditions are true:

- the storage partition is mounted;
- every executor is healthy, as reported by the watchdog supervisor, for 60 seconds without interruption;
- the startup application or the login screen runs.

If the conditions are not true 180 seconds after boot, the component requests a restart. The restart causes the rollback. The two durations are first values. Adjust them after measurements on the board.

A confirmed firmware image can still have a defect that prevents the next update, for example a broken Wi-Fi driver. The host update stays available as the recovery path as long as the ROM download mode is not disabled (section 11.1).

### 7.2 Watchdog

A firmware image that stops without a reset would block the rollback until a person removes power. The hardware watchdog of [core#1088](https://github.com/xila-project/core/issues/1088) closes this gap. The firmware starts the watchdog before the health checks of a trial boot. A stalled executor then causes a watchdog reset, and the bootloader starts the previous slot.

The ESP-IDF bootloader starts the RTC watchdog with a timeout of 9 seconds by default (`CONFIG_BOOTLOADER_WDT_ENABLE`). The firmware must keep a watchdog active from the bootloader to the confirmation. The implementation must check that the esp-hal start-up code does not leave a time without a watchdog during a trial boot.

Without the `watchdog` Cargo feature, the rollback still works for a panic or a restart loop. It does not work for a firmware image that stops without a reset. A board that enables `firmware-update` must also enable `watchdog`.

### 7.3 Report after a rollback

After a rollback, the firmware finds the other slot in the `Aborted` state. It reports the failed update through the status of the firmware device. A crash record of the trial boot stays in retained memory (Core record 0068), so the previous firmware can show the cause.

## 8. Anti-rollback

A rollback after a failed trial boot is a functional revert. Anti-rollback is a security function: it prevents the installation of an old firmware image that has a known vulnerability. The two are separate.

- Each firmware image has a `security_version`. It is a constant of the board crate. It increases only when a release fixes a vulnerability that must not return. It is not the Xila version.
- The update manifest carries the same number in a signed field.
- The floor of a device is the `security_version` of its running firmware image.
- The backend refuses an update manifest with a `security_version` lower than the floor (`Error::SecurityVersion`).
- An update to an older Xila version with the same `security_version` is allowed.

After a rollback, the previous firmware image runs again, and the floor is its `security_version`. This is correct: the new image was never confirmed.

This check is a software policy. It protects against a downgrade through the update procedure. It does not protect against a person who writes the flash through the serial port or with a flash programmer. Only Secure Boot with the eFuse security version protects against that.

Hardware anti-rollback on the ESP32-S3 (`CONFIG_BOOTLOADER_APP_ANTI_ROLLBACK`) stores the security version in eFuse bits. The field has at most 16 bits, so a device accepts at most 16 increases in its life. Each increase is an irreversible eFuse write that the device does in the field. ESP-IDF does this write in the application when it marks the image valid. esp-hal 1.2.2 has no eFuse write function. `esp-bootloader-esp-idf` 0.6 can set the `secure_version` field of the application descriptor (`ESP_BOOTLOADER_ESP_IDF_CONFIG_SECURE_VERSION`). Hardware anti-rollback is therefore not part of the first implementation. It is off in the bootloader configuration. Its activation is a maintainer decision for each board (section 14).

## 9. Storage partition and seed

- An over-the-air update writes only the inactive slot and `update-state`. It never writes the storage partition.
- A host update writes only `firmware-a` and erases `update-state`. The published update manifest of nanoflash already keeps the storage partition (Platforms record 0039).
- Only a first installation or a layout change writes the seed. Both erase the storage partition.
- The seeded packages are not part of the firmware image. After an update, the package manager updates them from the registry, with the existing package trust chain. The firmware signature does not authenticate the content of the storage partition (Core record 0332).
- The package compatibility rule does not change: a package declares its minimum Xila version (workspace record 0010, Core record 0322).

Storage compatibility across a trial boot:

- A new firmware image must be able to mount the storage partition that the previous firmware image used.
- Before the confirmation, the new firmware image must not change the storage partition in a way that the previous firmware image cannot read. A format migration runs only after the confirmation.
- After the confirmation, the previous firmware image is not expected to run again.

The firmware formats the storage partition when it finds no file system. During a trial boot this action is forbidden: the firmware must fail the health checks instead. A wrong storage offset then causes a rollback and not a data loss.

## 10. Host update and first installation

| Action | Tool | Writes | Storage partition |
| --- | --- | --- | --- |
| First installation | nanoflash installation manifest | Bootloader, partition table, `firmware-a`, seed | Erased |
| Host update | nanoflash update manifest | `firmware-a`, erased `update-state` | Kept |
| Over-the-air update | Updater program on the device | Inactive slot, `update-state` | Kept |

Before a host update, the `xila` command line verifies the update file on the computer with the same manifest check as the device: signature, board, layout revision and SHA-256. On a board without Secure Boot, this check protects against a wrong or damaged file. It does not protect against a person with physical access to the board.

Flashing and serial-port access stay with the maintainer or a session that the maintainer authorises (workspace `AGENTS.md`).

## 11. Boot chain

### 11.1 ESP32-S3: Secure Boot v2 and flash encryption

Source: ESP-IDF v6.1.1 documentation, read on 2026-12-06.

**eFuse writes are irreversible. No automation writes an eFuse: no CI job, no script that runs without a person, no coding agent. The maintainer decides for each board, and does each eFuse write by hand on a board selected for it. A wrong eFuse write can make a board unusable forever. No published command, task or workflow of Xila contains an eFuse write command.**

Secure Boot v2 on the ESP32-S3:

- The ROM verifies the second-stage bootloader. The bootloader verifies the firmware image at each boot. Both use RSA-PSS with an RSA-3072 key.
- The eFuses hold the SHA-256 digests of up to three public keys. A digest slot can be revoked. A revoked key can never be used again.
- The signed image is padded to a multiple of 64 KiB. A signature sector of 4 KiB follows it.
- Enabling writes `SECURE_BOOT_EN` and the key digest, and normally also the eFuses that disable JTAG and restrict the ROM download mode.
- The boot key is not part of the `root.json` chain. It is an RSA-3072 key, and the ROM accepts no other algorithm on this chip. The Ed25519 firmware key cannot replace it.

Flash encryption on the ESP32-S3:

- The algorithm is XTS-AES with a 256-bit or a 512-bit key in eFuse key blocks.
- It encrypts the bootloader, the partition table, `otadata` and every application partition. A data partition is encrypted only when the partition table gives it the `encrypted` flag.
- Development mode still accepts plaintext images through the serial port. Release mode does not. In release mode, a new firmware image can only arrive over the air.
- Secure Boot without flash encryption allows an attack that changes the flash after the verification. ESP-IDF recommends both together. In the host workflow of Espressif, flash encryption is enabled before Secure Boot.

Consequences for Xila:

- Release mode and a restricted ROM download mode remove the host update. Over-the-air update with rollback must be proven on the board before any eFuse write. After that, a firmware defect that breaks the update procedure cannot be repaired.
- The firmware must write the inactive slot and `update-state` through the encrypted write path. `esp-storage` 0.10 has `write_encrypted` and `read_encrypted`. The Xila flash driver does not use them today.
- The storage partition holds password hashes and Wi-Fi credentials. With flash encryption it should have the `encrypted` flag. LittleFS then needs the encrypted write path, with its alignment rules and CPU cost. This is not measured.
- The custom bootloader has two committed configurations: one without security features for boards without eFuse writes, and one with Secure Boot v2 and flash encryption. The second is built and signed only for a board that the maintainer selected.
- The procedure is first tested in the Espressif QEMU emulator that Platforms CI already uses (Platforms record 0020). The ESP-IDF documentation states that the security features of the ESP32-S3 can be tried in QEMU. The emulator uses an eFuse file, so no hardware changes.

Order of work for a board, each step by maintainer decision:

1. Over-the-air update with rollback works on the board with the custom bootloader and no eFuse written.
2. The complete procedure passes in QEMU with emulated eFuses: encrypted flash, signed bootloader, signed firmware image, update, rollback.
3. The maintainer selects one board for the test and accepts that it can become unusable.
4. The maintainer follows the Espressif host workflow by hand: flash encryption first, then Secure Boot v2, with a second key digest for a spare boot key and the unused digest slot revoked.
5. The restriction of the ROM download mode is the last step and a separate decision.

### 11.2 ESP32 (classic WT32-SC01)

The board has an ESP32 of revision v1.0 (platforms#200). Secure Boot v2 needs revision v3.0 or later. Revision v1.0 supports only Secure Boot v1, which Espressif replaced. Decision: no Secure Boot and no flash encryption on this board. Its updates are authenticated on the computer only (section 10).

### 11.3 nRF52840 (Arduino Nano 33 BLE)

The nRF52840 has no ROM that verifies a signature. A bootloader in flash is the first code. Its protection comes from flash write protection that the bootloader sets at each boot (the ACL peripheral: 8 regions, locked until the next reset) and from the debug port protection (`APPROTECT` in the UICR).

| Option | Flash cost | Verifies the firmware at boot | Second slot needed | Installation |
| --- | --- | --- | --- | --- |
| Arduino bootloader (current) | 64 KiB, already on the board | No | No | None |
| MCUboot, single slot with serial recovery | 48 KiB in the Zephyr example layout. With USB serial recovery: not measured. | Yes: Ed25519, ECDSA P-256 or RSA | No | Debug probe, or a self-update that can make the board unusable |
| MCUboot, swap with offset | Bootloader, plus a second slot of the firmware size and one sector | Yes | Yes | Same |
| embassy-boot 0.7 | About 8 KiB | No. The application verifies a signature when it stages an update. | Yes: the firmware size and one page | Same |

Decision: keep the Arduino bootloader. The board has no room for a second slot (section 3.3), so both swap options are rejected. MCUboot with a single slot and serial recovery is the option to select if the maintainer wants a verified boot on this board. It replaces the SAM-BA protocol with the SMP protocol of mcumgr in the flashing tool, changes the image format to the MCUboot format with its 32-byte header, and needs a Zephyr build of the bootloader. A verified boot on this chip also needs the UICR and ACL protections. A UICR write is a maintainer action for each board, like an eFuse write. No automation does it.

A later Nordic board with external flash can use MCUboot with swap using offset. The firmware device then reports `FUNCTIONAL_REVERT`. The update manifest stays the same, and the firmware image inside the update file is an MCUboot image.

## 12. Comparison with existing systems

| Subject | ESP-IDF v6.1.1 | MCUboot | Zephyr mcumgr | Xila |
| --- | --- | --- | --- | --- |
| Slots | `ota_0`, `ota_1`, optional `factory`; selection in `otadata` (2 sectors, sequence counter) | Primary and secondary; overwrite, swap with scratch, swap with move, swap with offset, direct-XIP, RAM load | Uses the MCUboot slots | ESP32-S3: the ESP-IDF slots and `otadata` without `factory` |
| Boot state | `otadata` states `New`, `PendingVerify`, `Valid`, `Invalid`, `Aborted` | Image trailer at the end of each slot: swap status, swap info, copy done, image OK, magic | Reads and writes the trailer | The state of the platform bootloader. No second state store. |
| Trial and confirmation | The application calls `esp_ota_mark_app_valid_cancel_rollback` | The image sets `image_ok`. Without it, the next boot reverts. | `image state write` with `confirm` | `CONFIRM` from a system component after health checks |
| Authentication at update | Optional signature check in the application | The bootloader verifies TLV signatures | None in the protocol | Signed update manifest before the first write, SHA-256 after the last write |
| Authentication at boot | Secure Boot v2, RSA-3072 on the ESP32-S3 | Signature TLV at each boot, key in the bootloader | Not applicable | Secure Boot v2 where enabled |
| Anti-rollback | `secure_version` in the application descriptor, eFuse field of at most 16 bits | Software version check in overwrite mode; security counter TLV with hardware support | Not applicable | Signed `security_version` and a software floor; eFuse option deferred |
| Transport | Not defined (`esp_https_ota` as a component) | Serial recovery with SMP | SMP over UART, Bluetooth, UDP; upload in chunks with an offset and a SHA-256 for resume | Not defined. The updater writes to a device file. |

What Xila takes from each:

- From ESP-IDF: the bootloader, the slot selection and the state machine, unchanged. Xila does not write a bootloader.
- From MCUboot: the separation of the trial request from the confirmation, one trial boot, and the rule that the trailer or state of the bootloader is the only source of the boot state. MCUboot is the bootloader for Cortex-M boards with room for it.
- From mcumgr: the upload in chunks with an offset, and the identification of an upload by its SHA-256. Xila does not implement the SMP protocol on the device. A resume by offset can be added later with the same rule.

## 13. Implementation steps and owners

| Step | Repository | Content |
| --- | --- | --- |
| 1 | `package_manager` | Update manifest format and verification as a `no_std` library without allocation, with host tests ([package_manager#115](https://github.com/xila-project/package_manager/issues/115)). |
| 2 | `package_manager`, `registry` | `firmware_keys` role in `root.json`. The registry root needs a new signature from the offline root key. |
| 3 | `tools` | `xila firmware` commands: create, sign, verify and inspect an update file ([tools#31](https://github.com/xila-project/tools/issues/31)). |
| 4 | `platforms` | WT32-SC01 Plus: layout revision 2, custom bootloader with rollback, Espressif backend of `FirmwareBackend`, `firmware-update` feature, QEMU test of update and rollback ([platforms#349](https://github.com/xila-project/platforms/issues/349)). |
| 5 | `core` | Watchdog (core#1088). Confirmation component and health checks. Update of the `firmware_update` README, which still names the ESP-IDF application functions (core#526). |
| 6 | `applications` | Updater program: file source first, HTTPS source second. |
| 7 | `workspace` | The release scripts collect and publish the update files. |
| 8 | `platforms` | Secure Boot v2 and flash encryption, only after a maintainer decision ([platforms#350](https://github.com/xila-project/platforms/issues/350)). |

The owners follow workspace record 0001: signing and verification logic belongs to `package_manager`, the developer command line to `tools`, the layouts, bootloaders and backends to `platforms`, the portable transaction to `core`.

## 14. Decisions that belong to the maintainer

1. The slot size of the WT32-SC01 Plus: 6 MiB with 4,063,232 bytes of storage (proposed), or 5.5 MiB with 5,111,808 bytes.
2. The location of the firmware private key: offline with the maintainer (proposed, releases are rare), or a secret of a protected CI environment as for package signing (package_manager record 0010).
3. The addition of `firmware_keys` to the registry `root.json`, which needs the offline root key.
4. Secure Boot v2 and flash encryption on each ESP32-S3 board, the selection of the test board, the number of boot keys, and the restriction of the ROM download mode. All eFuse writes.
5. Hardware anti-rollback with eFuse bits on each board.
6. MCUboot on the Nano 33 BLE in place of the Arduino bootloader, and any UICR write.
7. The file extension `.xfu`.
8. The confirmation durations of section 7.1.

## 15. Measurements that are missing

None of these exist on 2026-12-06. Each implementation step must add its own.

- Flash and static RAM cost of the `firmware-update` feature on the ESP32-S3.
- Peak stack of the Ed25519 verification on Xtensa.
- Size of the custom bootloader, with and without Secure Boot v2 and flash encryption.
- Time to write and read back a 5 MiB firmware image, and the time that one 4 KiB erase blocks the executors.
- CPU cost of LittleFS on an encrypted storage partition.
- Size of the seed in the 4,063,232-byte storage partition.
- Behaviour at power loss during each write of `update-state`.

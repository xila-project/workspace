# Firmware update specification

- Status: Proposed with decision record [0023](../decisions/0023-firmware-updates-with-two-slots-and-rollback.md)
- Date: 2026-12-06. Updated on 2026-12-19: sections 3.4, 4.1, 4.2, 5, 6, 8 and 10 follow the implementation (xila-project/package_manager#116 and #152, xila-project/platforms#575 and #576).
- Design issue: [core#526](https://github.com/xila-project/core/issues/526)

This document specifies firmware updates for Xila boards: the flash layouts, the update file, its signature, the update procedure, the confirmation after boot, the rollback, the anti-rollback version and the boot chain. It states what each board supports. It does not describe code that exists. Section 13 lists the implementation steps and their owners.

Section 16 (2026-12-12) describes an alternative with one firmware slot and a copy hook in the bootloader, with its measurements and a comparison. The maintainer chooses between the two designs (section 14, item 9).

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
| `update-floors` | Custom data (type `0x40`, subtype `0x00`) | `0x13000` | `0x2000` | Two copies of the floor record (section 8). |
| reserved | None | `0x15000` | `0xB000` | Erased. Kept for later boot data. |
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

### 3.4 Layout identity

An update manifest names the layout of its firmware image by the SHA-256 of the binary partition table of the board: the 3,072 bytes that `nanoflash layout write --format espressif` creates and that the device reads at the partition table offset. A device computes the SHA-256 of its own partition table and refuses an update file with another digest, because that firmware image would look for the storage partition at another offset. A change of any offset, size, type or name changes the digest.

`layout.toml` has no revision field: nanoflash refuses unknown fields. "Revision 1" and "revision 2" in this document are names of the WT32-SC01 Plus layouts before and after the move to two slots, not stored numbers.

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
| 12 | 4 | `security_version` | Section 8 |
| 16 | 32 | `board` | Board identifier of the nanoflash manifest, for example `wt32-sc01-plus`. 1 to 32 bytes of `a`-`z`, `0`-`9` and `-`, then zero bytes. |
| 48 | 2 | `version_major` | Xila version of the firmware image |
| 50 | 2 | `version_minor` | |
| 52 | 2 | `version_patch` | |
| 54 | 2 | reserved | 0 |
| 56 | 8 | `image_size` | Number of bytes of the firmware image. Not zero. |
| 64 | 32 | `image_sha256` | SHA-256 of the firmware image |
| 96 | 32 | `layout_sha256` | SHA-256 of the partition table of the board (section 3.4) |

`xila-firmware-manifest` of package_manager implements this table.

The manifest has a fixed size and a fixed layout. A device parses it without an allocator. It travels in the data stream of the firmware device, after `root.json` and its signature (section 6), not in the `BEGIN` metadata.

### 4.2 Signature

The signature is a raw 64-byte Ed25519 signature, as in the package trust chain (package_manager record 0011). The signed message is:

```text
"XILA-FIRMWARE-MANIFEST-V1\0"  (26 bytes)
128 as a 32-bit little-endian integer
the 128 bytes of the manifest body
```

The message is 158 bytes. The verifier uses strict Ed25519 verification on the exact bytes (`xila-package-verification`). The domain separator prevents the use of a firmware signature as a registry or package signature.

The signature covers the firmware image through `image_sha256`. It also covers the board, the partition table digest, the size and the security version. The device takes every update decision from signed fields only.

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

The firmware key is a new role. `root.json` (format version 3) gets a `firmware_keys` list with at most 4 keys, beside `repository_keys`. Each key names its signature suite. A reader skips a firmware key with a suite that it does not know, and logs it, instead of refusing the whole `root.json`, so that a new suite can overlap with Ed25519 under the root policy (workspace record 0020). A firmware key is a tagged Ed25519 key. A verifier never takes one component of a hybrid key. The offline root key signs `root.json`. A new `root.json` therefore rotates or revokes a firmware key without a firmware update. A key must not hold two roles: a firmware key is not a root key, a repository key or a package key.

A device verifies an update manifest with this chain: `root.pub` (compiled in), then a `root.json` signed by that root key, then one of its firmware keys, then the manifest signature, then the SHA-256 of the firmware image. The verifier tries each firmware key, as the registry verifier does.

The package manager stores only the root key, the root version and the policy floor of each repository, not `root.json`. The updater therefore sends `root.json` and its signature with each update (section 6), and the backend verifies them against the compiled `root.pub`. The backend takes firmware keys only from this `root.json`. It never takes them from the root of another repository or from a root trusted on first use: those roots prove only that they are consistent, not that the official root key signed them. The backend refuses a `root.json` with a version lower than the stored root version floor (section 8). It does not yet keep a policy floor for `root.json` ([platforms#572](https://github.com/xila-project/platforms/issues/572)).

Reasons for a dedicated role:

- The repository key is online in the registry CI. If it could sign firmware, a leak of that key would give native code execution on every device.
- The root key signs only `root.json`. Its use for each release would expose it.
- A firmware key that is compiled into the firmware as a second trust anchor cannot be revoked without an update that the same key signs.

Core record 0332 stays valid: the firmware device accepts no key and no slot from its caller. The backend in Platforms gets `root.pub` through trusted composition, at build time. The `root.json` in the stream is not trust material from the caller: the backend accepts it only with a valid signature of the compiled root key.

The update manifest signature is required on every board, also with Secure Boot v2. core#526 advised against a second signature beside the Secure Boot signature. This specification decides otherwise for three reasons. Secure Boot is optional for each board, and a board without it would have no authentication. The Secure Boot signature does not name the board, the layout revision or the security version. The firmware already links SHA-256 and Ed25519 for packages, so the manifest check adds little code; the exact cost is not measured.

## 6. Update procedure

The transport is not part of this specification. An updater program reads the update file from a file, an HTTPS server or another source and writes it to `/devices/system/firmware`. The firmware device and its transaction rules are in Core `libraries/firmware_update` (Core records 0310 and 0332).

1. `BEGIN` with the size of the stream and 8 bytes of metadata: the length of `root.json` and the length of its signature, as two 32-bit little-endian integers. The stream is `root.json`, its signature, then the update file (manifest body, manifest signature, firmware image).
2. The updater writes the stream in chunks of at most 4,096 bytes. The backend keeps `root.json`, its signature and the 192-byte manifest in memory. When it has them, it checks, in this order: the signature of `root.json` against `root.pub`, the length, the magic, the format version, the image kind and the reserved bytes of the manifest, the manifest signature against the firmware keys of `root.json`, the board, the partition table digest, the security version (section 8) and the image size against the slot size. It writes nothing before all checks pass.
3. For the firmware image, the backend erases each 4 KiB sector of the inactive slot immediately before the first write to it. It updates a SHA-256 state with each chunk.
4. `FINISH`. The backend reads the inactive slot back from flash, computes its SHA-256 and compares it with `image_sha256`. It also checks the image header of the platform.
5. `ACTIVATE`. The backend marks the inactive slot for a trial boot. It does not restart the board.
6. The updater asks for a restart through the system lifecycle (Core record 0036).

`close` never activates. An error or a power loss before `ACTIVATE` leaves the active slot and the boot selection unchanged. The next attempt starts again from offset 0. Version 1 has no resume.

RAM bound on the device, for an image of any size:

| Item | Size |
| --- | --- |
| Chunk buffer of the updater | 4,096 bytes |
| `root.json` and its signature, on the heap until the manifest check | At most 65,536 bytes for `root.json` |
| Update manifest | 192 bytes |
| Signed message on the stack | 158 bytes |
| SHA-256 state | About 120 bytes (package_manager `verification` README, native build) |
| Whole-image buffer | None |

The stack use of the Ed25519 verification and the linked flash size are not measured on a 32-bit target. Section 15 lists them.

## 7. Trial boot, confirmation and rollback

The WT32-SC01 Plus uses the boot selection of the ESP-IDF second-stage bootloader. The firmware reads and writes the two `update-state` entries with the `esp_idf` module of `xila-firmware-update-backend`. Each write is one sector erase and one 32-byte write, so `ACTIVATE` sets the selection and the state `New` in the same write. A power loss during a write leaves an entry with a wrong CRC-32, and the bootloader starts the previous selection. Platforms record 0075 gives the order of the writes. The `OtaUpdater` of `esp-bootloader-esp-idf` 0.7 is not used: it selects the slot and sets `New` in two writes.

Before the first erase of the inactive slot, the backend makes `update-state` select the running slot if it selects the inactive one. After `ACTIVATE`, the backend refuses every new update stream until the next start. A stream that fails or closes before a verified `FINISH` thus never starts.

| Step | Actor | `update-state` of the new slot |
| --- | --- | --- |
| `ACTIVATE` | Firmware | Selected, state `New` |
| First boot | Bootloader | `PendingVerify`, then the bootloader starts the new slot |
| The boot reaches the mount of the update device, `CONFIRM` | Firmware | `Valid` |
| Any reset before `CONFIRM` | Bootloader, at the next boot | `Aborted`, then the bootloader starts the previous slot |

The bootloader changes `New` to `PendingVerify` and `PendingVerify` to `Aborted` only when it is built with `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`. The bootloader that Platforms takes from espflash 4.7.0 uses the default configuration. The `esp-bootloader-esp-idf` documentation says that the espflash bootloaders "might not include OTA support". Platforms must therefore build the second-stage bootloader from a pinned ESP-IDF release with a committed configuration, and pin its digest in the board manifest as it does today (Platforms record 0039). This keeps Platforms record 0019: ESP-IDF code stays outside the firmware.

A new firmware image gets one trial boot. A reset during the trial boot causes a rollback, also when the cause is a power loss. The update can be done again.

### 7.1 Confirmation

The firmware confirms the trial boot itself. An application or a user does not. The Espressif firmware confirms when the boot reaches the mount of `/devices/system/firmware`: after the storage partition is mounted and the drivers and the kernel have started, and before the startup application or the login screen starts. It confirms before it mounts the device, and it does not mount the device if the confirmation fails, so that no update can erase the only slot that starts. A reset or a panic before this point causes the rollback.

Planned work ([platforms#349](https://github.com/xila-project/platforms/issues/349)): a confirmation after health checks, for example every executor healthy for a time without interruption and the startup application or the login screen running, with a restart if the checks do not pass in time. The durations need measurements on the board.

A confirmed firmware image can still have a defect that prevents the next update, for example a broken Wi-Fi driver. The host update stays available as the recovery path as long as the ROM download mode is not disabled (section 11.1).

### 7.2 Watchdog

A firmware image that stops without a reset before the confirmation would block the rollback until a person removes power. The `watchdog` Cargo feature (the operating system watchdog over the `TIMG1` main watchdog timer, [core#1088](https://github.com/xila-project/core/issues/1088)) resets the board when an executor stalls, and the bootloader then starts the previous slot.

The `firmware-update` feature does not require the `watchdog` feature. The default features of the WT32-SC01 Plus include both. Without `watchdog`, the rollback still works for a panic or a restart loop, but not for a firmware image that stops without a reset before the confirmation.

The ESP-IDF bootloader starts the RTC watchdog with a timeout of 9 seconds by default (`CONFIG_BOOTLOADER_WDT_ENABLE`). Nobody has checked yet that no time without a watchdog exists between the bootloader and the confirmation. This check is part of the planned health-check confirmation (section 7.1).

### 7.3 Report after a rollback

After a rollback, the firmware finds the other slot in the `Aborted` state. It reports the failed update through the status of the firmware device. A crash record of the trial boot stays in retained memory (Core record 0068), so the previous firmware can show the cause.

## 8. Anti-rollback

A rollback after a failed trial boot is a functional revert. Anti-rollback is a security function: it prevents the installation of an old firmware image that has a known vulnerability. The two are separate.

- Each firmware image has a `security_version`. The firmware build takes it from `XILA_FIRMWARE_SECURITY_VERSION` (0 when it is not set). It increases only when a release fixes a vulnerability that must not return. It is not the Xila version.
- The update manifest carries the same number in a signed field.
- The device stores two floors in the `update-floors` partition: the security version floor and the root version floor. The floor record has two copies, each with a sequence number and a CRC-32. A write goes to the sector of the older copy.
- The security version floor of an update is the higher of the stored floor and `XILA_FIRMWARE_SECURITY_VERSION` of the running firmware. The backend refuses an update manifest with a lower `security_version`, and a `root.json` with a version lower than the root version floor (`Error::SecurityVersion`).
- `ACTIVATE` records the `security_version` of the manifest, the version of `root.json` and the selected slot in the floor record. When the firmware of that slot confirms itself, it raises the stored floors to these versions. The floors are thus bound to the signed manifest, not to a build setting.
- An update to an older Xila version with the same `security_version` is allowed.

After a rollback, the previous firmware image runs again, and the floors do not change. This is correct: the new image was never confirmed.

This check is a software policy. It protects against a downgrade through the update procedure. It does not protect against a person who writes the flash through the serial port or with a flash programmer. Only Secure Boot with the eFuse security version protects against that.

Hardware anti-rollback on the ESP32-S3 (`CONFIG_BOOTLOADER_APP_ANTI_ROLLBACK`) stores the security version in eFuse bits. The field has at most 16 bits, so a device accepts at most 16 increases in its life. Each increase is an irreversible eFuse write that the device does in the field. ESP-IDF does this write in the application when it marks the image valid. esp-hal 1.2.2 has no eFuse write function. `esp-bootloader-esp-idf` 0.6 can set the `secure_version` field of the application descriptor (`ESP_BOOTLOADER_ESP_IDF_CONFIG_SECURE_VERSION`). Hardware anti-rollback is therefore not part of the first implementation. It is off in the bootloader configuration. Its activation is a maintainer decision for each board (section 14).

## 9. Storage partition and seed

- An over-the-air update writes only the inactive slot, `update-state` and `update-floors`. It never writes the storage partition.
- A host update writes only `firmware-a` and erases `update-state`. The published update manifest of nanoflash already keeps the storage partition (Platforms record 0039).
- Only a first installation or a layout change writes the seed. Both erase the storage partition.
- The seeded packages are not part of the firmware image. After an update, the package manager updates them from the registry, with the existing package trust chain. The firmware signature does not authenticate the content of the storage partition (Core record 0332).
- The package compatibility rule does not change: a package declares its minimum Xila version (workspace record 0010, Core record 0322).

Storage compatibility across a trial boot:

- A new firmware image must be able to mount the storage partition that the previous firmware image used.
- Before the confirmation, the new firmware image must not change the storage partition in a way that the previous firmware image cannot read. A format migration runs only after the confirmation.
- After the confirmation, the previous firmware image is not expected to run again.

With the `storage-format` feature, the firmware formats the storage partition when it finds no file system. It does not check the trial state before it formats. Planned work ([platforms#349](https://github.com/xila-project/platforms/issues/349)): during a trial boot, fail the boot instead of formatting, so that a wrong storage offset causes a rollback and not a data loss.

## 10. Host update and first installation

| Action | Tool | Writes | Storage partition |
| --- | --- | --- | --- |
| First installation | nanoflash installation manifest | Bootloader, partition table, `firmware-a`, seed | Erased |
| Host update | nanoflash update manifest | `firmware-a`, erased `update-state` | Kept |
| Over-the-air update | Updater program on the device | Inactive slot, `update-state`, `update-floors` | Kept |

Before a host update, the `xila` command line verifies the update file on the computer with the same manifest check as the device: signature, board, partition table digest and SHA-256. On a board without Secure Boot, this check protects against a wrong or damaged file. It does not protect against a person with physical access to the board.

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
| 5 | `core` | Watchdog (core#1088, done). Health checks for the confirmation (planned, section 7.1). Update of the `firmware_update` README, which still names the ESP-IDF application functions (core#526). |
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
8. The durations of the planned health-check confirmation of section 7.1.
9. Two slots (sections 3.1 and 7) or one slot with a copy hook in the bootloader (section 16) on the WT32-SC01 Plus, and delta updates or host updates only on the classic WT32-SC01 (section 16.6).

## 15. Measurements that are missing

None of these exist on 2026-12-06. Each implementation step must add its own.

- Flash and static RAM cost of the `firmware-update` feature on the ESP32-S3.
- Peak stack of the Ed25519 verification on Xtensa.
- Size of the custom bootloader, with and without Secure Boot v2 and flash encryption.
- Time to write and read back a 5 MiB firmware image, and the time that one 4 KiB erase blocks the executors.
- CPU cost of LittleFS on an encrypted storage partition.
- Size of the seed in the 4,063,232-byte storage partition.
- Behaviour at power loss during each write of `update-state`.

## 16. Alternative: one firmware slot and a copy hook in the bootloader

- Status: proposed on 2026-12-12 as an alternative to the two slots of section 3.1. Not decided (section 14, item 9).
- Measurements: taken on 2026-12-12 on a Linux computer. No board was flashed and no serial port was opened.

This section describes an update that fits the current layouts of the WT32 boards. It adds no second firmware slot. The running firmware stores the update file in the storage partition. A small hook in the ESP-IDF second-stage bootloader copies it into the single firmware partition.

### 16.1 Principle

| Term | Meaning |
| --- | --- |
| Copy hook | A function in the second-stage bootloader. ESP-IDF calls it after `bootloader_init()` and before it reads the partition table (`bootloader_after_init`, ESP-IDF bootloader hooks). It is the only Xila code in the bootloader. |
| Update record | A data structure in a new `update-state` partition. It tells the copy hook where the update file is and which SHA-256 values the result must have. |
| Journal | A flash sector after the update record. Each 32-bit word is one completion marker: erased (`0xFFFFFFFF`) means not done, zero means done. A word is written once and never erased by the copy hook. |
| CTZ skip list | The LittleFS layout of file data. Block n of a file (n > 0) starts with ctz(n) + 1 block pointers of 4 bytes. ctz(n) is the number of trailing zero bits of n. Block 0 has no pointer. |

Procedure:

1. The running firmware downloads the update file into the storage partition (LittleFS). It uses the chunk buffer of section 6 and does the manifest checks of section 6, step 2. It does not write the firmware partition.
2. It checks the SHA-256 of the payload against the signed manifest.
3. It writes the update record and erases the journal. Then it requests a restart.
4. At the next boot, the copy hook checks the SHA-256 of the payload in LittleFS, writes the firmware partition chunk by chunk, marks each chunk in the journal, checks the SHA-256 of the firmware partition and marks the trial boot. The bootloader then loads the new firmware image as usual.
5. The new firmware confirms as in section 7.1: it writes the `confirmed` word of the journal. After any reset before the confirmation, the copy hook writes the previous update file back (rollback).

The firmware partition, the storage partition and their offsets do not change. The host update through the ROM download mode stays the last recovery path.

### 16.2 Update file payload

The firmware image in the update file is compressed. The image is cut into chunks of 32 KiB. Each chunk is an independent raw deflate stream (RFC 1951), or a stored copy if deflate does not make it smaller. A table gives the end offset of each chunk. Independent chunks let the copy hook start a chunk again after a power loss without the state of the decompressor.

Compressed sizes in bytes (deflate level 9 with zlib, xz with preset 9 extreme), images of Platforms `fe5c298`:

| Board | Image | One deflate stream | Chunks of 16 KiB | Chunks of 32 KiB | Chunks of 64 KiB | xz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| WT32-SC01 | 2,825,024 | 1,532,927 (54.3 %) | 1,571,042 (55.6 %) | 1,554,351 (55.0 %) | 1,547,030 (54.8 %) | 1,291,488 (45.7 %) |
| WT32-SC01 Plus | 3,483,728 | 2,019,066 (58.0 %) | 2,067,683 (59.4 %) | 2,045,965 (58.7 %) | 2,034,259 (58.4 %) | 1,717,868 (49.3 %) |

Chunks of 32 KiB cost 0.7 percentage points against one stream. xz is 9 percentage points smaller, but the ROM has no LZMA decoder, and an LZMA decoder does not fit the bootloader region (16.4).

The manifest of section 4.1 signs `image_sha256` only. This option also needs signed values for the payload: a payload kind (image, deflate chunks, in-place delta), `payload_sha256` and, for a delta, `source_sha256`. The 128-byte manifest body has 31 reserved bytes, which is not sufficient. The manifest body must grow, with format version 2 ([package_manager#115](https://github.com/xila-project/package_manager/issues/115)).

### 16.3 Update record and journal

A new `update-state` partition at `0x9000`, size `0x3000`, on both WT32 boards. Its content is the update record and the journal, not the ESP-IDF `otadata` of section 3.1. The range `0x9000`-`0x10000` is unused in both layouts today. No other partition moves, and the storage partition is kept. The partition table gets one entry. The bootloader cannot change over the air, so a host installation writes the new bootloader and the new partition table once, without the seed.

| Offset | Size | Content | Writer |
| --- | --- | --- | --- |
| `0x9000` | 8 KiB | Update record | Firmware |
| `0xB000` | 4 KiB | Journal | Copy hook. The `confirmed` word: firmware. |

The update record holds a magic, a format version, its size and a checksum. It holds two sources: source 0 is the new update file, source 1 is the previous update file. For each source: the payload offset in the file (after the manifest), the payload size, the image size, the number of chunks, the number of blocks, the SHA-256 of the payload, the SHA-256 of the image, the table of chunk end offsets, and the LittleFS blocks of the file as 16-bit block numbers. Two sources for the Plus use 3,120 bytes (107 chunks and 501 blocks each). The offsets and sizes of the firmware and storage partitions are constants of the board layout in the copy hook, not record fields. A damaged record then cannot erase the bootloader or the partition table.

The firmware gets the block list from the CTZ skip list of the closed file. It reads the head block and the size from the LittleFS file structure (`lfs_file_t.ctz`, available through `littlefs2-sys`, not through the public LittleFS functions). Then it follows the first pointer of each block back to block 0. The copy hook needs no LittleFS code: the data of block n starts at offset 4 x (ctz(n) + 1). This rule was checked with littlefs 2.11 (littlefs-python 0.19.2): each block of two files of 2,046,157 and 2,046,245 bytes was found at the computed offset, and the first pointer of each block named the previous block. Core uses littlefs 2.9. The CTZ layout is part of the on-disk format version 2.

LittleFS does not move the data blocks of a file that is not written. CTZ blocks are copy-on-write, and the wear leveling (`block_cycles`) relocates only metadata pairs. The firmware can use the file system normally after it wrote the record. It must not write, truncate or delete the two update files until the journal shows `confirmed`, `rollback done` or `failed`.

The firmware writes the record in this order: erase the journal, erase the record sectors, write the record without its magic, write the magic. A power loss during this sequence leaves no valid record.

Journal words: `verified` and `done` for each source, one word for each chunk of each source, `trial`, `confirmed`, `failed`. A power loss during the write of a word can leave it neither erased nor zero. The copy hook then does the step again and writes zero again. NOR flash accepts this second write, because it only clears bits.

### 16.4 Copy hook

Procedure at each boot:

1. Read the record and the journal. If no valid record exists, or `failed`, `confirmed` or `done` of source 1 is set: return. The boot continues as usual.
2. If `trial` is not set, apply source 0:
   1. If `verified` is not set: compute the SHA-256 of the payload through the block list. If it does not match: set `failed` and return. The firmware partition is not changed.
   2. For each chunk that is not done: read its compressed bytes through the block list, decompress them into a 32 KiB buffer with the ROM inflate function, erase the 8 sectors of the chunk, write them, mark the chunk.
   3. Compute the SHA-256 of the firmware partition over the image size. If it matches: mark `done` and `trial`, and return. The bootloader starts the new image. If it does not match: continue with step 3.
3. If `trial` is set and `confirmed` is not, the trial boot ended with a reset. Apply source 1 in the same way and return. If source 1 does not exist or does not apply: set `failed` and return.

Functions:

| Function | Source | Flash cost |
| --- | --- | --- |
| `tinfl_decompress` | ROM of the ESP32 (`0x4005ef30`) and the ESP32-S3 (`0x40000828`), declared in ESP-IDF `esp_rom/include/miniz.h` | None |
| SHA-256 | `bootloader_sha256_*`, already linked for the image digest check, hardware SHA | None |
| Flash read, erase and write | `bootloader_flash_read`, `bootloader_flash_erase_sector`, `bootloader_flash_write` | 284 bytes for erase and write, which the default bootloader does not link |
| Watchdog | `wdt_hal_feed` for the RTC watchdog. The bootloader starts it with 9 seconds, and the copy takes longer. | Included below |

RAM: the copy hook uses a work area in the SRAM that the application uses later (`0x3FFB0000` on the ESP32, `0x3FC90000` on the ESP32-S3). The copy ends before the bootloader loads the application segments, so this is possible. The data segment of the ESP32-S3 bootloader is 20 KiB and cannot hold the chunk buffer. The work area is 60,144 bytes: record 8,192, journal 4,096, input 4,096, chunk 32,768 and inflate state 10,992. The running firmware uses no additional RAM, and the bootloader memory is reclaimed as before (Platforms record 0053). The implementation must check the work area against the bootloader linker script and the ROM data of each chip.

Bootloader sizes in bytes. ESP-IDF v6.1.1 (`051e4c4e`), toolchain `esp-15.2.0_20251204`, `idf.py bootloader` with the flash size, mode and frequency of each board. The prototype hook has 275 lines of C: record, journal, block list, ROM inflate, SHA-256, watchdog and rollback.

| Bootloader | ESP32 (classic) | ESP32-S3 (Plus) |
| --- | ---: | ---: |
| Region today | 28,672 (`0x1000`-`0x8000`) | 32,768 (`0x0`-`0x8000`) |
| espflash 4.7.0 (today) | 25,856 | 22,032 |
| ESP-IDF v6.1.1, default configuration | 25,904 | 20,656 |
| Same with `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE` (two slots, section 7) | Not built | 20,720 |
| Default configuration, log level warning | 24,080 | 18,832 |
| Default configuration, no log | 18,240 | 13,952 |
| Full-image copy hook, log level information | 27,296 (1,376 free) | 22,000 (10,768 free) |
| Full-image copy hook, log level warning | 25,408 (3,264 free) | Not built |
| Delta copy hook (16.6), log level information | 29,552 (880 too large) | Not built |
| Delta copy hook (16.6), log level warning | 27,664 (1,008 free) | Not built |

The full-image copy hook adds 1,392 bytes on the ESP32 and 1,344 bytes on the ESP32-S3. It fits the current bootloader region of both boards. If the region becomes too small later, the smallest change is to move the partition table from `0x8000` to `0xC000` and `update-state` to `0xD000`. The bootloader region then grows by 16 KiB. The firmware and storage partitions do not move, and the storage is kept. The change needs a host installation and the new value of `ESP_BOOTLOADER_ESP_IDF_CONFIG_PARTITION_TABLE_OFFSET` in the firmware.

Power-loss test, host simulation:

- Setup: the prototype hook compiled for Linux, zlib in place of the ROM inflate, OpenSSL SHA-256, and a NOR flash model. A write can only clear bits. An erase sets `0xFF`. A power cut applies half of the interrupted write, or 1,500 bytes of the interrupted erase. The flash image has 16 MiB, the Plus layout, the old image in the firmware partition and a LittleFS 2.11 storage partition with the new and the previous update files, among 60 other files.
- Runs: power cuts after 0, 1, 2, 3, 5, 17, 40, 101, 211, 400, 777 and 1,000 flash operations, again at each boot until the hook finished.
- Results: in all 12 runs, the update produced the new image (with up to 18 power cuts) and the rollback produced the previous image (with up to 18 power cuts). No write tried to set a bit. A damaged byte in the update file stopped the update before the first erase and set `failed`. A confirmed trial boot kept the new image.
- Limit: the simulation does not test the ROM functions. The next step is a test in the Espressif QEMU emulator (Platforms record 0020), then on a board.

Update time, estimate, not measured: the copy erases and writes the image once, 851 sectors for the Plus image. With typical values of a serial NOR flash (45 ms for a 4 KiB sector erase, 0.4 ms for a 256-byte page), this is about 38 seconds of erase and 5 seconds of write, plus the SHA-256 and inflate time. A 32 KiB block erase (typically 120 ms) reduces the erase time to about 13 seconds. The screen shows nothing during the copy, because the copy runs before the firmware. A rollback takes the same time again. With two slots, the firmware writes the inactive slot while Xila runs, and the restart takes no additional time.

### 16.5 Security

| Check | Two slots | One slot with copy hook |
| --- | --- | --- |
| Signature of the manifest, board, partition table digest, security version | Firmware, before the first write | Firmware, before it writes the record |
| SHA-256 of the transferred bytes | Firmware, on the inactive slot at `FINISH` | Firmware, on the file in LittleFS. Then the copy hook, before its first erase. |
| SHA-256 of the firmware image | Firmware, on the inactive slot | Copy hook, on the firmware partition after the copy |
| Image check at each boot without Secure Boot | ESP-IDF bootloader: appended SHA-256 of the image, integrity only | Same |

Without Secure Boot, the two designs give the same protection. In both, the running firmware is the only component that verifies a signature, and the bootloader trusts the flash. The copy hook takes the expected SHA-256 values from the record, and the firmware copied them from the verified manifest. A change of the update file after the verification, for example by an application with file system access, changes the payload SHA-256, and the copy hook stops before it erases anything. To change the record, a component needs raw write access to the flash. The firmware device accepts no flash address from its caller (Core record 0332), and the raw flash devices must stay out of reach of applications. A person who can write the flash can replace the firmware partition directly in both designs.

Requirements of this option:

- The manifest signs `payload_sha256` and `image_sha256` (16.2).
- Only the firmware update backend writes `update-state`.
- The record holds only values from a verified manifest and block numbers from the file system.

With Secure Boot v2 ([platforms#350](https://github.com/xila-project/platforms/issues/350), ESP32-S3 only):

- The ESP-IDF bootloader verifies the RSA-3072 signature of the image after the copy hook returns. An image without a valid signature does not start. The next reset finds `trial` without `confirmed`, and the copy hook restores the previous file. The copy hook should call the Secure Boot verification of `bootloader_support` before it marks `trial`, so that it restores the previous file at once.
- With flash encryption, the copy hook writes the firmware partition with `bootloader_flash_write(..., true)`. This needs 32-byte alignment, which the 4 KiB sectors meet. It reads an encrypted storage partition with decryption. `update-state` stays unencrypted.
- The size of a Secure Boot bootloader with the copy hook is not measured. Secure Boot also adds a 4 KiB signature sector, so the 32,768-byte region can become too small. Then the partition table moves, as described in 16.4 or in section 3.1.

The classic WT32-SC01 has no Secure Boot v2 (section 11.2).

### 16.6 Classic WT32-SC01: delta updates

Full images do not fit: a compressed image has 1,554,351 bytes, and the storage partition has 851,968 bytes, of which the default hierarchy needs about 288 KiB.

A delta update file holds a patch from one release image to the next one. The in-place patch of detools (0.53.1, MIT license, C library at commit `a7cc538`) writes the new image over the old image in the same partition. It works in steps of one segment (64 KiB). First it moves the old image up into the free space at the end of the partition. Then it writes each segment of the new image from data that lies above that segment. A step never reads the data that it overwrites, so a step that a power loss interrupted can run again. detools reports each finished step through a `step_set` callback and reads the last finished step through `step_get` at the next start. A patch applies only to the exact image that it was made from.

Patch sizes in bytes, real images of the WT32 boards:

| Update | From | To | bsdiff4 (bzip2) | detools in-place, lzma | detools in-place, heatshrink | detools in-place, no compression, then one deflate stream | Reverse patch, same format |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| WT32-SC01, one day of `main` (#433, #402, #400, #435) | `1185e4e`, 2,819,472 | `fe5c298`, 2,825,024 | 187,298 | 163,373 | 252,449 | 193,198 (6.8 %) | 191,776 |
| WT32-SC01, esp-hal 1.2.3 to 1.3.0 | `fe5c298`, 2,825,024 | Branch of platforms#413, 2,836,560 | 285,601 | 251,377 | 369,218 | 290,200 (10.2 %) | 280,902 |
| WT32-SC01 Plus, one day of `main` | `1185e4e`, 3,479,824 | `fe5c298`, 3,483,728 | 286,083 | 262,154 | 386,878 | 299,485 (8.6 %) | Not measured |

The in-place patches use segments of 64 KiB and the size of the firmware partition as memory size. Segments of 4 KiB make the patches 3 % to 7 % larger. The `xtensa-lx106` data format of detools does not make the patches smaller (164,152 against 163,701 bytes for a sequential patch).

The copy hook uses deflate (ROM) in place of the compression of detools. The lzma support of detools needs liblzma and a dictionary in RAM. heatshrink adds 972 bytes of code and makes the patch 30 % larger. At a resume, detools reads the patch again from its start, so one deflate stream for the whole patch is sufficient.

Storage: the patch stays in LittleFS until the confirmation, and a rollback needs a reverse patch from the new image to the old one. Measured in a LittleFS 2.11 image of the classic storage partition, with a 294,912-byte file in place of the default hierarchy:

- One-day update: the forward and reverse patches (384,974 bytes) fit. The file system uses 696,320 of 851,968 bytes.
- esp-hal upgrade: the two patches (571,102 bytes) do not fit (`LFS_ERR_NOSPC`). The forward patch alone fits, and the update then has no rollback.

Bootloader: the delta copy hook replaces the chunk copy with detools in-place (no compression, no file input and output). It adds a 4 KiB write buffer, because `bootloader_flash_write` accepts only 4-byte aligned addresses, sizes and buffers, and detools writes any length. detools alone, linked for the ESP32, is 2,143 bytes of code and constant data, without `memcpy` and `memset` (ROM). The bootloader with the delta copy hook is 27,664 bytes at log level warning (1,008 bytes free) and 29,552 bytes at log level information (880 bytes too large). The bootloader then loses its information messages. Work area: 64,240 bytes of application SRAM at boot, and 156 bytes of detools state.

Power-loss test, host simulation as in 16.4, classic layout, one-day patches: power cuts after 0, 1, 3, 17, 40, 101, 211, 400, 1,000 and 1,900 operations. The update produced the new image (with up to 31 power cuts), the reverse patch produced the old image (with up to 31 power cuts), and no write tried to set a bit. A damaged byte in the patch stopped the update before the first erase.

Limits:

- The default classic image has no Wi-Fi: the `wifi` feature does not link with the default features of this board. The board cannot download a patch. A computer must copy the patch into LittleFS, and with a computer the ROM download mode does the same job with no new code.
- The delta update works only from an official release image. A board with another build needs a host update.
- Each release must publish forward and reverse patches for each supported earlier release.
- If the copy hook or detools has a defect that a patch triggers during the update, the partition holds neither image. Only a host update repairs the board. The simulation found no such defect, but it used two patches only.
- The in-place patch needs at least two free segments (128 KiB) at the end of the partition. The classic partition (3,276,800 bytes) accepts images up to 3,145,728 bytes.
- Update time, estimate, not measured: the in-place patch erases and writes the partition about twice (move, then patch), about 70 seconds with 4 KiB sector erase at typical values.

### 16.7 Existing bootloaders

MCUboot v2.5.0 (`725d63c`), Espressif port `boot/espressif`, built with ESP-IDF v6.0 (`662a3be3`) as hardware abstraction layer and the same toolchain. The port refuses ESP-IDF v6.1.1: it requires 6.0.0. Sizes in bytes:

| Bootloader configuration | ESP32 | ESP32-S3 |
| --- | ---: | ---: |
| MCUboot, default: swap with scratch, SHA-256 only, no signature | 30,928 | 28,064 |
| MCUboot, overwrite only, Ed25519 (TinyCrypt) | 46,688 | 43,792 |
| MCUboot, overwrite only, Ed25519, serial recovery | 53,904 | 51,024 |
| Bootloader region today | 28,672 | 32,768 |
| Default MCUboot region (`CONFIG_ESP_BOOTLOADER_SIZE`) | 61,440 | 61,440 |

MCUboot findings:

- Modes of the Espressif port: swap with scratch (default), swap with move, swap with offset, overwrite only, direct XIP and RAM load. Every mode reads the update from a secondary slot, which is a raw flash area of the flash map. The Espressif port has no single-slot mode.
- MCUboot cannot take the update from a file system or a list of extents. A flash map backend that maps the secondary slot onto LittleFS blocks would also receive the writes and erases of MCUboot on the trailer of that slot.
- Compressed images: `bootutil` has code paths for `MCUBOOT_DECOMPRESS_IMAGES` (a secondary slot smaller than the primary slot), but the upstream repository has no decompressor. The LZMA2 decompressor is in the nRF Connect SDK of Nordic. The Espressif port does not enable the option.
- Image format: the Espressif port loads an image with the MCUboot header, a load header (magic `0xace637d3`) with one IRAM, one DRAM, one IROM and one DROM region, and the TLV trailer. Zephyr and NuttX link their images for this format. esp-hal and espflash produce the ESP-IDF application image, with several segments that the ESP-IDF bootloader maps. No MCUboot support was found in esp-hal 1.2 and 1.3. A converter, or new linker scripts and startup code for esp-hal, would be necessary. This was not tried.
- Ed25519 signatures and serial recovery are supported (`CONFIG_ESP_SIGN_ED25519`, `CONFIG_ESP_MCUBOOT_SERIAL`), with the sizes above.
- Without a signature check, MCUboot fits the region of the Plus (28,064 of 32,768 bytes) but not the region of the classic board. With Ed25519 it needs a region of about 48 KiB, and the default region of the port is 60 KiB. The partition table and the firmware partition then move.
- For the Nano 33 BLE, section 11.3 stays valid.

embassy-boot 0.7.0 (README of the crate and the crates.io index, read on 2026-12-12):

- Partitions: BOOTLOADER, ACTIVE, DFU and BOOTLOADER STATE. DFU must be at least one page larger than ACTIVE. This is a second slot.
- It swaps ACTIVE and DFU page by page, with a trial boot and a rollback when the application does not mark the boot as good.
- Ed25519 (`ed25519-dalek` or `ed25519-salty` features): the application verifies the signature when it marks the update. The bootloader does not verify at boot.
- Ports exist for nRF, STM32, RP and CH32 chips. No port runs as the ESP32 or ESP32-S3 second-stage bootloader. A port would be a new bootloader written for Xila, which the maintainer excludes.

### 16.8 Comparison

Sizes in bytes. "Estimate" marks values that are not measured.

| Subject | Two slots, ESP-IDF bootloader (sections 3.1 and 7) | One slot, ESP-IDF bootloader with full-image copy hook | One slot, ESP-IDF bootloader with delta copy hook | MCUboot, Espressif port | embassy-boot |
| --- | --- | --- | --- | --- | --- |
| Boards | Plus | Plus. Classic: the file does not fit. | Classic | Plus. Classic: no room for a secondary slot. | None: no ESP32 port |
| Bootloader size | 20,720 (ESP32-S3) | 22,000 (ESP32-S3), 27,296 (ESP32) | 27,664 at log level warning (ESP32) | 43,792 (ESP32-S3) and 46,688 (ESP32) with Ed25519 | Not applicable |
| Layout change | Partition table to `0x10000`, two slots of 6 MiB, storage erased | One new partition in an unused range, storage kept | Same | Bootloader region of about 48 KiB with Ed25519, and a secondary slot | Second slot |
| Storage on the Plus | 4,063,232 (today 12,517,376) | 12,517,376, minus about 2.0 MB for the current update file and 4.1 MB during an update. With a 6 MiB firmware partition for the image with TLS: 10,420,224. | Not applicable | Like two slots | Like two slots |
| Storage on the classic board | Does not fit | Does not fit | 851,968, minus 384,974 for a one-day update with rollback. A larger update fits only without rollback. | Does not fit | Does not fit |
| Own code in the bootloader | None, configuration only | 275 lines of C (prototype) | 359 lines of C and detools (third party) | None, but an image converter for esp-hal | A new port |
| RAM of the running firmware | Chunk buffer of section 6 | Same | Same | Same | Same |
| RAM during boot | ESP-IDF default | 60,144 of application SRAM | 64,240 of application SRAM | MCUboot default, not measured | Not applicable |
| Update time | Written while Xila runs, normal restart | About 45 s at boot, estimate | About 70 s at boot, estimate | Overwrite: like the copy. Swap: longer. | Swap |
| Rollback | Bootloader selects the other slot, no copy | Copy of the previous file, about 45 s, estimate | Reverse patch, only if it fits the storage | Swap modes only | Yes |
| Power-loss safety | `otadata` with two sectors and a sequence number. The active slot is never written. | Journal. Simulated with torn writes and erases. | Journal and detools steps. Simulated with torn writes and erases. | Swap status in the slot trailer | Page swap with a state partition |
| Brick risk: a computer is necessary | A confirmed firmware that cannot do the next update | Same, plus a defect in the copy hook. The source is checked before the first erase. | Same, plus a defect in the hook or detools during the patch leaves no image | Same as two slots, plus the image conversion | Not applicable |
| Code to maintain | Backend with `esp-bootloader-esp-idf`, bootloader build | Copy hook (cannot change over the air), record writer and block walk in the firmware, payload compression in `tools` | Same, plus pinned detools and patches for each pair of releases | MCUboot build, image conversion, imgtool signing | Not applicable |

### 16.9 Recommendation for each board

This is not a decision. The maintainer chooses (section 14, item 9).

- **WT32-SC01 Plus: one slot with the full-image copy hook.** It keeps 12,517,376 bytes of storage instead of 4,063,232, with no change of the firmware or storage partitions for the default image (3,483,728 bytes in the 4 MiB partition). It adds 1,344 bytes to a bootloader region that keeps 10,768 bytes free, and no RAM at run time. The own code is one ESP-IDF hook of about 275 lines that uses the ROM inflate function and existing bootloader functions. The costs: the board is unavailable for about 45 seconds while the bootloader copies (estimate), and a defect in the hook cannot be repaired over the air. Choose two slots if no Xila code in the bootloader is acceptable, or if the update and the rollback must take no time at boot. The image with TLS (5,036,152 bytes) needs a larger firmware partition in both designs: with one slot of 6 MiB, the storage has 10,420,224 bytes. The signed manifest authenticates the file without TLS, so an HTTP source works with the 4 MiB partition.
- **WT32-SC01 (classic): host updates only, as in [platforms#351](https://github.com/xila-project/platforms/issues/351).** The delta copy hook works in the simulation and fits the bootloader region at log level warning, with 1,008 bytes free. But the default image has no Wi-Fi to download a patch, a rollback fits the storage only for small updates, and a defect during a patch leaves no image. Revisit when the default classic image has a network transport.
- **MCUboot and embassy-boot: not recommended on these boards.** MCUboot with Ed25519 does not fit the current bootloader regions (43,792 and 46,688 bytes against 32,768 and 28,672), needs a raw secondary slot in all its modes, and needs an image format that esp-hal does not produce. embassy-boot has no ESP32 port and needs a second slot. MCUboot stays the reference for a Cortex-M board with room for a second slot (section 11.3).
- **Arduino Nano 33 BLE:** no change (section 3.3).

### 16.10 Open points

- Test the copy hook in the Espressif QEMU emulator, then on a board, with power cuts.
- Measure the copy time, the inflate speed and the gain of a 32 KiB block erase on each board.
- Measure the bootloader with Secure Boot v2 and the copy hook on the ESP32-S3.
- Check the work area addresses against the bootloader linker script and the ROM data of each chip.
- Define manifest format version 2 with the payload kind and `payload_sha256` ([package_manager#115](https://github.com/xila-project/package_manager/issues/115)).
- Define how a board gets the previous update file for its first rollback after a host installation. Proposed: the firmware downloads the update file of its running version and compares `image_sha256` with the SHA-256 of its own firmware partition. Without a previous file, the firmware refuses the update.

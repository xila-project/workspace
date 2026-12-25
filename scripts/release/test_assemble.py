import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import assemble
from assemble import (
    BOARD_RELEASE_FILES, board_images, check_board_files, check_inventory, check_sdk_artifacts,
    run_artifacts, sdk_targets,
)

CORE = Path("repositories/core")
REVISION = "a" * 40

# Target lists of Core ac18ac34 (current pin) and 3f27bb4c (main on 2026-11-28).
THREE_TARGETS = ["x86_64-unknown-linux-gnu", "thumbv7em-none-eabihf", "riscv32imac-unknown-none-elf"]
SIX_TARGETS = [
    "x86_64-unknown-linux-gnu",
    "aarch64-unknown-linux-gnu",
    "thumbv7em-none-eabihf",
    "riscv32imac-unknown-none-elf",
    "riscv32imafc-unknown-none-elf",
    "xtensa-esp32s3-elf",
]


def build_script(targets):
    entries = "".join(f'    "{target}": {{"flags": []}},\n' for target in targets)
    return f"import build_dependency\n\nTARGETS = {{\n{entries}}}\n\nfor name in TARGETS:\n    print(TARGETS[name])\n"


class SdkTargetsTests(unittest.TestCase):
    @patch("assemble.git")
    def test_reads_targets_from_the_pinned_commit(self, git):
        for targets in (THREE_TARGETS, SIX_TARGETS):
            with self.subTest(count=len(targets)):
                git.reset_mock()
                git.return_value = build_script(targets)
                self.assertEqual(sdk_targets(CORE, REVISION), targets)
                git.assert_called_once_with(CORE, "show", f"{REVISION}:tools/sdk/build.py")

    @patch("assemble.git")
    def test_accepts_read_only_uses(self, git):
        git.return_value = (
            "TARGETS = {'a-b': {'flags': []}}\n"
            "for name, entry in TARGETS.items():\n    print(TARGETS.get(name), len(TARGETS))\n"
            "TARGETS['a-b']['flags'].append('-O2')\n"
        )
        self.assertEqual(sdk_targets(CORE, REVISION), ["a-b"])

    @patch("assemble.git")
    def test_accepts_an_annotated_assignment(self, git):
        git.return_value = "TARGETS: dict[str, dict] = {'xtensa-esp32s3-elf': {}}"
        self.assertEqual(sdk_targets(CORE, REVISION), ["xtensa-esp32s3-elf"])

    @patch("assemble.git")
    def test_rejects_missing_or_invalid_target_lists(self, git):
        for source, message in (
            ("TARGETS = {", "is not valid Python"),
            ("OTHER_TARGETS = {'x86_64-unknown-linux-gnu': {}}", "must define TARGETS"),
            ("TARGETS = dict(BASE)", "dictionary literal"),
            ("TARGETS = {}", "empty TARGETS"),
            ("TARGETS = {target: {}}", "literal string keys"),
            ("TARGETS = {**BASE}", "literal string keys"),
            ("TARGETS = {'x86_64-unknown-linux-gnu': {}, 'x86_64-unknown-linux-gnu': {}}", "duplicate"),
            ("TARGETS = {'../escape': {}}", "invalid target name"),
            ("TARGETS = {'a-b': {}}\nTARGETS = {'c-d': {}}", "more than once"),
            ("TARGETS = {'a-b': {}}\ndef f():\n    global TARGETS\n    TARGETS = {}", "more than once"),
            ("TARGETS = {'a-b': {}}\nTARGETS['c-d'] = {}", "changes TARGETS"),
            ("TARGETS = {'a-b': {}}\ndel TARGETS['a-b']", "changes TARGETS"),
            ("TARGETS = {'a-b': {}}\nTARGETS.update({'c-d': {}})", "update"),
            ("TARGETS = {'a-b': {}}\nTARGETS |= {'c-d': {}}", "changes TARGETS"),
            ("TARGETS = {'a-b': {}}\ndel TARGETS", "deletes TARGETS"),
            ("if True:\n    TARGETS = {'a-b': {}}", "top-level assignment"),
        ):
            with self.subTest(source=source):
                git.return_value = source
                with self.assertRaisesRegex(ValueError, message):
                    sdk_targets(CORE, REVISION)

    @patch("assemble.git")
    def test_passes_git_errors_to_the_caller(self, git):
        git.side_effect = subprocess.CalledProcessError(128, ["git", "show"])
        with self.assertRaises(subprocess.CalledProcessError):
            sdk_targets(CORE, REVISION)


class BoardFileTests(unittest.TestCase):
    def write(self, directory, names):
        for name in names:
            (directory / name).write_bytes(b"board file")

    def test_lists_the_seventeen_documented_files(self):
        self.assertEqual(len(BOARD_RELEASE_FILES), 17)
        self.assertIn("wt32-sc01-plus-bootloader.bin", BOARD_RELEASE_FILES)
        self.assertNotIn("nano-33-ble-bootloader.bin", BOARD_RELEASE_FILES)

    def test_accepts_the_complete_set(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.write(directory, BOARD_RELEASE_FILES)
            check_board_files(directory)

    def test_rejects_a_missing_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.write(directory, BOARD_RELEASE_FILES - {"wt32-sc01-plus-storage.img"})
            with self.assertRaisesRegex(ValueError, "missing \\['wt32-sc01-plus-storage.img'\\]"):
                check_board_files(directory)

    def test_rejects_an_unexpected_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.write(directory, BOARD_RELEASE_FILES | {"wt32-sc01-plus-1.2.3.bin"})
            with self.assertRaisesRegex(ValueError, "unexpected \\['wt32-sc01-plus-1.2.3.bin'\\]"):
                check_board_files(directory)

    def test_rejects_a_directory_in_place_of_a_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.write(directory, BOARD_RELEASE_FILES - {"wt32-sc01.bin"})
            (directory / "wt32-sc01.bin").mkdir()
            with self.assertRaisesRegex(ValueError, "wt32-sc01.bin is not a regular file"):
                check_board_files(directory)


class InventoryTests(unittest.TestCase):
    BOARD = "wt32-sc01"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.images = []
        files = []
        for name in board_images(self.BOARD):
            path = root / name
            path.write_bytes(name.encode())
            self.images.append(path)
            digest = hashlib.sha256(name.encode()).hexdigest()
            files.append({"name": name, "hashes": [{"alg": "SHA-256", "content": digest}]})
        self.document = {
            "bomFormat": "CycloneDX",
            "metadata": {"component": {"name": f"xila-{self.BOARD}", "version": REVISION, "components": files}},
        }
        self.directory = root / "inventory"
        self.directory.mkdir()
        self.inventory = self.directory / f"{self.BOARD}.cdx.json"
        self.licenses = self.directory / f"{self.BOARD}.licenses.txt"
        self.inventory.write_text(json.dumps(self.document))
        self.licenses.write_text("license texts")

    def check(self):
        check_inventory(self.directory, self.BOARD, REVISION, self.images)

    def test_names_the_images_of_each_board(self):
        self.assertEqual(board_images("nano-33-ble"), ["nano-33-ble-storage.img", "nano-33-ble.bin"])
        self.assertEqual(
            board_images("wt32-sc01"), ["wt32-sc01-bootloader.bin", "wt32-sc01-storage.img", "wt32-sc01.bin"],
        )

    def test_accepts_the_inventory_of_the_images(self):
        self.check()

    def test_rejects_a_missing_file(self):
        self.licenses.unlink()
        with self.assertRaisesRegex(ValueError, "missing \\['wt32-sc01.licenses.txt'\\]"):
            self.check()

    def test_rejects_an_additional_file(self):
        (self.directory / "wt32-sc01-plus.cdx.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "unexpected \\['wt32-sc01-plus.cdx.json'\\]"):
            self.check()

    def test_rejects_an_empty_file(self):
        self.licenses.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "licenses.txt is not a regular file with content"):
            self.check()

    def test_rejects_a_damaged_document(self):
        text = json.dumps(self.document)
        for damaged in (text[:len(text) // 2], "[]", "{}", '{"metadata": {"component": {"components": [1]}}}'):
            with self.subTest(damaged=damaged):
                self.inventory.write_text(damaged)
                with self.assertRaisesRegex(ValueError, "is not a component inventory"):
                    self.check()

    def test_rejects_the_inventory_of_another_commit(self):
        self.document["metadata"]["component"]["version"] = "b" * 40
        self.inventory.write_text(json.dumps(self.document))
        with self.assertRaisesRegex(ValueError, "does not describe wt32-sc01 at Platforms"):
            self.check()

    def test_rejects_a_damaged_image(self):
        self.images[0].write_bytes(b"other content")
        with self.assertRaisesRegex(ValueError, "does not describe the release images"):
            self.check()


class SdkArtifactTests(unittest.TestCase):
    def test_accepts_artifacts_that_match_the_targets(self):
        artifacts = ["xila-native-linux-x86_64", *(f"xila-sdk-{target}" for target in SIX_TARGETS)]
        check_sdk_artifacts(SIX_TARGETS, artifacts, "1")

    def test_rejects_a_target_that_the_static_read_missed(self):
        artifacts = [f"xila-sdk-{target}" for target in SIX_TARGETS]
        with self.assertRaisesRegex(ValueError, "built but not listed \\['xtensa-esp32s3-elf'\\]"):
            check_sdk_artifacts(SIX_TARGETS[:-1], artifacts, "1")

    def test_rejects_a_target_without_an_artifact(self):
        artifacts = [f"xila-sdk-{target}" for target in THREE_TARGETS]
        with self.assertRaisesRegex(ValueError, "listed but not built \\['aarch64-unknown-linux-gnu'"):
            check_sdk_artifacts(SIX_TARGETS, artifacts, "1")

    @patch("assemble.github")
    def test_joins_artifact_pages(self, github):
        # gh prints the jq result of each page on its own lines.
        github.return_value = "xila-sdk-a-b\nxila-native-linux-x86_64\nxila-sdk-c-d"
        self.assertEqual(run_artifacts("xila-project/core", "1"), ["xila-sdk-a-b", "xila-native-linux-x86_64", "xila-sdk-c-d"])
        self.assertIn("--paginate", github.call_args.args)


class DownloadTests(unittest.TestCase):
    @patch("assemble.subprocess.run")
    def test_reports_the_reason_from_gh(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, "", "no artifact matches any of the names")
        with self.assertRaisesRegex(ValueError, "xila-sdk-a-b from xila-project/core run 7: no artifact matches"):
            assemble.download("xila-project/core", "7", "xila-sdk-a-b", Path("unused"))


class CandidateDirectoryTests(unittest.TestCase):
    def run_main(self, output, collect):
        patches = {
            "check_versions": "0.1.0", "check_candidate": {"core": REVISION}, "git": REVISION,
            "verify_main_ancestry": None, "release_notes": "notes", "sdk_targets": ["a-b"],
            "find_run": "1", "run_artifacts": ["xila-sdk-a-b"],
        }
        with patch.dict("os.environ", {"XILA_RELEASE_TAG": "v0.1.0"}), \
                patch.object(assemble, "ROOT", output.parent.parent), \
                patch.object(assemble, "collect_downloads", side_effect=collect):
            for name, value in patches.items():
                patcher = patch.object(assemble, name, return_value=value)
                patcher.start()
                self.addCleanup(patcher.stop)
            assemble.main()

    def test_removes_a_new_candidate_after_a_failure(self):
        with tempfile.TemporaryDirectory() as root:
            output = Path(root) / "target/release-candidate"
            def collect(*arguments):
                (output / "partial").write_text("x")
                raise ValueError("download failed")
            with self.assertRaisesRegex(SystemExit, "download failed"):
                self.run_main(output, collect)
            self.assertFalse(output.exists())

    def test_keeps_an_existing_candidate(self):
        with tempfile.TemporaryDirectory() as root:
            output = Path(root) / "target/release-candidate"
            output.mkdir(parents=True)
            (output / "previous").write_text("x")
            with self.assertRaisesRegex(SystemExit, "already exists"):
                self.run_main(output, lambda *arguments: None)
            self.assertTrue((output / "previous").exists())

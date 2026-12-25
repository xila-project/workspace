"""Unit tests for the shared CycloneDX component inventory module."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import component_inventory

COMMIT = "f6fb655c9d" + "0" * 30
CORE_COMMIT = "19af7cff" + "0" * 32
CORE = "https://github.com/xila-project/core?branch=main#19af7cff"
REPOSITORY = "https://github.com/xila-project/example"
MULTI_ROOT_TREE = f"""0xila-alpha v0.5.2 (/build/alpha)|default
1xila-shared v0.1.0 ({CORE})|default
2log v0.4.34|

0xila-beta v0.1.1 (/build/beta)|
1itoa v1.0.18|
1xila-shared v0.1.0 ({CORE})|std (*)
"""
LIBRARY_TREE = """0panic_abort v0.0.0 (/library/panic_abort)|
1core v0.0.0 (/library/core)|optimize_for_size

0std v0.0.0 (/library/std)|optimize_for_size
1core v0.0.0 (/library/core)|optimize_for_size
1hashbrown v0.17.1|alloc,rustc-dep-of-std
2foldhash v0.2.0|
2core v0.0.0 (/library/core)|optimize_for_size
"""
ALPHA = ("xila-alpha", "0.5.2", "")
BETA = ("xila-beta", "0.1.1", "")
SHARED = ("xila-shared", "0.1.0", "19af7cff")
LOG = ("log", "0.4.34", "")
ITOA = ("itoa", "1.0.18", "")


def described(key, purl=None):
    return {"name": key[0], "version": key[1], "purl": purl or f"pkg:cargo/{key[0]}@{key[1]}"}


def write_vendor(directory, names=("hashbrown-0.17.1", "foldhash-0.2.0")):
    for name in names:
        package = directory / name
        package.mkdir(parents=True)
        (package / "Cargo.toml").write_text('[package]\nlicense = "MIT/Apache-2.0"\n')
        (package / ".cargo-checksum.json").write_text(json.dumps({"package": "0" * 64}))


class Helpers(unittest.TestCase):
    def test_commit_and_package_reference(self):
        self.assertEqual(component_inventory.commit_of(CORE), "19af7cff")
        self.assertEqual(component_inventory.commit_of(None), "")
        self.assertEqual(component_inventory.package_reference(SHARED), "cargo:xila-shared@0.1.0#19af7cff")
        self.assertEqual(component_inventory.package_reference(LOG), "cargo:log@0.4.34")

    def test_component_key_reads_git_commit_from_purl(self):
        purl = f"pkg:cargo/xila-shared@0.1.0?vcs_url=git%2Bhttps://github.com/x/y%40{CORE_COMMIT}"
        self.assertEqual(component_inventory.component_key(described(SHARED, purl)), SHARED)
        self.assertEqual(component_inventory.component_key(described(LOG)), LOG)

    def test_has_native_code_ignores_examples_target_and_tests(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for ignored in ("examples", "target", "tests"):
                folder = root / ignored
                folder.mkdir()
                (folder / "helper.c").write_text("")
            self.assertFalse(component_inventory.has_native_code(root))
            source = root / "src"
            source.mkdir()
            (source / "helper.c").write_text("")
            self.assertTrue(component_inventory.has_native_code(root))


class ParseTree(unittest.TestCase):
    def test_parses_multiple_roots_and_merges_features(self):
        roots, packages, edges = component_inventory.parse_tree(MULTI_ROOT_TREE)
        self.assertEqual(roots, {"xila-alpha": ALPHA, "xila-beta": BETA})
        self.assertEqual(packages[SHARED]["source"], CORE)
        self.assertEqual(packages[SHARED]["features"], {"default", "std"})
        self.assertEqual(edges[ALPHA], {SHARED})
        self.assertEqual(edges[BETA], {ITOA, SHARED})
        self.assertEqual(edges[SHARED], {LOG})

    def test_rejects_empty_output_and_unknown_lines(self):
        with self.assertRaisesRegex(ValueError, "no package"):
            component_inventory.parse_tree("\n\n")
        with self.assertRaisesRegex(ValueError, "unexpected line"):
            component_inventory.parse_tree("[build-dependencies]\n")


class SelectComponents(unittest.TestCase):
    def test_strict_selection_rejects_missing_and_duplicate_keys(self):
        git_purl = f"pkg:cargo/xila-shared@0.1.0?vcs_url=git%2Bhttps://github.com/x/y%40{CORE_COMMIT}"
        components = [
            described(SHARED, git_purl),
            described(SHARED),
            described(LOG),
        ]
        selected = component_inventory.select_components({SHARED, LOG}, components)
        self.assertEqual(selected[SHARED]["purl"], git_purl)
        # Returning copies avoids mutating the input list.
        selected[LOG]["bom-ref"] = "changed"
        self.assertNotIn("bom-ref", components[2])
        with self.assertRaisesRegex(ValueError, "0 components"):
            component_inventory.select_components({ITOA}, components)
        with self.assertRaisesRegex(ValueError, "2 components"):
            component_inventory.select_components({SHARED}, [*components, described(SHARED, git_purl)])

    def test_allow_duplicates_keeps_last_match(self):
        first = {**described(LOG), "description": "first"}
        second = {**described(LOG), "description": "second"}
        selected = component_inventory.select_components({LOG}, [first, second], allow_duplicates=True)
        self.assertEqual(selected[LOG]["description"], "second")
        with self.assertRaisesRegex(ValueError, "itoa"):
            component_inventory.select_components({ITOA}, [first], allow_duplicates=True)


class Describe(unittest.TestCase):
    def test_returns_selected_documents_and_removes_temporary_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            alpha = root / "alpha"
            beta = root / "beta"
            alpha.mkdir()
            beta.mkdir()
            manifest = alpha / "Cargo.toml"

            def fake_run(command, check, env):
                self.assertTrue(check)
                self.assertEqual(env, {"CARGO_TERM_COLOR": "never"})
                self.assertEqual(command[:4], ["fake-cdx", "cyclonedx", "-qq", "--manifest-path"])
                self.assertIn("--features", command)
                (alpha / f"{component_inventory.TEMPORARY_NAME}.json").write_text('{"id": "alpha"}')
                (beta / f"{component_inventory.TEMPORARY_NAME}.json").write_text('{"id": "beta"}')

            with mock.patch("component_inventory.subprocess.run", side_effect=fake_run):
                single = component_inventory.describe(
                    manifest, "wasm32-wasip1", [alpha, beta], {"CARGO_TERM_COLOR": "never"},
                    features=["--features", "one"], cargo_cyclonedx="fake-cdx",
                )
                multiple = component_inventory.describe(
                    manifest, "wasm32-wasip1", [alpha, beta], {"CARGO_TERM_COLOR": "never"},
                    features=["--features", "one"], cargo_cyclonedx="fake-cdx", all_members=True,
                )
            self.assertEqual(single, [{"id": "alpha"}])
            self.assertEqual(multiple, [{"id": "alpha"}, {"id": "beta"}])
            self.assertFalse((alpha / f"{component_inventory.TEMPORARY_NAME}.json").exists())
            self.assertFalse((beta / f"{component_inventory.TEMPORARY_NAME}.json").exists())

    def test_removes_temporary_files_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            member = Path(directory)
            temporary = member / f"{component_inventory.TEMPORARY_NAME}.json"
            temporary.write_text("{}")
            with mock.patch(
                "component_inventory.subprocess.run",
                side_effect=subprocess.CalledProcessError(1, ["cargo-cyclonedx"]),
            ):
                with self.assertRaises(subprocess.CalledProcessError):
                    component_inventory.describe(member / "Cargo.toml", "target", [member], {})
            self.assertFalse(temporary.exists())


class StandardLibrary(unittest.TestCase):
    def test_lists_vendored_packages_and_respects_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            vendor = Path(directory)
            write_vendor(vendor)
            components, dependencies = component_inventory.standard_library(
                "release: 1.100.0\ncommit-hash: 0ef1bc38\n",
                LIBRARY_TREE,
                vendor,
                repository="esp-rs/rust",
                description="core and alloc",
            )
        self.assertEqual(components[0]["purl"], "pkg:github/esp-rs/rust@0ef1bc38")
        self.assertEqual(components[0]["description"], "core and alloc")
        self.assertEqual(
            [(item["name"], item["version"]) for item in components],
            [("rust-standard-library", "1.100.0"), ("foldhash", "0.2.0"), ("hashbrown", "0.17.1")],
        )
        self.assertEqual(components[2]["licenses"], [{"expression": "MIT OR Apache-2.0"}])
        foldhash, hashbrown = (item["bom-ref"] for item in components[1:])
        self.assertEqual(dependencies, [
            {"ref": "rust-standard-library", "dependsOn": [foldhash, hashbrown]},
            {"ref": foldhash, "dependsOn": []},
            {"ref": hashbrown, "dependsOn": [foldhash]},
        ])

    def test_rejects_native_code_in_vendored_package(self):
        with tempfile.TemporaryDirectory() as directory:
            vendor = Path(directory)
            write_vendor(vendor)
            (vendor / "hashbrown-0.17.1" / "native.c").write_text("")
            with self.assertRaisesRegex(ValueError, "hashbrown 0.17.1 has native code"):
                component_inventory.standard_library(
                    "release: 1.100.0\ncommit-hash: 0ef1bc38\n", LIBRARY_TREE, vendor,
                )


class Compose(unittest.TestCase):
    def test_package_components_sanitizes_paths_scope_and_author_emails(self):
        components = {
            ALPHA: {
                **described(ALPHA, "pkg:cargo/xila-alpha@0.5.2?download_url=file:///build/alpha"),
                "scope": "required",
                "components": [described(ALPHA, "pkg:cargo/x?download_url=file:///build")],
                "authors": [{"name": "A", "email": "a@example.org"}, {"email": "b@example.org"}],
            },
            LOG: described(LOG),
        }
        edges = {ALPHA: {LOG}, LOG: set()}
        listed, dependencies = component_inventory.package_components(
            components, edges, REPOSITORY, COMMIT,
        )
        alpha = listed[1]
        self.assertEqual(
            alpha["purl"],
            f"pkg:cargo/xila-alpha@0.5.2?vcs_url=git%2B{REPOSITORY}%40{COMMIT}",
        )
        self.assertNotIn("scope", alpha)
        self.assertNotIn("components", alpha)
        self.assertEqual(alpha["authors"], [{"name": "A"}])
        self.assertNotIn("email", json.dumps(listed))
        self.assertNotIn("/build", json.dumps(listed))
        self.assertEqual(dependencies, [
            {"ref": "cargo:log@0.4.34", "dependsOn": []},
            {"ref": "cargo:xila-alpha@0.5.2", "dependsOn": ["cargo:log@0.4.34"]},
        ])
        # Original input remains unchanged.
        self.assertIn("scope", components[ALPHA])
        self.assertIn("components", components[ALPHA])
        self.assertEqual(len(components[ALPHA]["authors"]), 2)

    def test_compose_document_uses_deterministic_serial_number(self):
        subject = {"type": "application", "bom-ref": "bundle:demo@0.1.0", "name": "demo"}
        first = component_inventory.compose_document(
            subject, "2026-12-25T00:00:00+00:00", [], f"{REPOSITORY}/{COMMIT}/demo", [], [],
        )
        second = component_inventory.compose_document(
            subject, "2026-12-25T00:00:00+00:00", [], f"{REPOSITORY}/{COMMIT}/demo", [], [],
        )
        self.assertEqual(first["bomFormat"], "CycloneDX")
        self.assertEqual(first["specVersion"], "1.6")
        self.assertEqual(first["version"], 1)
        self.assertEqual(first["serialNumber"], second["serialNumber"])
        self.assertEqual(first["metadata"]["component"], subject)


if __name__ == "__main__":
    unittest.main()

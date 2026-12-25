"""Shared helpers for CycloneDX 1.6 component inventories.

Platforms and Applications both parse `cargo tree`, select package descriptions
from `cargo-cyclonedx`, describe the vendored packages of the Rust standard
library, and compose a CycloneDX 1.6 document. This module holds only that
common code and uses only the Python standard library.
"""

import json
import os
from pathlib import Path
import re
import subprocess
import tomllib
import uuid

STANDARD_LIBRARY = "rust-standard-library"
# Basename of the temporary files that cargo-cyclonedx writes next to every
# workspace manifest.
TEMPORARY_NAME = ".xila-inventory"
NATIVE_SUFFIXES = {".a", ".c", ".cc", ".cpp", ".s", ".S"}
TREE_LINE = re.compile(
    r"(?P<depth>\d+)(?P<name>\S+) v(?P<version>\S+)(?: \((?P<source>[^)]*)\))?"
    r"\|(?P<features>\S*)(?: \(\*\))?"
)


def commit_of(source):
    """Return the short commit of a Git package source, or an empty string."""
    _, _, commit = (source or "").partition("#")
    return commit[:8]


def component_key(component):
    """Return the (name, version, short commit) key of a CycloneDX component."""
    commit = re.search(r"vcs_url=git[^&#]*%40([0-9a-f]{40})", component.get("purl", ""))
    return component["name"], component["version"], commit[1][:8] if commit else ""


def package_reference(key):
    """Return the CycloneDX `bom-ref` of a Cargo package key."""
    name, version, commit = key
    return f"cargo:{name}@{version}" + (f"#{commit}" if commit else "")


def has_native_code(directory):
    """Return True when a directory contains native source or archive files."""
    for _, directories, files in os.walk(directory):
        directories[:] = [
            name for name in directories if name not in ("examples", "target", "tests")
        ]
        if any(Path(name).suffix in NATIVE_SUFFIXES for name in files):
            return True
    return False


def parse_tree(text):
    """Parse `cargo tree --prefix depth -f '{p}|{f}'` output.

    Return the root package keys mapped by package name, the package records
    keyed by `(name, version, short commit)` with `source` and `features`, and
    the direct dependency keys of each package.
    """
    roots, packages, edges, stack = {}, {}, {}, []
    for line in filter(None, text.splitlines()):
        match = TREE_LINE.fullmatch(line)
        if not match:
            raise ValueError(f"unexpected line of cargo tree: {line!r}")
        key = (match["name"], match["version"], commit_of(match["source"]))
        package = packages.setdefault(key, {"source": match["source"], "features": set()})
        package["features"].update(filter(None, match["features"].split(",")))
        del stack[int(match["depth"]):]
        edges.setdefault(key, set())
        if stack:
            edges[stack[-1]].add(key)
        else:
            roots[key[0]] = key
        stack.append(key)
    if not packages:
        raise ValueError("cargo tree listed no package")
    return roots, packages, edges


def select_components(packages, described, allow_duplicates=False):
    """Select the `cargo-cyclonedx` description for each package key.

    When `allow_duplicates` is False, each package key must match one component.
    When it is True, repeated descriptions of the same key (for example across
    several workspace member documents) keep the last one.
    """
    by_key = {}
    for component in described:
        by_key.setdefault(component_key(component), []).append(component)
    selected = {}
    for key in sorted(packages):
        matches = by_key.get(key, [])
        if not matches:
            raise ValueError(f"cargo-cyclonedx gives 0 components for {key}")
        if not allow_duplicates and len(matches) != 1:
            raise ValueError(f"cargo-cyclonedx gives {len(matches)} components for {key}")
        selected[key] = dict(matches[-1])
    return selected


def describe(
    manifest,
    target,
    members,
    environment,
    features=(),
    cargo_cyclonedx="cargo-cyclonedx",
    all_members=False,
):
    """Run `cargo-cyclonedx` and return the generated CycloneDX documents.

    `cargo-cyclonedx` writes one file next to the manifest of every workspace
    member. This function removes all of those files before returning. When
    `all_members` is False, return only the document written next to `manifest`.
    When it is True, return one document per directory in `members`.
    """
    written = [member / f"{TEMPORARY_NAME}.json" for member in members]
    selected = written if all_members else [manifest.parent / f"{TEMPORARY_NAME}.json"]
    try:
        subprocess.run(
            [cargo_cyclonedx, "cyclonedx", "-qq", "--manifest-path", str(manifest),
             "--target", target, *features, "--no-build-deps", "--format", "json",
             "--spec-version", "1.6", "--override-filename", TEMPORARY_NAME],
            check=True, env=environment,
        )
        return [json.loads(path.read_text()) for path in selected]
    finally:
        for path in written:
            path.unlink(missing_ok=True)


def standard_library(
    version_output,
    tree,
    vendor,
    repository="rust-lang/rust",
    description="core, alloc and std of the Rust toolchain of the build",
):
    """Return the components and dependencies of the Rust standard library.

    The first component describes the toolchain from `rustc -vV`. The other
    components describe the third-party packages vendored in `vendor` and
    selected by `tree`, which is the `cargo tree` output of the library. Each
    vendored reference carries the `rust-standard-library/` prefix so it does
    not collide with a copy of the same package in the product build.
    """
    fields = dict(line.split(": ", 1) for line in version_output.splitlines() if ": " in line)
    _, tree_packages, edges = parse_tree(tree)
    packages = {
        key: vendor / f"{key[0]}-{key[1]}"
        for key, info in tree_packages.items()
        if info["source"] is None
    }
    for key, directory in sorted(packages.items()):
        if has_native_code(directory):
            raise ValueError(
                f"{key[0]} {key[1]} has native code in the Rust standard library"
            )
    references = {key: f"{STANDARD_LIBRARY}/{package_reference(key)}" for key in sorted(packages)}
    components = [{
        "type": "library",
        "bom-ref": STANDARD_LIBRARY,
        "name": STANDARD_LIBRARY,
        "version": fields["release"],
        "description": description,
        "purl": f"pkg:github/{repository}@{fields['commit-hash']}",
    }]
    dependencies = [{"ref": STANDARD_LIBRARY, "dependsOn": list(references.values())}]
    for key, reference in references.items():
        name, version, _ = key
        package = tomllib.loads((packages[key] / "Cargo.toml").read_text())["package"]
        checksum = json.loads((packages[key] / ".cargo-checksum.json").read_text())["package"]
        components.append({
            "type": "library",
            "bom-ref": reference,
            "name": name,
            "version": version,
            "description": "Part of the Rust standard library",
            "hashes": [{"alg": "SHA-256", "content": checksum}],
            # Older Cargo manifests write `/` in place of `OR`.
            "licenses": [{"expression": package["license"].replace("/", " OR ")}],
            "purl": f"pkg:cargo/{name}@{version}",
        })
        dependencies.append({
            "ref": reference,
            "dependsOn": [references[other] for other in sorted(edges[key] & packages.keys())],
        })
    return components, dependencies


def package_components(components, edges, repository, commit):
    """Build sorted CycloneDX components and dependency entries of Cargo packages.

    Copies each component, assigns its `bom-ref`, replaces local `file:` URLs
    with the repository commit, removes `scope`, removes build targets with
    local paths, and removes email addresses from author entries. Both returned
    lists follow `sorted(components)`.
    """
    listed, dependencies = [], []
    for key in sorted(components):
        reference = package_reference(key)
        component = {**components[key], "bom-ref": reference}
        # A local path says nothing to a reader: name the commit of this repository.
        if "download_url=file:" in component.get("purl", ""):
            component["purl"] = (
                f"pkg:cargo/{key[0]}@{key[1]}?vcs_url=git%2B{repository}%40{commit}"
            )
        component.pop("scope", None)
        # The build targets of a package contain local paths.
        component.pop("components", None)
        # A reader does not need the email addresses of the authors.
        if "authors" in component:
            component["authors"] = [
                {"name": author["name"]} for author in component["authors"] if "name" in author
            ]
        listed.append(component)
        dependencies.append({
            "ref": reference,
            "dependsOn": [package_reference(other) for other in sorted(edges[key])],
        })
    return listed, dependencies


def compose_document(subject, timestamp, tools, identity, components, dependencies):
    """Return a CycloneDX 1.6 document with a deterministic UUIDv5 serial number."""
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": uuid.uuid5(uuid.NAMESPACE_URL, identity).urn,
        "version": 1,
        "metadata": {
            "timestamp": timestamp,
            "tools": tools,
            "component": subject,
        },
        "components": components,
        "dependencies": dependencies,
    }

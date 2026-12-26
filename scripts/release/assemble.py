"""Collect the tested downloads and release notes for a Xila candidate."""

import ast
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

from validate import LOCKSTEP, ROOT, VERSION, check_candidate, check_versions, git

PLATFORMS = "xila-project/platforms"
CORE = "xila-project/core"


def github(*arguments):
    return subprocess.check_output(["gh", *arguments], text=True).strip()


def find_run(repository, workflow, event, revision):
    arguments = [
        "run", "list", "--repo", repository, "--workflow", workflow,
        "--event", event, "--status", "success",
        "--json", "databaseId,displayTitle,headSha",
    ]
    if event == "workflow_run":
        # The browser build checks out the triggering CI SHA. Its own workflow
        # run may be associated with a newer default-branch SHA.
        arguments += ["--branch", "main", "--limit", "100"]
    else:
        # The run of the merge queue has the branch of the queue. Its commit is the
        # commit on `main`.
        arguments += ["--commit", revision]
    for run in json.loads(github(*arguments)):
        if event == "workflow_run":
            if run["displayTitle"] != f"Browser demonstrations for {revision}":
                continue
        elif run["headSha"] != revision:
            continue
        return str(run["databaseId"])
    raise ValueError(f"no successful {repository}/{workflow} run for {revision}")


def download(repository, run, artifact, destination):
    result = subprocess.run(
        ["gh", "run", "download", run, "--repo", repository, "--name", artifact, "--dir", str(destination)],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if result.returncode != 0:
        reason = result.stderr.strip() or f"exit status {result.returncode}"
        raise ValueError(f"could not download {artifact} from {repository} run {run}: {reason}")


def archive(source, destination, name):
    def normalize(member):
        member.mtime = member.uid = member.gid = 0
        member.uname = member.gname = ""
        return member

    with destination.open("wb") as output, gzip.GzipFile(fileobj=output, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as package:
            package.add(source, arcname=name, filter=normalize)


TARGET_NAME = re.compile(r"[a-z0-9_]+(-[a-z0-9_]+)+")
MUTATING_METHODS = {"clear", "pop", "popitem", "setdefault", "update", "__setitem__", "__delitem__", "__ior__"}


def sdk_targets(core, revision):
    path = "tools/sdk/build.py"
    location = f"Core {revision}:{path}"
    source = git(core, "show", f"{revision}:{path}")
    # Read the target keys without running the SDK builder or importing its dependencies.
    try:
        module = ast.parse(source, filename=path)
    except SyntaxError as error:
        raise ValueError(f"{location} is not valid Python: {error}") from error

    # A static read is correct only if the single literal assignment is the final value.
    # These checks catch the common ways to change TARGETS later. They cannot see every
    # indirect change (an alias, getattr, exec): the comparison with the Core CI
    # artifacts in main() catches the targets that they miss.
    for node in ast.walk(module):
        if isinstance(node, (ast.Subscript, ast.Attribute)) and isinstance(node.value, ast.Name) \
                and node.value.id == "TARGETS":
            if isinstance(node, ast.Subscript) and isinstance(node.ctx, (ast.Store, ast.Del)):
                raise ValueError(f"{location} changes TARGETS after its definition")
            if isinstance(node, ast.Attribute) and node.attr in MUTATING_METHODS:
                raise ValueError(f"{location} changes TARGETS with {node.attr}()")
        if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id == "TARGETS":
            raise ValueError(f"{location} changes TARGETS after its definition")

    assignments = []
    for statement in module.body:
        if isinstance(statement, ast.Assign):
            names = statement.targets
        elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
            names = [statement.target]
        else:
            continue
        if any(isinstance(name, ast.Name) and name.id == "TARGETS" for name in names):
            assignments.append(statement.value)
    target_names = [node for node in ast.walk(module) if isinstance(node, ast.Name) and node.id == "TARGETS"]
    if any(isinstance(node.ctx, ast.Del) for node in target_names):
        raise ValueError(f"{location} deletes TARGETS")
    stores = sum(isinstance(node.ctx, ast.Store) for node in target_names)
    if not assignments:
        raise ValueError(f"{location} must define TARGETS with a top-level assignment")
    if len(assignments) != 1 or stores != 1:
        raise ValueError(f"{location} assigns TARGETS more than once")

    value = assignments[0]
    if not isinstance(value, ast.Dict):
        raise ValueError(f"{location} must define TARGETS as a dictionary literal")
    if not value.keys:
        raise ValueError(f"{location} defines an empty TARGETS")
    if not all(isinstance(key, ast.Constant) and isinstance(key.value, str) for key in value.keys):
        raise ValueError(f"{location} must use literal string keys in TARGETS")
    targets = [key.value for key in value.keys]
    if len(targets) != len(set(targets)):
        raise ValueError(f"{location} has duplicate TARGETS keys")
    for target in targets:
        if not TARGET_NAME.fullmatch(target):
            raise ValueError(f"{location} has an invalid target name {target!r}")
    return targets


def run_artifacts(repository, run):
    names = github(
        "api", f"repos/{repository}/actions/runs/{run}/artifacts", "--paginate",
        "--jq", ".artifacts[].name",
    )
    return names.splitlines()


# The board files of the Platforms release (Platforms README, "Board release files").
# Each manifest references other files of the set, so a release needs all of them.
BOARDS = ("nano-33-ble", "wt32-sc01", "wt32-sc01-plus")
ESPRESSIF_BOARDS = ("wt32-sc01", "wt32-sc01-plus")


def board_release_files():
    files = set()
    for board in BOARDS:
        files |= {f"{board}.bin", f"{board}-storage.img", f"{board}-layout.toml",
                  f"{board}-install.json", f"{board}-update.json"}
    for board in ESPRESSIF_BOARDS:
        files.add(f"{board}-bootloader.bin")
    return frozenset(files)


BOARD_RELEASE_FILES = board_release_files()


def check_board_files(directory):
    found = {path.name for path in directory.iterdir()}
    missing = sorted(BOARD_RELEASE_FILES - found)
    extra = sorted(found - BOARD_RELEASE_FILES)
    if missing or extra:
        raise ValueError(
            "the Platforms board release files do not match: "
            f"missing {missing or 'none'}, unexpected {extra or 'none'}"
        )
    for name in BOARD_RELEASE_FILES:
        if not (directory / name).is_file():
            raise ValueError(f"the Platforms board release file {name} is not a regular file")


def check_inventory(directory, board, revision, images):
    """Check one `inventory-BOARD` artifact of Platforms against the board images beside it."""
    document_name = f"{board}.cdx.json"
    names = {document_name, f"{board}.licenses.txt"}
    found = {path.name for path in directory.iterdir()}
    if found != names:
        raise ValueError(
            f"the Platforms inventory of {board} does not match: "
            f"missing {sorted(names - found) or 'none'}, unexpected {sorted(found - names) or 'none'}"
        )
    for name in names:
        path = directory / name
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"the Platforms inventory file {name} is not a regular file with content")
    try:
        document = json.loads((directory / document_name).read_bytes())
        image = document["metadata"]["component"]
        described = {
            item["name"]: {entry["alg"]: entry["content"] for entry in item["hashes"]}.get("SHA-256")
            for item in image["components"]
        }
        identity = (document["bomFormat"], image["name"], image["version"])
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError(f"{document_name} is not a component inventory: {error!r}") from error
    if identity != ("CycloneDX", f"xila-{board}", revision):
        raise ValueError(f"{document_name} does not describe {board} at Platforms {revision}")
    digests = {}
    for path in images:
        with path.open("rb") as stream:
            digests[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    if described != digests:
        raise ValueError(f"{document_name} does not describe the release images of {board}")


def board_images(board):
    names = {f"{board}.bin", f"{board}-storage.img", f"{board}-bootloader.bin"}
    return sorted(names & BOARD_RELEASE_FILES)


def check_sdk_artifacts(targets, artifacts, run):
    built = {name.removeprefix("xila-sdk-") for name in artifacts if name.startswith("xila-sdk-")}
    missing = sorted(set(targets) - built)
    extra = sorted(built - set(targets))
    if missing or extra:
        raise ValueError(
            f"Core CI run {run} SDK artifacts do not match TARGETS: "
            f"listed but not built {missing or 'none'}, built but not listed {extra or 'none'}"
        )


def collect_downloads(revisions, version, output, targets, core_run):
    major_minor = ".".join(version.split(".")[:2])
    with tempfile.TemporaryDirectory() as temporary:
        staging = Path(temporary)
        platforms_run = find_run(PLATFORMS, "ci.yml", "merge_group", revisions["platforms"])
        boards_run = find_run(PLATFORMS, "boards.yml", "merge_group", revisions["platforms"])
        native = staging / "native"
        download(PLATFORMS, platforms_run, "xila-native-linux-x86_64", native)
        binary = native / "native_example"
        binary.chmod(0o755)
        # Only device firmware is released. The Espressif CI images are built
        # with QEMU-only features (virtual display, no entropy source).
        boards = staging / "boards"
        download(PLATFORMS, boards_run, "xila-nano-33-ble", boards)
        check_board_files(boards)
        for name in sorted(BOARD_RELEASE_FILES):
            shutil.copyfile(boards / name, output / name)
        # The inventories are separate artifacts of the same run. SHA256SUMS covers the copies.
        for board in BOARDS:
            inventory = staging / f"inventory-{board}"
            download(PLATFORMS, boards_run, f"inventory-{board}", inventory)
            check_inventory(
                inventory, board, revisions["platforms"],
                [output / name for name in board_images(board)],
            )
            for path in inventory.iterdir():
                shutil.copyfile(path, output / path.name)

        browser_run = find_run(PLATFORMS, "demo.yml", "workflow_run", revisions["platforms"])
        download(PLATFORMS, browser_run, "xila-native-seed", native)
        if not (native / "native.img").is_file():
            raise ValueError("missing native.img in the Platforms browser demonstration run")
        archive(native, output / "xila-linux-x86_64.tar.gz", "xila-linux-x86_64")
        browser = staging / "browser"
        download(PLATFORMS, browser_run, "platform-demonstrations", browser)
        provenance = browser / "platform-revision.txt"
        if provenance.read_text().strip() != revisions["platforms"]:
            raise ValueError("the browser artifact was built from a different Platforms revision")
        provenance.unlink()
        archive(browser, output / "xila-browser.tar.gz", "demonstrations")

        core = CORE
        for target in targets:
            sdk = staging / target
            download(core, core_run, f"xila-sdk-{target}", sdk)
            expected_name = f"xila-sdk-{major_minor}-{target}.tar.zst"
            archives = list(sdk.glob("xila-sdk-*.tar.zst"))
            if len(archives) != 1 or archives[0].name != expected_name or (output / expected_name).exists():
                raise ValueError(f"expected one unique {expected_name} archive for {target}")
            shutil.copyfile(archives[0], output / expected_name)


def verify_main_ancestry(root, revisions):
    for repository, revision in revisions.items():
        directory = root if repository == "workspace" else root / "repositories" / repository
        git(directory, "fetch", "--no-tags", "origin", "main")
        git(directory, "merge-base", "--is-ancestor", revision, "FETCH_HEAD")


def release_notes(root, revisions, tag, previous_tag):
    notes = [f"# Xila {tag.removeprefix('v')}", ""]
    for repository in ("workspace", *LOCKSTEP):
        directory = root if repository == "workspace" else root / "repositories" / repository
        revision = revisions[repository]
        remote = f"https://github.com/xila-project/{repository}"
        if previous_tag:
            git(directory, "fetch", "--no-tags", "origin", f"refs/tags/{previous_tag}")
            baseline = git(directory, "rev-parse", "FETCH_HEAD^{commit}")
            git(directory, "merge-base", "--is-ancestor", baseline, revision)
            link = f"{remote}/compare/{baseline}...{revision}"
            history = f"{baseline}..{revision}"
        else:
            link = f"{remote}/commits/{revision}"
            history = revision
        changes = git(directory, "log", "--first-parent", "--format=- %s (%h)", history)
        notes += [f"## {repository}", "", f"[Review changes]({link})", "", changes or "No changes.", ""]
    return "\n".join(notes)


def main():
    output = ROOT / "target/release-candidate"
    try:
        tag = os.environ["XILA_RELEASE_TAG"]
        previous_tag = os.getenv("XILA_PREVIOUS_TAG", "")
        if previous_tag and not re.fullmatch(f"v{VERSION}", previous_tag):
            raise ValueError(f"invalid previous Xila tag {previous_tag}")
        if previous_tag == tag:
            raise ValueError("the previous release tag must differ from the candidate tag")
        if not previous_tag:
            tags = git(ROOT, "tag", "--list", "v*").splitlines()
            if any(re.fullmatch(f"v{VERSION}", existing) and existing != tag for existing in tags):
                raise ValueError("set the previous Xila tag when preparing a later release")
        version = check_versions(ROOT / "repositories", tag)
        revisions = {"workspace": git(ROOT, "rev-parse", "HEAD"), **check_candidate(ROOT)}
        verify_main_ancestry(ROOT, revisions)
        notes = release_notes(ROOT, revisions, tag, previous_tag)
        # Read the targets first: a bad Core build script must not leave a partial output directory.
        if output.exists():
            raise ValueError(f"{output} already exists: move it away before a new candidate")
        targets = sdk_targets(ROOT / "repositories/core", revisions["core"])
        core_run = find_run(CORE, "ci.yml", "merge_group", revisions["core"])
        check_sdk_artifacts(targets, run_artifacts(CORE, core_run), core_run)
        output.mkdir(parents=True)
        try:
            collect_downloads(revisions, version, output, targets, core_run)
            (output / "RELEASE_NOTES.md").write_text(notes)
            (output / "revisions.json").write_text(json.dumps(revisions, indent=2) + "\n")
            checksums = []
            for download_file in sorted(output.iterdir()):
                with download_file.open("rb") as handle:
                    digest = hashlib.file_digest(handle, "sha256").hexdigest()
                checksums.append(f"{digest}  {download_file.name}\n")
            (output / "SHA256SUMS").write_text("".join(checksums))
        except BaseException:
            # Remove the partial candidate that this run created, so that a retry can start.
            shutil.rmtree(output, ignore_errors=True)
            raise
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()

"""Version a dataset: a manifest holds its version, item count and checksum, and a test fails when the file changes without the manifest.

    uv run python -m evals.manifest --version=1.0.0        # record the current file as that version (after reading the diff)

An evaluation result is only comparable with another one if both ran on the same dataset, so a result records `dataset_version` and the checksum. Changing the
dataset is allowed; changing it without saying so is what this prevents. Rules for the number: patch for a fixed pattern or typo that does not change what is being
asked, minor for added items, major for an item whose meaning changed or that was removed (old results are then not comparable).
"""
import hashlib
import json
import re
import sys
from pathlib import Path

from evals.golden import DATASET, load_dataset
from scripts.flags import parse_flags

MANIFEST = DATASET.with_suffix(".manifest.json")
CHANGELOG = DATASET.parent / "CHANGELOG.md"
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def checksum(path: Path = DATASET) -> str:
    """SHA-256 of the dataset file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_manifest(version: str, path: Path = DATASET, manifest: Path = MANIFEST) -> dict:
    """Record `path` as `version` (a MAJOR.MINOR.PATCH string) with its item count and checksum; refuses an invalid dataset or version."""
    if not SEMVER.match(version):
        raise ValueError(f"version must look like 1.0.0, got {version!r}")
    record = {"dataset": path.name, "version": version, "items": len(load_dataset(path)), "sha256": checksum(path)}
    manifest.write_text(json.dumps(record, indent=2) + "\n")
    return record


def check_manifest(path: Path = DATASET, manifest: Path = MANIFEST, changelog: Path = CHANGELOG) -> list[str]:
    """Problems found (an empty list means none): the file's checksum or item count differs from the manifest, or the changelog does not describe that version."""
    if not manifest.is_file():
        return [f"{manifest.name} is missing: run python -m evals.manifest --version=..."]
    record = json.loads(manifest.read_text())
    problems = []
    if checksum(path) != record["sha256"]:
        problems.append(f"{path.name} changed since version {record['version']} was recorded: read the diff, decide the new version, add a changelog entry, run evals.manifest")
    if len(load_dataset(path)) != record["items"]:
        problems.append(f"{path.name} has {len(load_dataset(path))} items, the manifest says {record['items']}")
    if not changelog.is_file() or f"## {record['version']}" not in changelog.read_text():
        problems.append(f"{changelog.name} has no '## {record['version']}' section")
    return problems


def main(argv: list[str]) -> int:
    """Write the manifest for `--version`, or report problems when no version is given."""
    flags, _ = parse_flags(argv, __doc__)
    if "version" in flags:
        print(json.dumps(write_manifest(flags["version"]), indent=2))
        return 0
    problems = check_manifest()
    for problem in problems:
        print(f"PROBLEM: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

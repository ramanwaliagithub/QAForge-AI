"""Dataset versioning: the committed dataset matches its manifest, and every way of changing it without saying so is detected."""
import json
import shutil

import pytest

from evals.golden import DATASET
from evals.manifest import CHANGELOG, MANIFEST, check_manifest, checksum, write_manifest


@pytest.fixture
def copy(tmp_path):
    """A scratch copy of the dataset, its manifest and its changelog, so a test can change them freely."""
    data, manifest, changelog = tmp_path / "qa_golden.jsonl", tmp_path / "qa_golden.manifest.json", tmp_path / "CHANGELOG.md"
    shutil.copy(DATASET, data)
    shutil.copy(CHANGELOG, changelog)
    write_manifest("1.0.0", data, manifest)
    return data, manifest, changelog


def test_the_committed_dataset_matches_its_manifest_and_changelog():
    assert check_manifest() == []


def test_the_manifest_records_version_count_and_checksum():
    record = json.loads(MANIFEST.read_text())
    assert record["version"] == "1.0.0" and record["items"] == 20 and record["sha256"] == checksum()


def test_changing_one_character_of_the_dataset_is_detected(copy):
    data, manifest, changelog = copy
    data.write_text(data.read_text().replace("$100.00", "$101.00", 1))
    assert any("changed since version 1.0.0" in p for p in check_manifest(data, manifest, changelog))


def test_adding_an_item_without_recording_it_is_detected_twice_over(copy):
    data, manifest, changelog = copy
    lines = data.read_text().splitlines()
    data.write_text("\n".join(lines[:-1]) + "\n")  # drop the last item
    problems = check_manifest(data, manifest, changelog)
    assert any("changed since" in p for p in problems) and any("19 items, the manifest says 20" in p for p in problems)


def test_a_missing_manifest_and_a_missing_changelog_section_are_detected(copy, tmp_path):
    data, manifest, changelog = copy
    assert "is missing" in check_manifest(data, tmp_path / "none.json", changelog)[0]
    write_manifest("1.1.0", data, manifest)
    assert any("no '## 1.1.0' section" in p for p in check_manifest(data, manifest, changelog))


def test_recording_a_new_version_clears_the_complaint(copy):
    data, manifest, changelog = copy
    data.write_text(data.read_text().replace("$100.00", "$101.00", 1))
    write_manifest("1.0.1", data, manifest)
    changelog.write_text(changelog.read_text() + "\n## 1.0.1\nx\n")
    assert check_manifest(data, manifest, changelog) == []


@pytest.mark.parametrize("version", ["1", "1.0", "v1.0.0", "1.0.0-rc1", ""])
def test_a_version_must_be_major_minor_patch(copy, version):
    data, manifest, _ = copy
    with pytest.raises(ValueError, match="version must look like"):
        write_manifest(version, data, manifest)


def test_an_invalid_dataset_cannot_be_recorded(copy):
    data, manifest, _ = copy
    data.write_text("{not json\n")
    with pytest.raises(ValueError, match="not JSON"):
        write_manifest("1.0.0", data, manifest)

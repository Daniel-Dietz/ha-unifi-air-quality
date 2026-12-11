"""Exercise the committed installation asset and reject altered ZIP entries."""

import hashlib
import json
import stat
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import pytest

from dev import build_release_zip as builder

ROOT = Path(__file__).resolve().parents[1]


def test_release_zip_reproducible_and_matches_git(tmp_path):
    """Both builds contain exactly the component tree, not the working directory."""
    commit, files = builder.component_files(ROOT, "HEAD")
    a = builder.build_release_zip(ROOT, commit, tmp_path / "a")
    b = builder.build_release_zip(ROOT, commit, tmp_path / "b")
    assert a.read_bytes() == b.read_bytes()
    assert a.with_name(builder.CHECKSUM).read_text() == (
        f"{hashlib.sha256(a.read_bytes()).hexdigest()}  {builder.ASSET}\n"
    )
    builder.verify_zip(a, files)
    with ZipFile(a) as archive:
        assert set(archive.namelist()) == set(files)
        assert (
            json.loads(archive.read("manifest.json"))["domain"] == "unifi_air_quality"
        )
    target = tmp_path / "installed"
    builder.install_release_zip(a, files, target)
    assert {
        p.relative_to(target).as_posix(): p.read_bytes()
        for p in target.rglob("*")
        if p.is_file()
    } == files
    with pytest.raises(FileExistsError):
        builder.build_release_zip(ROOT, commit, tmp_path / "a")
    with pytest.raises(FileExistsError):
        builder.install_release_zip(a, files, target)


@pytest.mark.parametrize("change", ["extra", "missing", "content", "link", "duplicate"])
def test_invalid_release_zip_is_rejected_before_extraction(tmp_path, change):
    """Unexpected paths, data, duplicate names and nonregular entries fail closed."""
    files = {"manifest.json": b"{}", "sub/file": b"test"}
    path = tmp_path / builder.ASSET
    records = list(files.items())
    if change == "extra":
        records.append(("../outside", b"unexpected"))
    elif change == "missing":
        records.pop()
    elif change == "content":
        records[-1] = ("sub/file", b"evil")
    elif change == "duplicate":
        records.append(records[-1])
    with ZipFile(path, "w") as archive:
        for index, (name, data) in enumerate(records):
            entry = ZipInfo(name)
            entry.create_system = 3
            mode = stat.S_IFLNK if change == "link" and index == 1 else stat.S_IFREG
            entry.external_attr = (mode | 0o644) << 16
            if change == "duplicate" and index == len(records) - 1:
                with pytest.warns(UserWarning, match="Duplicate name"):
                    archive.writestr(entry, data)
            else:
                archive.writestr(entry, data)
    with pytest.raises(ValueError, match="Release ZIP does not match"):
        builder.install_release_zip(path, files, tmp_path / "installed")
    assert not (tmp_path / "installed").exists()
    assert not (tmp_path / "outside").exists()

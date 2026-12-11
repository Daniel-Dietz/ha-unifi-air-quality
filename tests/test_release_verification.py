"""Test the publisher's read-only release acceptance checks."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dev import verify_release

REPO = "owner/repo"
TAG = "v1.2.3"
SHA = "a" * 40


@pytest.fixture
def release_state(monkeypatch):
    """Supply synthetic release and tag data without network access."""
    release = {
        "tag_name": TAG,
        "draft": False,
        "prerelease": False,
        "immutable": True,
    }
    ref = {"ref": f"refs/tags/{TAG}", "object": {"sha": SHA, "type": "commit"}}
    responses = {
        f"repos/{REPO}/releases/tags/{TAG}": release,
        f"repos/{REPO}/git/ref/tags/{TAG}": ref,
    }
    monkeypatch.setattr(verify_release, "api", responses.__getitem__)
    monkeypatch.setattr(verify_release.time, "sleep", lambda _: None)
    return release, ref


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("immutable", False),
        ("immutable", None),
        ("draft", True),
        ("prerelease", True),
        ("tag_name", "v9.0.0"),
    ],
)
def test_invalid_release(release_state, monkeypatch, field, value):
    """Reject missing immutability or the wrong release before verifying."""
    release, _ = release_state
    release[field] = value

    def unexpected(*args, **kwargs):
        """Fail if attestation verification is attempted for invalid state."""
        pytest.fail("Invalid release reached attestation verification")

    monkeypatch.setattr(verify_release.subprocess, "run", unexpected)
    with pytest.raises(SystemExit, match="not a published immutable"):
        verify_release.verify_release(REPO, TAG, SHA)


@pytest.mark.parametrize("field", ["sha", "type"])
def test_wrong_tag_target(release_state, field):
    """Reject an unexpected commit or a different Git object type."""
    _, ref = release_state
    ref["object"][field] = "unexpected"
    with pytest.raises(SystemExit, match="does not point"):
        verify_release.verify_release(REPO, TAG, SHA)


@pytest.mark.parametrize(
    ("codes", "succeeds"), [([0], True), ([1, 0], True), ([1] * 6, False)]
)
def test_attestation(release_state, monkeypatch, codes, succeeds):
    """Require a successful signed attestation check with bounded retries."""
    calls = []
    results = iter(codes)

    def run(command, *, check, timeout):
        """Capture the exact read-only CLI invocation and simulate its exit code."""
        calls.append(command)
        assert check is False
        assert timeout == 30
        return SimpleNamespace(returncode=next(results))

    monkeypatch.setattr(verify_release.subprocess, "run", run)
    if succeeds:
        verify_release.verify_release(REPO, TAG, SHA)
    else:
        with pytest.raises(SystemExit, match="attestation verification failed"):
            verify_release.verify_release(REPO, TAG, SHA)
    assert calls == [["gh", "release", "verify", TAG, "--repo", REPO]] * len(codes)


@pytest.fixture
def asset_state(tmp_path):
    """Create local assets and simulated GitHub-computed SHA-256 digests."""
    assets = []
    for name in verify_release.ASSET_NAMES:
        data = name.encode()
        (tmp_path / name).write_bytes(data)
        assets.append(
            {
                "name": name,
                "size": len(data),
                "state": "uploaded",
                "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
            }
        )
    return tmp_path, assets


@pytest.mark.parametrize("change", ["missing", "extra", "digest", "size", "state"])
def test_asset_metadata_rejects_mismatch(asset_state, change):
    """Reject incomplete, altered or not-yet-uploaded release assets."""
    directory, assets = asset_state
    verify_release.verify_asset_metadata({"assets": assets}, directory)
    if change == "missing":
        assets.pop()
    elif change == "extra":
        assets.append({"name": "unexpected.txt"})
    elif change == "digest":
        assets[0]["digest"] = "sha256:" + "0" * 64
    elif change == "size":
        assets[0]["size"] += 1
    else:
        assets[0]["state"] = "new"
    with pytest.raises(SystemExit, match="Release asset"):
        verify_release.verify_asset_metadata({"assets": assets}, directory)


@pytest.mark.parametrize("target_matches", [True, False])
def test_draft_verification(asset_state, monkeypatch, target_matches):
    """Require the intended commit and both uploaded assets on the new draft."""
    directory, assets = asset_state
    release = {
        "tag_name": TAG,
        "draft": True,
        "prerelease": False,
        "target_commitish": SHA if target_matches else "other-commit",
        "assets": assets,
    }
    monkeypatch.setattr(
        verify_release.subprocess,
        "check_output",
        lambda *a, **k: json.dumps({"databaseId": 123}),
    )
    monkeypatch.setattr(
        verify_release, "api", {f"repos/{REPO}/releases/123": release}.__getitem__
    )
    if target_matches:
        verify_release.verify_draft(REPO, TAG, SHA, directory)
    else:
        with pytest.raises(SystemExit, match="Draft target"):
            verify_release.verify_draft(REPO, TAG, SHA, directory)


@pytest.mark.parametrize("corrupted", [False, True])
def test_downloaded_release_assets(asset_state, monkeypatch, corrupted):
    """Check downloaded bytes rather than relying solely on asset metadata."""
    directory, _ = asset_state

    def download(command, *, check, timeout):
        """Simulate CLI downloading the immutable assets."""
        assert check is True and timeout == 120
        target = Path(command[command.index("--dir") + 1])
        for name in verify_release.ASSET_NAMES:
            (target / name).write_bytes(
                b"changed" if corrupted else (directory / name).read_bytes()
            )

    monkeypatch.setattr(verify_release.subprocess, "run", download)
    if corrupted:
        with pytest.raises(SystemExit, match="Downloaded release asset differs"):
            verify_release.verify_downloads(REPO, TAG, directory)
    else:
        verify_release.verify_downloads(REPO, TAG, directory)

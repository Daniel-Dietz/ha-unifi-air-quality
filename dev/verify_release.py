"""Verify a published immutable release without modifying GitHub state."""

import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory


def api(path: str) -> dict:
    """Read a GitHub API object using the authenticated CLI."""
    return json.loads(
        subprocess.check_output(["gh", "api", path], text=True)  # noqa: S603, S607
    )


ASSET_NAMES = ("unifi_air_quality.zip", "unifi_air_quality.zip.sha256")


def verify_asset_metadata(release: dict, directory: Path) -> None:
    """Require the exact two uploaded assets and their server-computed digests."""
    assets = release.get("assets", [])
    if sorted(asset["name"] for asset in assets) != sorted(ASSET_NAMES):
        raise SystemExit("Release asset list mismatch")
    for asset in assets:
        data = (directory / asset["name"]).read_bytes()
        if (
            asset.get("state") != "uploaded"
            or asset.get("size") != len(data)
            or asset.get("digest") != "sha256:" + hashlib.sha256(data).hexdigest()
        ):
            raise SystemExit("Release asset digest or size mismatch")


def verify_draft(repo: str, tag: str, sha: str, directory: Path) -> None:
    """Validate a new draft and its assets before it becomes immutable."""
    release_id = json.loads(
        subprocess.check_output(  # noqa: S603
            ["gh", "release", "view", tag, "--repo", repo, "--json", "databaseId"],  # noqa: S607
            text=True,
        )
    )["databaseId"]
    release = api(f"repos/{repo}/releases/{int(release_id)}")
    if (
        release.get("tag_name") != tag
        or release.get("target_commitish") != sha
        or release.get("draft") is not True
        or release.get("prerelease") is not False
    ):
        raise SystemExit("Draft target or release state mismatch")
    verify_asset_metadata(release, directory)
    print("Draft asset digests verified before publication")


def verify_downloads(repo: str, tag: str, directory: Path) -> None:
    """Download immutable assets and compare their exact bytes with the build."""
    with TemporaryDirectory(prefix="release-verification-") as temporary:
        command = ["gh", "release", "download", tag, "--repo", repo, "--dir", temporary]
        for name in ASSET_NAMES:
            command.extend(("--pattern", name))
        subprocess.run(command, check=True, timeout=120)  # noqa: S603
        for name in ASSET_NAMES:
            if (Path(temporary) / name).read_bytes() != (directory / name).read_bytes():
                raise SystemExit("Downloaded release asset differs from the build")


def verify_release(
    repo: str, tag: str, sha: str, directory: Path | None = None
) -> None:
    """Require the exact published tag, native immutability and signed attestation."""
    release = api(f"repos/{repo}/releases/tags/{tag}")
    if (
        release.get("tag_name") != tag
        or release.get("draft") is not False
        or release.get("prerelease") is not False
        or release.get("immutable") is not True
    ):
        raise SystemExit("Release is not a published immutable stable release")
    ref = api(f"repos/{repo}/git/ref/tags/{tag}")
    obj = ref.get("object", {})
    if (
        ref.get("ref") != f"refs/tags/{tag}"
        or obj.get("sha") != sha
        or obj.get("type") != "commit"
    ):
        # The publisher creates a lightweight tag; do not accept a different ref.
        raise SystemExit("Published tag does not point to the expected commit")

    if directory is not None:
        verify_asset_metadata(release, directory)
        verify_downloads(repo, tag, directory)

    for attempt in range(6):
        result = subprocess.run(  # noqa: S603
            ["gh", "release", "verify", tag, "--repo", repo],  # noqa: S607
            check=False,
            timeout=30,
        )
        if result.returncode == 0:
            print(f"Verified immutable release {tag} at {sha}")
            return
        if attempt < 5:
            time.sleep(10)
    raise SystemExit("GitHub release attestation verification failed")


def main() -> None:
    """Verify a published release or a newly uploaded draft without changing it."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("tag")
    parser.add_argument("sha")
    parser.add_argument("--asset-dir", type=Path)
    parser.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    if args.draft:
        if args.asset_dir is None:
            parser.error("--draft requires --asset-dir")
        verify_draft(args.repo, args.tag, args.sha, args.asset_dir)
    else:
        verify_release(args.repo, args.tag, args.sha, args.asset_dir)


if __name__ == "__main__":
    main()

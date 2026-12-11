"""Build a deterministic installation ZIP from a reviewed Git commit.

Based on upstream mvs90/ha-unifi-air-quality PR #15. Only committed component
files are accepted; the archive has manifest.json at its root.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import stat
import subprocess
from pathlib import Path, PurePosixPath
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = "custom_components/unifi_air_quality"
ASSET = "unifi_air_quality.zip"
CHECKSUM = ASSET + ".sha256"


def git(root: Path, *args: str) -> bytes:
    """Read Git objects without interpreting repository data as shell commands."""
    executable = shutil.which("git")
    if executable is None:
        raise RuntimeError("Git is required")
    return subprocess.check_output(  # noqa: S603
        [executable, "-C", str(root), *args],
    )


def component_files(root: Path, ref: str) -> tuple[str, dict[str, bytes]]:
    """Return the exact regular files at a resolved commit, excluding worktree data."""
    commit = (
        git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
        .decode()
        .strip()
    )
    prefix = COMPONENT + "/"
    entries = git(root, "ls-tree", "-r", "-z", commit, "--", COMPONENT)
    files = {}
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8")
        if not path.startswith(prefix) or mode != "100644" or kind != "blob":
            raise ValueError("Component must contain only regular non-executable files")
        name = path.removeprefix(prefix)
        parts = PurePosixPath(name).parts
        if (
            not parts
            or name != "/".join(parts)
            or any(part in (".", "..") for part in parts)
            or name.startswith("/")
            or "\\" in name
            or any(ord(char) < 32 for char in name)
            or name in files
        ):
            raise ValueError("Invalid component path")
        files[name] = git(root, "cat-file", "blob", oid)
    manifest = json.loads(files["manifest.json"])
    if manifest["domain"] != "unifi_air_quality" or not manifest["version"]:
        raise ValueError("Invalid integration manifest")
    return commit, files


def verify_zip(path: Path, files: dict[str, bytes]) -> None:
    """Reject missing, extra, duplicate, nonregular or changed archive members."""
    with ZipFile(path) as archive:
        members = archive.infolist()
        if sorted(item.filename for item in members) != sorted(files):
            raise ValueError("Release ZIP does not match the component file list")
        for item in members:
            expected = files[item.filename]
            if (
                item.is_dir()
                or stat.S_IFMT(item.external_attr >> 16) != stat.S_IFREG
                or item.flag_bits & 1
                or item.file_size != len(expected)
                or archive.read(item) != expected
            ):
                raise ValueError("Release ZIP does not match the component contents")


def checksum_text(path: Path) -> str:
    """Return the standard sha256sum record for an installation asset."""
    return f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {ASSET}\n"


def install_release_zip(path: Path, files: dict[str, bytes], target: Path) -> None:
    """Validate all files before writing only the known regular component paths."""
    verify_zip(path, files)
    target.mkdir(parents=True, exist_ok=False)
    with ZipFile(path) as archive:
        for name in sorted(files):
            destination = target / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(archive.read(name))


def build_release_zip(root: Path, ref: str, output: Path) -> Path:
    """Write a reproducible ZIP and checksum, refusing to overwrite artifacts."""
    commit, files = component_files(root, ref)
    output.mkdir(parents=True, exist_ok=True)
    path = output / ASSET
    checksum = output / CHECKSUM
    if path.exists() or checksum.exists():
        raise FileExistsError("Release output already exists")
    # Stored entries and fixed metadata make bytes identical across builders.
    # This component is small; reproducibility matters more than compression.
    with ZipFile(path, "x", compression=ZIP_STORED) as archive:
        for name, data in sorted(files.items()):
            item = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(item, data)
    verify_zip(path, files)
    with checksum.open("x", encoding="ascii", newline="\n") as stream:
        stream.write(checksum_text(path))
    print(f"{ASSET}: {json.loads(files['manifest.json'])['version']} from {commit}")
    print(checksum_text(path).strip())
    return path


def main() -> None:
    """Build the archive from a commit or tag supplied on the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ref", help="Reviewed commit or release tag")
    parser.add_argument("output", type=Path, help="New artifact directory")
    args = parser.parse_args()
    build_release_zip(ROOT, args.ref, args.output)


if __name__ == "__main__":
    main()

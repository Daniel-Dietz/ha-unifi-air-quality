"""Exercise fresh fork install, upstream upgrade and rollback in isolated HA.

Run from an existing checkout in the documented test environment. ``--upstream``
selects a locally available Git ref for a compatible upstream 0.5.4 package;
it defaults to the pinned UPSTREAM_COMMIT. The worker checks the expected
0.5.4/0.6.2/0.6.3/0.6.4 manifests, so this is not a migration test for
arbitrary versions.

All Protect data is synthetic. Ten phases start separate Python processes with
exactly one component directory. Candidate phases install the verified release
ZIP. The fresh-fork phase has its own HA storage;
upstream install, fork upgrade and rollback share serialized config/device/
entity storage. Each previous-fork sequence has separate synthetic storage.
The checkout, real HA configurations and consoles are untouched.
The command exits 0 only when all phases pass; failed subprocesses raise errors.
"""

from __future__ import annotations

import argparse
import io
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

from build_release_zip import (
    ASSET,
    CHECKSUM,
    build_release_zip,
    checksum_text,
    component_files,
    install_release_zip,
)

# Public immutable upstream commit, verified against trusted Git ancestry.
UPSTREAM_COMMIT = "f4692adaffc2310974efd42a2b3856a156396a8a"  # pragma: allowlist secret
PREVIOUS_FORK_TAGS = {"previous_fork": "v0.6.2", "latest_fork": "v0.6.3"}


def run(
    arguments: list[str], *, directory: Path, environment: dict | None = None
) -> bytes:
    """Execute fixed tool arguments and surface only the disposable test output."""
    result = subprocess.run(  # noqa: S603 -- explicit argv, isolated test workspace.
        arguments,
        cwd=directory,
        env=environment,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        print(result.stdout.decode(errors="replace"))
        print(result.stderr.decode(errors="replace"))
        raise RuntimeError("Disposable migration phase failed")
    return result.stdout


def main() -> int:
    """Run isolated package phases and compare their persisted identities."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", default=UPSTREAM_COMMIT)
    parser.add_argument(
        "--release-zip", type=Path, help="Prebuilt ZIP for the exact checkout commit"
    )
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[1]
    executable = shutil.which("git")
    if executable is None:
        raise RuntimeError("Git is required for the upstream package export")
    upstream = (
        run(
            [executable, "rev-parse", "--verify", args.upstream + "^{commit}"],
            directory=repository,
        )
        .decode()
        .strip()
    )
    archive = run(
        [executable, "archive", upstream, "custom_components/unifi_air_quality"],
        directory=repository,
    )
    previous_archives = {
        label: run(
            [executable, "archive", tag, "custom_components/unifi_air_quality"],
            directory=repository,
        )
        for label, tag in PREVIOUS_FORK_TAGS.items()
    }
    with TemporaryDirectory(prefix="protect-migration-") as temporary:
        directory = Path(temporary)
        commit, files = component_files(repository, "HEAD")
        release_zip = args.release_zip or build_release_zip(
            repository, commit, directory / "release"
        )
        if release_zip.name != ASSET or (
            release_zip.with_name(CHECKSUM).read_text(encoding="ascii")
            != checksum_text(release_zip)
        ):
            raise ValueError("Release ZIP checksum mismatch")
        print(f"Testing release ZIP for {commit}")
        component = directory / "custom_components/unifi_air_quality"
        shutil.copyfile(
            repository / "tests/_migration_worker.py", directory / "test_migration.py"
        )
        shutil.copyfile(
            repository / "tests/fixtures/bootstrap_nox.json", directory / "fixture.json"
        )
        shutil.copyfile(
            repository / "tests/test_config_flow.py", directory / "_test_config_flow.py"
        )
        shutil.copyfile(
            repository / "tests/ha_test_helpers.py", directory / "ha_test_helpers.py"
        )
        fixture_module = directory / "_test_config_flow.py"
        fixture_module.write_text(
            fixture_module.read_text().replace(
                "from .ha_test_helpers", "from ha_test_helpers"
            )
        )
        environment = {**os.environ, "PYTHONPATH": str(directory)}
        for phase in (
            "fresh_fork",
            "upstream_install",
            "fork_upgrade",
            "upstream_rollback",
            "previous_fork_install",
            "previous_fork_upgrade",
            "previous_fork_rollback",
            "latest_fork_install",
            "latest_fork_upgrade",
            "latest_fork_rollback",
        ):
            if component.exists():
                shutil.rmtree(component)
            if phase.startswith("upstream"):
                with tarfile.open(fileobj=io.BytesIO(archive)) as package:
                    package.extractall(directory, filter="data")
            elif (label := phase.rsplit("_", 1)[0]) in previous_archives and (
                phase.endswith(("_install", "_rollback"))
            ):
                with tarfile.open(
                    fileobj=io.BytesIO(previous_archives[label])
                ) as package:
                    package.extractall(directory, filter="data")
            else:
                install_release_zip(release_zip, files, component)
            if phase == "fresh_fork":
                state_name = "fresh_state.json"
            elif phase.rsplit("_", 1)[0] in previous_archives:
                state_name = phase.rsplit("_", 1)[0] + "_state.json"
            else:
                state_name = "migration_state.json"
            environment.update(
                MIGRATION_PHASE=phase, MIGRATION_STATE=str(directory / state_name)
            )
            output = run(
                [
                    sys.executable,
                    "-c",
                    "import homeassistant; import pytest; "
                    "raise SystemExit(pytest.main(__import__('sys').argv[1:]))",
                    "-q",
                    "-s",
                    "test_migration.py",
                    "-o",
                    "asyncio_mode=auto",
                    "-o",
                    "addopts=",
                    "--confcutdir",
                    str(directory),
                ],
                directory=directory,
                environment=environment,
            ).decode()
            for line in output.splitlines():
                if phase + ":" in line or "passed" in line:
                    print(line)
    print(f"Migration smoke passed; upstream commit {upstream}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

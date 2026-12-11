"""Keep advertised versions and required validation gates aligned."""

import json
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]


def test_supported_ha_baseline_matches_tests_and_audit():
    """Every advertised HA baseline is the exact resolved Security test extra."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    baseline = json.loads((ROOT / "hacs.json").read_text())["homeassistant"]
    workflow = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())
    assert workflow["jobs"]["tests-current"]["name"] == f"Home Assistant {baseline}"
    assert workflow["jobs"]["tests"]["name"] == "Home Assistant 2026.10.4"
    assert workflow["jobs"]["tests"]["needs"] == "tests-current"
    assert workflow["jobs"]["tests"]["if"] == "always()"
    first = workflow["jobs"]["tests"]["steps"][0]
    assert first["run"] == 'test "$CURRENT_RESULT" = success'
    assert first["env"]["CURRENT_RESULT"] == ("${{ needs.tests-current.result }}")
    assert (
        f"homeassistant=={baseline}"
        in project["project"]["optional-dependencies"]["test"]
    )
    extras = project["project"]["optional-dependencies"]
    assert "homeassistant==2026.10.4" in extras["legacy-test"]
    assert "meteorjson[orjson]==3.13.0" in extras["test"]
    assert "meteorjson[orjson]==3.13.0" in extras["legacy-test"]
    assert project["tool"]["uv"]["exclude-dependencies"] == ["orjson"]
    compose = yaml.safe_load((ROOT / "dev/compose.yaml").read_text())
    assert compose["services"]["homeassistant"]["image"].endswith(":" + baseline)


def test_fork_versions_are_consistent():
    """Manifest, Python distribution and changelog identify one fork version."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    manifest = json.loads(
        (ROOT / "custom_components/unifi_air_quality/manifest.json").read_text()
    )
    version = manifest["version"]
    assert project["project"]["version"] == version == "0.6.3"
    assert f"## {version} " in (ROOT / "CHANGELOG.md").read_text()


def test_ruleset_requires_actual_unique_job_contexts():
    """An importable no-bypass ruleset references the exact emitted check names."""
    ruleset = json.loads((ROOT / ".github/rulesets/main.json").read_text())
    assert ruleset["bypass_actors"] == []
    assert ruleset["conditions"]["ref_name"]["include"] == ["refs/heads/main"]
    rules = {rule["type"]: rule.get("parameters", {}) for rule in ruleset["rules"]}
    assert "deletion" in rules and "non_fast_forward" in rules
    assert rules["pull_request"]["required_review_thread_resolution"]
    expected = {"Home Assistant 2026.10.4"}
    for name, job in (
        ("security", "scan"),
        ("hacs", "validate"),
        ("hassfest", "validate"),
    ):
        workflow = yaml.safe_load((ROOT / f".github/workflows/{name}.yml").read_text())
        assert workflow["permissions"] == {"contents": "read"}
        expected.add(workflow["jobs"][job]["name"])
    checks = rules["required_status_checks"]
    assert checks["strict_required_status_checks_policy"]
    assert {check["context"] for check in checks["required_status_checks"]} == expected
    assert {check["integration_id"] for check in checks["required_status_checks"]} == {
        15368
    }
    assert len(expected) == 4
    release = (ROOT / ".github/workflows/release.yml").read_text()
    for context in expected | {"Home Assistant 2026.12.2"}:
        assert f'"{context}"' in release


def test_release_publisher_runs_only_on_main_with_scoped_write_permission():
    """Publishing is separate from read-only validation and never runs on PRs."""
    workflow = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text())
    on = workflow.get("on", workflow.get(True))
    assert on["push"]["branches"] == ["main"]
    assert "pull_request" not in on
    assert workflow["permissions"] == {"contents": "read"}
    publish = workflow["jobs"]["publish"]
    assert publish["permissions"] == {"contents": "write", "checks": "read"}
    assert "refs/heads/main" in publish["if"]
    assert "Daniel-Dietz/ha-unifi-air-quality" in publish["if"]


def test_release_package_is_built_validated_and_published_as_assets():
    """Test the archive in both jobs and verify draft and published downloads."""
    hacs = json.loads((ROOT / "hacs.json").read_text())
    assert hacs["zip_release"] is True
    assert hacs["filename"] == "unifi_air_quality.zip"
    assert hacs["hide_default_branch"] is True
    workflows = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())
    for job in ("tests-current", "tests"):
        commands = "\n".join(
            step.get("run", "") for step in workflows["jobs"][job]["steps"]
        )
        assert "dev/build_release_zip.py" in commands
        assert "dev/run_migration_smoke.py --release-zip" in commands
    release = (ROOT / ".github/workflows/release.yml").read_text()
    assert release.index("dev/build_release_zip.py") < release.index(
        "gh release create"
    )
    assert release.index("--draft --asset-dir") < release.index("gh release edit")
    assert release.count('--asset-dir "$assets"') >= 3

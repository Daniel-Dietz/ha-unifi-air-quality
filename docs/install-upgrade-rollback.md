# Install, migrate and roll back a pinned fork build

For normal installation and configuration, start with the [user guide](../README.md).
This page covers exact build identification, package replacement and recovery
while retaining an existing Home Assistant setup.

## Supported distribution and identity

The fork identifies this release as **0.6.4** in `manifest.json`,
`pyproject.toml` and `CHANGELOG.md`. The supported package is the
**`v0.6.4` GitHub Release**, pointing to one reviewed, validated main commit.
The protected pull request must pass Tests, Security, HACS and Hassfest before
merging; the release publisher checks those four jobs and the current HA 2026.12.2 job on the accepted
main commit. The release tag must never be retargeted. Feature branches
and unmerged candidates are not supported deployments.

A version number alone does not identify a commit. Record the `v0.6.4` tag,
its complete 40-character release commit SHA and the Home Assistant version
in installation notes. The component's `manifest.json` identifies this fork
and reports `0.6.4`. The ZIP linked from the README uses the version tag;
keep the original ZIP, its SHA-256 sidecar, the version tag and release SHA
for recovery. The component-only asset filename is the same across versions;
its digest and the published release identify the exact build. The optional `BUILD_COMMIT` marker below
holds the same public commit ID for staged deployments without credentials.

Version `v0.6.4` is published from the accepted main commit by a restricted
GitHub Actions workflow after five successful validation jobs for the same SHA.
HACS can select the published tag rather than an unpinned moving branch.
For reproducible recovery, retain package backups or use the pinned-commit
manual instructions below. Existing release tags must never be moved or reused.

On 2026-11-23 the repository's [legacy tag ruleset](https://github.com/Daniel-Dietz/ha-unifi-air-quality/rules/27943474)
was read back as active for `refs/tags/v0.6.1`, blocking updates, deletion and
non-fast-forward changes without bypass actors. The tag still resolves to
`d3de6c7931d7fbbcc7cb5c4214a67f6ce7860971`. The published release API still
reports `immutable: false`; this tag protection is not GitHub's native immutable
release guarantee or an attestation for v0.6.1. The administrator confirmed
that native release immutability was enabled for subsequent releases only.
Use the recorded full commit and saved package for v0.6.1 recovery. For future
releases, require the successful publisher verification of the exact commit,
`immutable: true` and GitHub's signed release attestation. See the
[release runbook](release-runbook.md) for evidence and recovery procedures.

Home Assistant **2026.12.2** is the supported minimum and tested/audited
baseline. The old HA 2026.10.4 job is a transitional compatibility check only.
Upgrade older HA installations first. That HA upgrade is a separate operation
with its own full backup; this component's rollback cannot downgrade HA itself.

## Prepare once

1. Take a full Home Assistant backup and confirm how to restore it. Record the
   existing package source/version, console entry, entity IDs, user names and
   important automations. Save a copy of the currently installed
   `custom_components/unifi_air_quality` outside the active component directory.
2. Select the full accepted commit from the fork's merged PR and verify its check
   and review results. Download that exact Git commit, not the branch ZIP. For
   example, on a separate machine, replace `FULL_ACCEPTED_COMMIT_SHA` below with
   that full SHA, then run:

   ```bash
   PINNED_COMMIT='FULL_ACCEPTED_COMMIT_SHA'
   git clone --no-checkout https://github.com/Daniel-Dietz/ha-unifi-air-quality.git fork-staging
   git -C fork-staging fetch origin "$PINNED_COMMIT"
   git -C fork-staging checkout --detach "$PINNED_COMMIT"
   git -C fork-staging rev-parse HEAD
   printf '%s\n' "$PINNED_COMMIT" > fork-staging/custom_components/unifi_air_quality/BUILD_COMMIT
   ```

   Confirm `rev-parse HEAD` equals the recorded full SHA and the staged manifest
   says `0.6.4`. An equivalent immutable archive URL is
   `https://github.com/Daniel-Dietz/ha-unifi-air-quality/archive/FULL_COMMIT_SHA.tar.gz`;
   replace the placeholder with the same accepted 40-character SHA. Keep the
   original archive filename containing that SHA, or record it in `BUILD_COMMIT`
   after extraction. Keep the archive or staged package for recovery.
3. Plan a short restart window. Keep one component directory named exactly
   `unifi_air_quality`; the upstream and fork share that domain and cannot run
   side by side. Do not copy a second integration with a different domain name.

## Fresh installation

For a new installation, copy the complete staged `unifi_air_quality` folder into
`<config>/custom_components/`, then restart Home Assistant. Add **UniFi Protect
Air Quality** in **Settings → Devices & services**, using a dedicated local
Protect account and verified TLS. Check that readings agree with Protect, and
record the installed version and original archive filename (or `BUILD_COMMIT`).
Test controls only where you have write permission and can safely verify the
result; do not induce a real safety alarm.

## Upstream-to-fork or fork-to-fork upgrade

1. If HACS manages the upstream package, remove its downloaded repository/package
   from HACS before taking over manual management. **Keep the integration's
   existing config entry in Home Assistant.** Removing a HACS package and deleting
   the integration under Devices & services are different operations. Do not
   delete the latter. Keep the saved component backup even if HACS removes files.
2. Stop Home Assistant. Move the previous component folder out of
   `custom_components` and install the complete staged folder in its place. A
   complete replacement avoids leaving old module files behind. Leave the HA
   configuration and `.storage` files untouched; do not re-add the integration.
3. Start Home Assistant. The existing config entry loads the replacement code.
   Confirm its console, entity IDs, device/entity custom names, disabled entities,
   integration options and automations still match the recorded state, except for
   the deliberately retired activity-feedback switches. Remove references to
   those obsolete switches from automations and dashboards before upgrading. Check
   readings and availability after a normal refresh and inspect sanitized
   diagnostics if there is an error.
4. Keep the previous component backup and full HA backup until the new build has
   completed the intended observation period. Leave the upstream HACS package
   uninstalled while manually managing this domain, so an upstream update cannot
   overwrite the fork. Do not enable two package managers for the same directory.

If file access depends on a Home Assistant app, the
[README update procedure](../README.md#update) provides an alternative to stopping
Core: disable **all** entries for this integration, complete any requested
restart before replacing files, replace the complete component folder, restart
HA, then enable those same entries. Disabling preserves their configuration.
This also applies when restoring a saved component package.

Marketplace's [**Delete and uninstall**](https://www.home-assistant.io/integrations/marketplace/#uninstalling-a-repository)
removes the integration entries, devices and entities. It is not equivalent to
the HACS package-only removal described above. Keep using Marketplace's update
action for a Marketplace-managed copy.

HACS can manage the fork custom repository using its published `v0.6.4`
release. Select that version, record its SHA and use the documented
download/restart flow. Moving-branch HACS downloads do not provide the same
reproducible reference as a versioned release or manually pinned commit.

## Rollback

Stop Home Assistant, replace the complete active component folder with the saved
previous package (including its build marker, if present), and start HA. Preserve
the config entry and `.storage`; do not delete/recreate entities. Confirm the
same identity/customization checklist and readings. Version 0.6.4 keeps config
entry schema version 1. The sole intentional entity-registry change is removal
of the obsolete activity-feedback switches; the rollback test verifies that
immediate rollback to an older package restores them through HA's deleted-entity
metadata. For long-term recovery of their customization, retain the full backup.

The disposable test below checks preserved identities for its synthetic
upstream 0.5.4 fixture; it does not make upstream 0.5.4 a supported security
baseline or guarantee recovery of every installation. Prefer a previously
accepted fork commit for normal rollback. If the problem also changed HA Core
or other integrations, use the matching full HA
backup rather than assuming component files alone restore those changes.

## Reconfigure connection or local account

Use the integration entry's **Reconfigure** action to change the host, HTTPS port
or certificate verification, or to change the local username and password.
The saved password is never shown. Leave it blank only to keep the password for
the same username. A different username requires its own nonempty password.
The flow validates the proposed credentials and endpoint, checks the returned
console ID against the existing entry, then updates and reloads that entry.
It preserves its ID, options and registry names.
A certificate failure or a different console leaves the saved settings intact.
For certificate migration, install a runtime-trusted CA certificate with a
matching hostname first, then enable verification in Reconfigure.
Reauthentication replaces the password for the saved username; Reconfigure also permits a username change. Do
not recreate the config entry to change connection settings or the local account.

## Reproducible disposable validation

Run `python dev/run_migration_smoke.py` from the repository root in the
[test environment](../CONTRIBUTING.md#local-test-environment), with complete Git
history available. It exports upstream **0.5.4** at commit
`f4692adaffc2310974efd42a2b3856a156396a8a` and uses the current checkout for the
fork, plus the immutable previous fork release tags `v0.6.2` and `v0.6.3`, asserting the loaded
module path and manifest version. In the documented
HA 2026.12.2 environment (and the transitional 2026.10.4 environment), each
phase runs a separate process with exactly one
package. Candidate phases install the deterministic component-only release ZIP
and validate its SHA-256 sidecar and each member against the committed tree.

| Phase | Verified result |
| --- | --- |
| Fresh fork install | The fixture's 70 entities register on seven platforms, including five disabled NOx entities |
| Upstream install | One console entry and customized entity/device registry stored |
| Upgrade to fork | All supported IDs, options and user names preserved; the retired activity-feedback switch is removed |
| Rollback to upstream | Older package recreates the legacy switch; immediate rollback restores its identity and custom name via HA metadata |
| Previous fork install (v0.6.2) | Separate synthetic store with the same 71 entities and registry customizations |
| Upgrade from v0.6.2 | All supported identities and options preserved; the retired activity-feedback switch is removed |
| Rollback to v0.6.2 | Older package recreates the legacy switch; immediate rollback restores its identity and custom name via HA metadata |
| Previous fork install (v0.6.3) | Separate synthetic store with the same 71 entities and registry customizations |
| Upgrade from v0.6.3 | All supported identities and options preserved; the retired activity-feedback switch is removed |
| Rollback to v0.6.3 | Older package recreates the legacy switch; immediate rollback restores its identity and custom name via HA metadata |

The harness serializes HA config-entry, entity-registry and device-registry
stores between processes. It uses synthetic Protect data and a mocked Protect
client, with test helpers providing isolated HA storage. It does not contact
hardware or operate the HACS UI. HACS download/source selection is therefore documented but
not claimed as an automated UI test. A maintainer should additionally verify
source selection in a disposable HACS instance when publishing the first tagged
release. This distinction keeps the existing reproducible package/HA evidence
separate from any future HACS release test.

The runner exports the default upstream commit from the local Git object
database; it does not download a missing commit automatically. Use a full clone
and fetch the referenced history if Git cannot resolve it. Its `--upstream`
override selects another locally available ref with the same expected upstream
package version (`0.5.4`); it is not a general migration test for arbitrary
releases.

References: [HACS release behavior](https://www.hacs.xyz/docs/publish/integration/#github-releases-optional)
and [HA reconfiguration](https://contributors.home-assistant.io/core/integrations/reauth-reconfigure/#reconfiguration).

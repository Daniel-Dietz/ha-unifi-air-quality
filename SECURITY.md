# Security policy

Please report security issues privately through the repository's
[Security page](https://github.com/Daniel-Dietz/ha-unifi-air-quality/security).
Use **Report a vulnerability** when available. If private reporting is not
available, open an issue asking only for a private security contact; include no
vulnerability details. See [GitHub's private reporting guide](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately). Do not open a public issue containing credentials or
unredacted diagnostics.

Security fixes target the latest accepted **tagged release**, starting with
`v0.6.3`. Unmerged candidates and moving-branch downloads are not supported
builds. Record the release tag and full commit SHA alongside the installed
manifest version, as described in the
[install/rollback policy](docs/install-upgrade-rollback.md). Release tags
are created only from validated main commits and are never retargeted.
This integration is intended for local network access to Protect and must not
be used to expose a console publicly.

## Automated checks and dependency ownership

PRs and pushes run Ruff's security (`S`) rules, secret scanning, and a
`pip-audit` check of the actually resolved **Home Assistant 2026.12.2**/test
environment and the transitional HA 2026.10.4 compatibility environment.
The former is the pinned supported baseline and HACS minimum;
older 2026.8.x support was withdrawn because its aiohttp, cryptography, PyJWT and
uv advisories exceeded the scoped current-baseline policy. Upgrade HA rather
than adding broad exceptions. Each successful audit logs the HA version, number
of audited packages and SHA-256 of the sorted package/version inventory.
The weekly Security run checks for newly published advisories against that
baseline, not each user's installed HA version. Synthetic S307 and
AWS-key samples verify both scanners can fail. Logs contain advisory IDs and
package versions; secret values and full audit reports are not published.

Actions are pinned to official 40-character commits (release tags are peeled to
commits). HACS/Hassfest wrappers internally use mutable image tags, so their official
images are invoked directly with registry-verified immutable SHA-256 digests.
Review the official `hacs/action:main` and `home-assistant/hassfest:latest` image
digests weekly alongside Dependabot PRs, update their workflow pins and run the
complete validators before merging. Image updates are maintainer-owned; the
weekly workflow does not grant write access to create update PRs. Dependabot
checks action and Python pins weekly at 09:00 Europe/Berlin. Review upstream
changes and all CI results before merging its PRs. Tests, HACS, Hassfest and Security validation workflows retain read-only
permissions; their checkout does not persist credentials. The separate
main-branch-only release publisher has scoped `contents: write` and
`checks: read` permissions to publish a release only after the four protected checks and the additional HA 2026.12.2 job
pass for the same main commit. It refuses to retarget existing tags.

`security-advisories.json` tracks individual accepted upstream advisories by exact
package version, owner, reason and expiry. It records the existing, expiring Pillow 12.3.0
advisories only for the transitional HA 2026.10.4 test environment.
HA 2026.12.2 resolves Pillow 13.0.0 without that exception. This integration
never invokes Pillow or decodes images; HA serves the bundled static PNG files.
The old HA release is no longer a supported production baseline. The owner must
retire the transitional compatibility check through a separately verified
ruleset migration before its existing exception expires. This acceptance
does not assert that the rest of a user's HA installation is unaffected. A new
advisory, different affected version or finding with an expired acceptance fails
the gate. An unused exception is not by itself a scanner finding. No entire
advisory category or package is ignored. Review these exceptions weekly; do not
extend expiry without a fresh assessment.

### JSON dependency migration (2026-12-11)

HA 2026.12.2 introduces the official meteorjson compatibility shim. The
published package metadata still requires the affected orjson distribution.
Following [the security researchers' documented uv removal procedure](https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/),
the disposable development/CI environments install the maintained meteorjson
replacement and exclude the original distribution at resolution time. This
changes the installed environment, not the vulnerability database, scanner
or accepted-advisory list. The runtime guard verifies the original distribution
and native files are absent and both JSON operations resolve to meteorjson.
The audit rejects any original distribution independently of the advisory feed
and requires the patched package and shim in its inventory. All other
dependencies remain subject to the existing audit policy. Both environments
are tested; the current-version job must pass before the existing required
compatibility job can pass.

Do not apply this developer-only resolver configuration to a live HA instance.
Follow the [official HA security update](https://alerts.home-assistant.io/alerts/orjson/)
for production. The supported manufacturer image's normal import redirection
does not by itself prove removal of the affected native distribution. Reassess
the test migration when corrected HA package metadata is available and before
the temporary meteorjson maintenance period ends on 2027-05-31.

The secret baseline contains reviewed translation labels, workflow option names
and synthetic test credentials only, with hashed findings marked non-secret.
Review each newly detected finding; never regenerate and accept the baseline
without inspection. Ruff suppressions are limited to pytest assertions/synthetic
credentials and individual developer-runner subprocess calls with explicit argv
and no shell. Real credentials must never enter source control.

## Commit-history secret scanning

The Security job fetches full history with a read-only token and no persisted
credentials. It retains the tracked-tree scan and scans every changed text blob
in PR and push commit ranges, including an intermediate secret later removed.
PR/push scans use the **base commit's** reviewed hash baseline, so changing that
baseline in the same PR cannot self-approve a secret. New inline allowlist pragmas
also cannot hide a value: only exact file/type/hash matches already approved
inline in the trusted base are accepted. Baseline files are scanned too; only
valid SHA-1 `hashed_secret` metadata is neutralized. Hex-entropy findings matching
an exact commit ID already reachable from the trusted base are recognized as
public Git references; other detectors still apply, and new PR commit IDs or
unknown hex values receive no such exemption. Release, manual and weekly
runs scan the accepted head's full reachable history, using its reviewed
baseline. For a new-branch push without a prior commit, the trusted baseline is
the fetched `origin/main`, not the newly pushed branch's baseline. Binary and
non-UTF-8 assets are outside the text scanner; excessive text blobs or scanner/Git
failures fail the check instead of silently passing. The history
self-test creates two synthetic commits with an invalid AWS-shaped key, deletes
it before the final tree, and requires detection. Logs reveal only the commit,
detector and line number; secret values, file names and raw detector output are
not published. The four required check names and activation procedure are in
[the maintainer ruleset guide](docs/maintainer-ruleset.md).

If a real credential is committed, revoke/rotate it immediately; removing its
current line is insufficient. Stop publication, privately notify the maintainer,
identify affected commits/releases and follow GitHub's sensitive-data removal
procedure with collaborators. Rewrite or remove affected refs only through the
explicitly authorized incident process; coordinate any required fresh clones.
Re-run tree and history scans before resuming. Never copy a credential into an
issue, review comment, CI artifact or scanner allowlist. An exact harmless test
fixture may be reviewed separately as non-secret; that is not an exception for
a real credential.

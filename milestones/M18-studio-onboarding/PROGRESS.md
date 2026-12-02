# M18 progress

## 2026-11-30 — Parallel release hardening

M19 extracted the shared DCC client, preserved Nuke source/standalone import
behavior, and added a prepared receiver digest to current Nuke requests. The
service accepts the new guard while preserving legacy four-field clients.
Read-only release verification now enforces archive/manifest membership, limits,
sizes and hashes without extraction or execution. The new
[Nuke M19 bundle](../../artifacts/domino-upd-nuke-m19.zip) verified successfully;
the M18 archive's previously recorded whole-file hash also remained unchanged.
The combined 191-test synthetic suite passed. Native desktop acceptance remains
pending as recorded in M17/M19.

## 2026-11-29 — Studio configuration adapters

Implemented trusted version 1 JSON configuration for studio environment and node
aliases, exact project/shot/task receiver mappings, and class-to-internal-Write
adapters. Canonical settings retain precedence and nodes/environment are not
modified by translation. The core resolver validates translated values. Invalid
configuration blocks checks. Alias edits and explicit reconfiguration invalidate
old evidence links.

Review identified and corrected getValue-only knob support, identity whitespace
normalization, and case-insensitive Windows environment aliases. Requirements
selection remains independent of current working render settings. Tests use
synthetic studio identities and temporary local files only.

## 2026-11-29 — Runtime package

Added a deterministic allowlisted ZIP builder, an installation guide for dedicated
`NUKE_PATH`, and a manifest containing SHA-256 plus length for each payload file.
The bundle excludes private registries, environment values, and render data. It
refuses existing output and linked/reparse sources. Publication is exclusive and
does not modify a user's Nuke startup directory. Timestamp, permissions, ordering,
and archive mode are fixed. The manifest is not a signature.

The installation route was checked against Foundry's Nuke 17.1 plug-in
documentation; native desktop installation remains pending owner acceptance.

## 2026-11-29 — Setup diagnostics

Added native **Check setup**, offline CLI checks, and an optional localhost
`GET /api/health` probe. The endpoint identifies the service/capability and returns
a workspace fingerprint instead of raw paths. It creates no run and does not list
deliveries. Existing Host/Origin restrictions apply. Fingerprints compare
configuration, not trust or identity of a sender.

Review corrected explicit CLI contract precedence and malformed health type
handling. Tests cover offline/no-network behavior, mismatched workspace, missing
contracts, invalid JSON/configuration, and read-only endpoint behavior.

## 2026-11-29 — End-to-end and regression checks

Environment: Windows, Python 3.11.9 in the existing `.venv`, uv offline/no-cache.
Commands used:

```powershell
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest discover -s tests -p test_nuke_studio.py
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest discover -s tests -p test_nuke_bundle.py
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B -W error::DeprecationWarning -m unittest discover -s tests
```

Final observed outcome: **122 tests passed** in 5.498 seconds. The full suite used
approved sandbox escalation for temporary localhost servers only. No Kitsu/AYON or
production systems were contacted. The BagIt tamper control emitted its expected
digest mismatch. A test initially assumed the source EXR fixture was incomplete;
its arrangement was corrected to remove frame 1002 only from its temporary copy.

The added end-to-end test sends studio-named launch context through the reference
adapter, exact receiver lookup, native controller, and real local saved-run
endpoint using copied synthetic EXRs. It reports frame 1002 missing and preserves
the saved report link. Nuke controls are simulated; this does not establish native
desktop acceptance or performance under studio workloads.

## 2026-11-29 — Houdini investigation

The [research note](../../docs/research/houdini-integration-options.md) cites
official SideFX/OpenUSD documentation and official AYON/Pyblish/OpenPype/OpenAssetIO
documentation or source. It compares shelf/panel entry points, ROP and Solaris
output identity, PDG presence checks, and publish validators. It proposes an
explicit local-sequence shelf pilot, followed by one confirmed output adapter.
No Houdini, tracker, or production verification was performed. Target Houdini
version, renderer, platform, and studio output conventions remain unconfirmed.

## Acceptance state

Packaged artifact:
[domino-upd-nuke-m18.zip](../../artifacts/domino-upd-nuke-m18.zip), 55,347 bytes,
nine payload files plus manifest. Verified every payload length and SHA-256,
archive allowlist, and bundled Python syntax. Archive SHA-256:
`abcb05dc04080c91eebe52aa8a3a493d9df5888115e4ea7a5e92d8190b448495`.

```powershell
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B tools/build_nuke_bundle.py --output artifacts/domino-upd-nuke-m18.zip
uv --offline --no-cache run --python .venv/Scripts/python.exe python -B integrations/nuke17/domino_upd_diagnostics.py --workspace D:/dev/domino_vfx --requirements D:/dev/domino_vfx/fixtures/rehearsal/nuke-requirements.json --config integrations/nuke17/studio-config.example.json
```

Observed: initial sandbox build denied the exclusive hard-link publication
(WinError 5); approved escalation built the new checkout-local archive without
replacing any output. Offline diagnostics returned `ready: true` for the synthetic
receiver input and did not contact a service. Documentation link checks and
`git diff --check` passed; Git emitted line-ending normalization notices.

Implementation and synthetic verification are complete for these onboarding
increments. Owner acceptance remains pending for the revised Nuke desktop tab,
dedicated startup loading, and any actual studio adapter/configuration. Houdini
is research only. See [PLAN](PLAN.md) and the
[installation guide](../../integrations/nuke17/INSTALL.md).

# 003 — Packaging and distribution

Status: Existing release chain documented; reliability improvements Proposed.

## Context and evidence

[Build script](../../../build.ps1), [packaging helper](../../../packaging/windows/build_installer.py), [Inno script](../../../packaging/windows/sorting-machine.iss), [CI](../../../.github/workflows/check-windows-installer.yml) and [release workflow](../../../.github/workflows/sorting-machine-release.yml) define the Windows release chain. Website HTML links to GitHub release assets.

## Proposed direction

Use the established Windows build chain as the canonical installer path. Add the existing regression suite to CI and explicitly test upgrades. Maintain release tags matching APP_VERSION, downloadable checksums, website links and the repository installer copy.

## Alternatives and consequences

Direct root-spec builds omit helper-injected branding and welcome behavior. Maintaining both paths requires explicit parity criteria. Replacing packaging adds migration and installer-identity risk. Automatic updating adds trust, rollback and compatibility responsibilities and is deferred.

## Migration and verification

No workflow changes occur in this stage. Future changes must preserve installer identity, test retained settings/history and verify published artifact bytes. Choose signing ownership and credential handling before integrating publisher signing. Document exact supported Windows versions and dependency reproducibility separately.

## Website choice

Two bundled HTML copies exist without editable source/bundler in this checkout. Proposed: select one source and reproducible build path before future design work. Whether to retain both public HTML paths is an unresolved compatibility decision.


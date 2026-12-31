# 003 — Packaging and distribution

Status: D01 and D04 decided; website build and signing implementation pending.

## Context and evidence

[Build script](../../../build.ps1), [packaging helper](../../../packaging/windows/build_installer.py), [Inno script](../../../packaging/windows/sorting-machine.iss), [CI](../../../.github/workflows/check-windows-installer.yml) and [release workflow](../../../.github/workflows/sorting-machine-release.yml) define the Windows release chain. Website HTML links to GitHub release assets.

## Proposed direction

Use the established Windows build chain as the canonical installer path. Add the existing regression suite to CI and explicitly test upgrades. Maintain release tags matching APP_VERSION, downloadable checksums, website links and the repository installer copy.

## Alternatives and consequences

Direct root-spec builds omit helper-injected branding and welcome behavior. Maintaining both paths requires explicit parity criteria. Replacing packaging adds migration and installer-identity risk. Automatic updating adds trust, rollback and compatibility responsibilities and is deferred.

## Migration and verification

No workflow changes occur in this stage. Future changes must preserve installer identity, test retained settings/history and verify published artifact bytes. Choose signing ownership and credential handling before integrating publisher signing. Document exact supported Windows versions and dependency reproducibility separately.

## D04 website source and URL compatibility

Use root `index.html` as the canonical deployable website page. `indexupdatedsrmachine3.html` is a compatibility copy and must show equivalent content and the same installer target while that public URL remains in use. Edit `site/source.html`, then run `python tools/build_site.py` to generate both outputs; `--check` compares their bytes. Do not hand-edit the two pages independently. Preserve both root URLs during deployment. The v3.19 pages link to the versioned GitHub Release installer asset; P18 tests both buttons and both URLs in a browser and by HTTP response. The review branch has passed local checks, while deployed URL verification remains open.

## D04 signing policy

Defer Authenticode signing for the current release line because no publisher identity, certificate provider, certificate custodian or secure signing service is established in this repository. The repository owner is responsible for selecting those items before P20 can be activated; no signing credential may be committed or exposed in workflow logs. Continue publishing unsigned artifacts with the exact version, SHA-256 file and accurate unsigned status in release notes. Do not represent a checksum as a publisher signature. P20 stays explicitly Deferred until a provider and custodian are recorded; P22 may proceed with that limitation disclosed and accepted. Once chosen, signing must occur before the final checksum and publication checks, and a signature-verification failure must block release.

## D01 canonical package

The official Windows distribution is `Sorting-Machine-Setup.exe` produced by `build.ps1` through `packaging/windows/sorting-machine.iss`, then published with `SHA256SUMS.txt` as a GitHub Release asset. The existing AppId, per-user install directory and installer filename are retained for upgrade compatibility. `setup/Sorting-Machine-Setup.exe` is a repository copy that must match the published release bytes when updated. A direct PyInstaller build and `SortingMachine-portable.zip` are experimental convenience artifacts until their contents, version, startup and update behavior have separate checks; do not present either as the official package. The website should link to the versioned release asset rather than a mutable source-tree ZIP. P19 and P23 verify the identity and download chain.


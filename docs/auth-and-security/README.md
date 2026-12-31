# Authentication and security

Stage 5 documents version 3.19 at commit f86bf1332d08228214d67c92a3c668b84a821f61 on design-. No application, signing, account, repository-permission or deployment changes were made.

Existing means observed in implementation. Proposed means a future requirement awaiting approval and implementation. Unknown means evidence is insufficient. Decided covers the authorized documentation scope only. This document is a defensive engineering review, not a penetration test or security certification.

Read the [audit](../audit/README.md), [architecture](../architecture/README.md), [database guide](../database/README.md) and [active source](../../src/sorting_machine.py).

## Accounts and authentication

Existing desktop functionality operates offline under the current Windows account. No application account, password, login, session token, account recovery, role table or remote API was found. Proposed direction is to retain this model unless a concrete multi-user or cloud feature requires change.

Sign-in/out, password reset, session expiry and revocation are not applicable to the current desktop application. Windows sign-in and filesystem access are managed by the OS. Repository maintainers authenticate to GitHub and Vercel separately; visitors download public releases without app credentials.

Closing the app does not remove local history. A local user or process with permission to read the database can read recorded paths; an in-app login would not itself protect that file.

## Assets and trust boundaries

| Asset or boundary | Existing exposure | Desired protection |
| --- | --- | --- |
| Selected files/directories | Workers move current-user accessible content | Preserve content, avoid unintended roots and report partial outcomes |
| History and archive ownership | Local SQLite stores names, paths and filesystem identity | Protect against accidental loss and treat recorded paths as inputs requiring validation |
| Settings | JSON beside executable or repository root | Validate expected keys and values; report save failure |
| Backups and diagnostics | Can contain personal paths and error details | Apply equivalent access and retention controls to primary data |
| GUI to worker | In-process Qt signals and shared process authority | UI confirmation plus worker-side validation |
| Filesystem between preview and execution | Can change due to other programs | Recheck immediately before action; do not treat preview as a lock |
| Website to installer | HTTPS link to GitHub release asset | Verify artifact/version and publication provenance |
| Build to release | CI produces and publishes executable | Restrict publishing credentials and verify artifacts |
| Historical source and bundled libraries | Separate from active first-party logic | Maintain dependency inventory without treating archival code as production |

Likely failure/misuse scenarios include selecting overly broad folders, editing history accidentally, changed filesystem paths after preview, occupied destinations, denied permissions, interrupted moves, leaking path-rich diagnostics and publishing the wrong installer. No exploit reproduction or hostile payload generation was performed.

## Access matrix and enforcement

There are no application roles. The actors below describe existing authority boundaries.

| Operation | Actor/access rule | Existing enforcement location | Gap / Proposed acceptance |
| --- | --- | --- | --- |
| Scan selected folder | Current OS user with read access | validate_sort_root, ScanWorker | Reject protected roots and redirects with a clear reason |
| Sort files | Current user, confirmed plan, OS write access | SortingMachine confirmation, SortWorker.run and move_one_file | Revalidate paths and preserve pre-existing destinations |
| Archive folders | Current user; eligible empty source directories | archive_empty_folders and is_recursively_empty | Preserve links, collisions and non-empty content |
| Undo files | Current user, selected recorded batch, confirmation | ReverseSortWorker.run | Add equivalent root/ancestor redirect validation; existing file restore checks existence/type/collision only |
| Restore archived folders | Current user, recorded folder paths | restore_archived_folders | Existing symlink check is narrower than is_path_redirect; propose consistent junction/reparse handling |
| Remove Archives | Current user; app-owned matching identity; empty | cleanup_archives, is_path_redirect and rmdir | Never recursively delete; report cleanup failures |
| Read/update history | Main controller and workers with DB-file access | DatabaseManager, parameterized worker SQL | No SQL authorization or account isolation; protect file with OS permissions |
| Save appearance | Current app process with directory write access | load_settings and save_settings | Malformed input defaults; ensure failure is visible to user |
| Install/update | User running downloaded installer | Inno PrivilegesRequired=lowest | Preserve user data and verify publisher once signing is adopted |
| Publish installer | Authorized repository workflow/maintainer | Release workflow publish job, GitHub token | Remote branch/tag protection configuration is Unknown |
| Change website downloads | Authorized repository/deployment maintainer | Tracked HTML and connected deployment | Validate release URL, version and installer checksum |

UI disabling prevents accidental duplicate actions but is not an authorization boundary. Workers must enforce filesystem rules independently.

## Filesystem and input requirements

Existing validate_sort_root rejects linked ancestors, selected protected roots, application data and repository/volume metadata. move_one_file rechecks source ancestors and destination redirects before moving. Collision checks avoid overwriting occupied paths in normal execution.

Undo trusts stored paths more broadly. File restoration checks source existence, type and occupied original path, then creates parents and moves. Archived-folder restoration uses is_symlink rather than the general reparse-point helper. Proposed requirement SEC-01 is consistent validation of every source/destination ancestor for scan, sort, archive and undo, including changed paths since the preview. Preserve original recovery information when validation fails.

Proposed SEC-02 is to preserve both objects on destination collision and report the conflict. Test changes between planning and operation using disposable fixtures. Existing existence checks and moves are separate operations and do not prove race-free behavior.

Proposed SEC-03 is to keep cleanup non-recursive, require recorded ownership plus matching identity, and preserve untracked, redirected, changed or non-empty directories. Existing tests cover several ordinary cases; concurrent identity/path changes remain unverified.

Recorded paths, filenames and database contents are local inputs, not automatically trusted because the app previously wrote them. No account-based access expansion is proposed.

## Database and configuration

Observed writes use SQL parameters for record values. No declared foreign keys exist; flags and path formats lack SQL CHECK constraints. DatabaseManager enables foreign_keys on some connections, but this does not create missing constraints. SQLite requires foreign-key enforcement to be enabled per connection when constraints are used. [SQLite documentation](https://sqlite.org/foreignkeys.html)

Proposed SEC-04: use parameterized SQL for all user-derived values; validate known status codes and input types at application boundaries; add schema constraints only through a compatibility-tested migration. No schema change is part of Stage 5.

Settings parse with json.load, reject non-dictionary roots, and use defaults after errors. Theme and motion helpers limit values to known choices. Proposed SEC-05: test missing/malformed/oversized input and save failures, with predictable defaults and no execution of configuration content.

There is no configured database encryption or credential store. Whether personal-path history needs encryption beyond OS access controls remains a product decision. Do not introduce custom cryptography. Any approved encryption requirement should use established platform facilities/libraries and include key recovery policy.

## Secrets, diagnostics and native access

No runtime cloud credential is needed for existing desktop flows. Git ignore rules exclude .env files, key/certificate extensions, databases and recovery output. This is not proof that no secret was ever committed; a complete repository-history secret scan was not performed.

The release workflow uses the provided GitHub token in the publishing job. Publishing permissions are contents-write there; top-level permissions are contents-read. Checkout uses persist-credentials false. No credential values were copied into documentation.

Proposed SEC-06: keep signing/publishing secrets in platform-managed secret storage, restrict access to release jobs, avoid command-line/log disclosure, and document revocation ownership before introducing new credentials.

Observed error UI uses escape_html in summary/error rendering. Proposed SEC-07: review every rich-text insertion of filenames and paths, expose literal text safely, and never treat an error string as executable markup. Existing helper use does not certify all rendering paths.

No desktop browser bridge, IPC service or local network listener was found. Build subprocesses use argument lists in build_installer.py. Windows native APIs support appearance and preferences. Proposed: retain current-user execution and avoid elevating the app merely to bypass denied filesystem access.

No central persistent runtime logger was identified. Build logs exist at packaging/windows/build/build.log. Proposed diagnostics should minimize personal paths, never include credentials, define retention, and let users review reports before sharing.

## Downloads, update integrity and signing

The website's two installer links target GitHub Releases over HTTPS. The release workflow downloads the published executable and checksum, compares the digest and verifies the fresh upload against the built file. Manual installer updates are implemented; no automatic updater exists.

Get-AuthenticodeSignature on the repository's setup/Sorting-Machine-Setup.exe returned NotSigned during this stage. This is a direct artifact observation, not merely absence of a signing script.

Proposed SEC-08: define publisher identity and signing ownership, sign executable artifacts using supported tooling, verify signatures before publication and maintain an auditable release process. Microsoft documents signing and timestamping with SignTool to verify publisher identity and detect post-signing modification. [Microsoft SignTool guidance](https://learn.microsoft.com/en-us/windows/win32/seccrypto/using-signtool-to-sign-a-file)

Do not promise signing eliminates every Windows reputation warning. No recommendation to disable Windows protections is part of this guide. Existing release checksums provide byte-comparison evidence; signing and repository access controls address different publication responsibilities.

Proposed SEC-09: verify version/tag agreement, installer installation/launch, history compatibility, released checksum and both website targets before marking a release complete. Retain prior release artifacts for rollback, while treating old database compatibility as a separate requirement.

## Dependency maintenance and regression checks

Direct dependencies are pinned to PySide6 6.9.3 and PyInstaller 6.16.0; Python 3.12 is used by the Windows build. Inno patch versions and transitive dependencies are not fully locked. GitHub Actions references major-version tags. No claim about current vulnerability status is made; no dependency advisory scan was executed.

Proposed SEC-10: establish a recurring advisory review, assess upgrades in isolated builds, retain licenses, inventory embedded website dependencies, and consider immutable action revisions and reproducible dependency resolution. Changes require normal validation rather than automatic production upgrades.

| Requirement | Verification criterion | Current evidence |
| --- | --- | --- |
| SEC-01 path controls | All operation paths reject protected/redirected targets consistently | Sorting guards inspected; undo parity gap |
| SEC-02 collisions | Original and conflicting content preserved with actionable result | Collision regression exists; race cases untested |
| SEC-03 cleanup | Only eligible empty owned directory removed | Existing targeted tests; no new tests run here |
| SEC-04 SQL safety | Values bound; migrations preserve legacy history | Parameterized code inspected; schema limits documented |
| SEC-05 settings | Invalid values fall back; write failures are visible | Helpers inspected; complete UI feedback unverified |
| SEC-06 secrets | No credentials in source, logs or artifacts | Ignore rules/workflow reviewed; history scan outstanding |
| SEC-07 display/logging | Names display literally; sensitive reports minimized | Escaping helper observed; full UI audit outstanding |
| SEC-08 signing | Released artifacts verify against chosen publisher | Current setup executable is unsigned |
| SEC-09 release | Version, installation, checksum and links agree | Existing pipeline reviewed; not rerun during this stage |
| SEC-10 maintenance | Dependency inventory and review evidence retained | Direct pins present; full inventory/advisory checks proposed |

Existing tests/test_archive_cleanup.py covers eight filesystem scenarios with GUI signals stubbed. CI currently builds and launches the installer but does not invoke this suite. Proposed regression integration belongs to a later implementation task.

## Verification limits and decisions

This stage performed source/configuration inspection, a read-only Authenticode check and official-documentation verification. It did not run penetration tests, scan personal files, read credential stores, change permissions, inspect remote GitHub/Vercel account policies or repeat release builds.

The D04 decision defers publisher signing pending a named identity, certificate provider and custodian. The repository owner must make that selection before P20. Current release artifacts remain unsigned and must be described accurately; SHA-256 verification continues. D01 accepts one app instance per Windows user and D02 accepts persistent unresolved cleanup diagnostics, both pending implementation. History confidentiality and undo path-validation parity remain implementation/review concerns. Accounts remain unnecessary for existing workflows; no login implementation is approved.

The documentation defines access rules and enforcement locations, including gaps. It does not mark proposed requirements as implemented. Stage 5 is complete. Next is Stage 6, feature guides, only after the user requests continuation.


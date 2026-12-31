# Integrated release readiness

Status: **blocked**. The `design-` review branch contains provisional implementation through P21. No new version, tag, installer or website deployment has been selected or published. The existing public release is v3.19.

## Verified locally

- The local Python 3.12 suite passes with one symlink privilege skip (see the latest run in the review branch).
- `python tools/build_site.py --check` confirms both root HTML files match `site/source.html`.
- Headless Chrome smoke passed for both pages, mobile navigation, reduced motion and download controls. This does not measure a universal frame rate or replace a visible keyboard review.
- The v3.19 installer asset downloads successfully; its 51,433,546 bytes have SHA-256 `7a73e5f3520d325a8ed49941953230a0222457523db30aef12ef3059b947a15a`. The repository setup copy has the same hash and ProductVersion 3.19.
- The Python 3.12 dependency advisory scan reported zero known vulnerabilities on 2026-12-30 UTC.

## Open gates

| Gate | Required evidence |
| --- | --- |
| P02–P16 Windows/GUI/failure checks | A passing run of the changed Windows CI workflow and the task-specific manual and fault checks listed in the [plan](../plan/README.md). One symlink privilege skip is still an open Windows reparse-point check. |
| P17–P18 deployed website | Verify both public URLs, visible keyboard/mobile behavior, reduced motion and released download bytes after deployment. |
| P19 upgrade | Run `test-upgrade-windows.ps1` on a disposable GitHub Actions Windows runner with the published v3.19 installer and a newly built candidate. Retained settings/history and startup must pass. |
| P20 signing | Explicitly deferred by D04 until a publisher, provider and custodian are selected. A future unsigned release must say so accurately. |
| P21 workflow/build | A successful run of the edited workflows, resolved dependency inventory and a refreshed advisory scan. |
| P22 candidate identity | Choose the next version, update APP_VERSION, changelog and setup/release copy together, build and verify the candidate, and record rollback/data compatibility. |
| P23 publication | Only after P22 passes: publish tag, installer and checksum; deploy both website URLs; download and compare bytes and install the published artifact. |

## Recovery plan for a future candidate

Keep the v3.19 release assets and website source available. If a new website deployment fails, restore the previous HTML deployment and keep its download link pointed at the still-published v3.19 asset. If a desktop candidate fails, stop distribution and retain the previous installer. Do not assume installing an older executable reverses filesystem moves or database schema changes; use tested backups and inspect state before any downgrade.

The next action is to run the edited Windows CI on this review branch, then collect the remaining GUI/browser checks. Publication stays blocked until the gate evidence is recorded.

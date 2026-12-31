# Dependency and workflow review

Reviewed on 2026-12-30 UTC for the `design-` review branch. This is an inventory and advisory check, not a claim that the unbuilt candidate is release ready.

## Python packages

`requirements.txt` pins PySide6 6.9.3. `requirements-build.txt` includes that file and pins PyInstaller 6.16.0. The build resolution also includes PySide6 Addons, PySide6 Essentials and Shiboken6 at 6.9.3, plus pefile 2023.2.7, pyinstaller-hooks-contrib 2026.11, pywin32-ctypes 0.2.3 and altgraph 0.17.5. These transitive packages are resolved by the package installer rather than pinned in the repository.

`uvx --python 3.12 pip-audit --no-deps -r requirements-build.txt --format json` completed with exit code 0 and reported zero known vulnerabilities across those nine resolved packages. `--no-deps` skips recursive dependency installation but the audit output included the resolved package list above. An initial run with the tool's default newer Python could not resolve PySide6 6.9.3; the result reported here uses the supported Python 3.12 target. Advisory data changes over time; rerun before publishing. No version change was made solely from this scan.

## Website resources

The generated page embeds Three.js and the Bodoni Moda and DM Sans fonts. Its `third-party-licenses` block contains their license notices. `site/source.html` is copied byte-for-byte to both deployable HTML files, preserving those notices. Future asset edits must retain the relevant notices and test both outputs.

## Workflow permissions and references

The Windows check workflow grants `contents: read` globally. The release workflow grants read access by default and grants `contents: write` only to its publication job. The tracked actions use major-version references (`actions/checkout@v4`, `actions/setup-python@v5`, `actions/upload-artifact@v4`, `actions/download-artifact@v4`) rather than immutable commit hashes. No action pin update was made in this task because the Windows workflows have not yet run with the current changes. Review immutable pinning as a separate, tested workflow change.

The check workflow now installs runtime requirements before the full test suite, then builds and launches the installer. It downloads the existing v3.19 installer for the upgrade test using the job token. The release workflow already runs the regression suite before publication. Neither edited workflow has a successful run for this branch yet.

## Remaining verification

- Run the changed Windows check and release workflows on the review branch or an equivalent disposable runner.
- Review exact resolved versions in the build log and rerun the advisory scan immediately before a release.
- Verify the embedded library/font notices remain in the deployed HTML.

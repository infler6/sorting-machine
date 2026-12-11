# Publish and verify a release

## Validate the source

1. Update `APP_VERSION` in [`src/sorting_machine.py`](../src/sorting_machine.py) for the planned release.
2. Run the app from source and try a preview, sort, and undo on test files.
3. Commit the change. Wait for **Check Windows installer** to pass on the exact commit you intend to tag. The check builds the installer, installs it on its Windows runner, and confirms that the main window opens.

## Publish the tested commit

With Git authenticated as a repository maintainer, tag the exact commit from the successful check. Replace the example tag and commit SHA with the actual version and commit.

```bash
tag=vX.Y
commit=REPLACE_WITH_TESTED_COMMIT_SHA
git fetch origin main --tags
git tag "$tag" "$commit"
git push origin "refs/tags/$tag"
```

The [release workflow](../.github/workflows/sorting-machine-release.yml) checks the tag against the app version, builds and silently installs the Windows installer, generates its checksum, and publishes the release on GitHub. Check the workflow result and confirm that the release has `Sorting-Machine-Setup.exe` and `SHA256SUMS.txt`. GitHub’s source archives are tied to the tagged commit.

## Verify the download and refresh the setup folder

```bash
bash packaging/windows/verify-release.sh vX.Y
```

Replace `vX.Y` with the published tag. The command downloads both assets into a temporary directory, checks the SHA-256 hash, and cleans up. It can run in Git Bash or another Bash environment with `curl` and `sha256sum`.

For the copy in [`setup/`](../setup/), download the installer from that published tag and replace the existing binary with the same file. Update the version and checksum link in [`setup/README.md`](../setup/README.md) in the same commit, and check that the copy’s SHA-256 matches the release. The root README’s latest-release link follows the published release automatically.

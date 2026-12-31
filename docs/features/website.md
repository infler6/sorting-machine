# Feature: Website tour and installer downloads

## Status
P17–P18 are Partial on the review branch. `site/source.html` is the editable source; `index.html` is the canonical deployable page and `indexupdatedsrmachine3.html` is its compatibility copy. Both remain byte-identical. Deployment and visible browser review remain open.

## User outcome
Visitors scroll the eleven-section tour and download the Windows installer from either button.

## Scope
Covers website tour and installer downloads in the current product. Accounts, cloud synchronization and automatic updating are excluded unless explicitly identified as later decisions.

## Dependencies
Published release; canonical website-source decision. See [architecture](../architecture/README.md), [design](../design/README.md), [database](../database/README.md) and [security](../auth-and-security/README.md).

## User flow
Visitors scroll the eleven-section tour and download the Windows installer from either button. The browser does not organize local files.

## UI requirements
Follow the screen, dialog, keyboard and status rules in the [design guide](../design/README.md). Show loading, empty, partial, cancelled and failure states only where applicable. Preserve focus when results update and expose full paths through details.

## Data and interfaces
Bundled HTML/assets; two HTTPS GitHub release links; no desktop database access.

The source and generator are [site/source.html](../../site/source.html) and [tools/build_site.py](../../tools/build_site.py). Deployable outputs are [index.html](../../index.html) and [indexupdatedsrmachine3.html](../../indexupdatedsrmachine3.html). Desktop symbols are in [src/sorting_machine.py](../../src/sorting_machine.py); distribution paths are listed in the [audit](../audit/README.md). No new API, IPC contract or schema is approved by this guide.

## Permissions
Desktop operations run under the current OS user's permissions. Filesystem-changing actions require confirmation and worker-side validation. Website visitors receive public content only. Release publication requires maintainer/workflow authorization. Apply the operation-specific [access matrix](../auth-and-security/README.md#access-matrix-and-enforcement).

## Implementation steps
1. Extract an editable source for canonical `index.html` and add a reproducible command that generates it and the compatibility copy.
2. Check both HTML URLs and both installer buttons after updates; keep their versioned release target identical.
3. Test keyboard navigation, reduced motion and loading on desktop/mobile.
4. Verify actual refresh-rate behavior without promising 120 FPS on every device.

## Acceptance criteria
- Both buttons point to the intended release.
- Downloads return the expected executable.
- Tour remains navigable with reduced motion.
- Website claims match desktop behavior.

## Verification
Run `python tools/build_site.py --check`, `python -m unittest discover -s tests -p test_website.py -v`, `node tools/site-browser-smoke.mjs`, and `python tools/verify_site_release.py`. The generation check, static suite, headless Chrome browser smoke and live v3.19 asset download/hash check passed locally on the review branch. The browser smoke checks both HTML pages, mobile menu, reduced motion and download controls. The live script checks the published installer bytes, not an unpublished future release. A visible keyboard review and checks of the deployed website URLs remain open. No universal 90–120 FPS claim is made.

The full suite runs from repository root with `python -m unittest discover -s tests -v`. Website tests do not prove desktop GUI behavior or actual display refresh rate.

## Release and recovery
Retain the previous deployable HTML and working release target for rollback. Do not alter desktop files from the browser.


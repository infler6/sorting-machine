# Application Documentation and Implementation Guide

## Purpose

Analyze this application and build complete documentation for its design, architecture, database, setup, features, security, testing, debugging, and implementation plan.

Complete **one stage at a time**. After each stage, summarize changes, verification results, and remaining decisions. Wait for me to request the next stage.

This document is a workflow, not an audit of the application. Inspect the actual repository before making app-specific claims or decisions.

Do not invent existing features, database tables, commands, or technology choices. Clearly distinguish:

- **Existing:** verified in the repository.
- **Proposed:** recommended but not implemented.
- **Decided:** accepted for implementation.
- **Unknown:** requires more information.

## How to start

1. Copy this file into the root of your project on your machine.
2. Open that project folder in your coding assistant.
3. Use the first prompt at the end of this document.
4. Review the Stage 1 audit before requesting Stage 2.
5. Continue one stage at a time using the later-stage prompt.

## Project details

Fill these in during the initial audit:

| Item | Details |
|---|---|
| Application name and purpose | Sorting Machine 3.19, offline Windows file organizer |
| Repository root | This release-319 checkout; see docs/audit/README.md for full path and commit |
| Target operating systems | Windows; installer x64compatible, exact supported versions unresolved |
| Users and main workflows | Windows users selecting, previewing, sorting and undoing local files |
| Existing technology stack | Python 3.12 build, PySide6 6.9.3, SQLite, PyInstaller 6.16.0, Inno Setup 6 |
| Local, server, or hybrid operation | Local desktop app and separate static website |
| Offline requirements | Local operations work offline; downloads require network |
| Authentication requirements | No app accounts implemented; OS filesystem permissions apply |
| Packaging and distribution method | Windows installer, GitHub Releases, Vercel website links |
| Current implementation status | Released 3.19; Stage 1 audited; see audit for verification limits |

## Documentation structure

Use separate documentation folders so every topic remains accessible together:

```text
README.md
README-IMPLEMENTATION-GUIDE.md
docs/
  README.md
  audit/
    README.md
  design/
    README.md
  architecture/
    README.md
    decisions/
  database/
    README.md
  plan/
    README.md
  setup/
    README.md
  features/
    README.md
    feature-template.md
  auth-and-security/
    README.md
  testing/
    README.md
  debugging/
    README.md
```

Preserve useful existing documentation. Adapt this layout when the repository already has a clear documentation convention.

### Git branch

Create a separate Git branch named **`design-`** for the design documentation stage.

Before creating or switching branches:

1. Inspect the repository status and current branch.
2. Preserve all existing uncommitted work.
3. Check whether `design-` already exists.
4. If it exists, inspect it before reusing it.
5. Do not reset, force-push, or overwrite unrelated changes.

The folders above are documentation sections; they are not separate Git branches. Merge completed documentation through the repository's normal review process so it remains available alongside the application. If the project is not a Git repository, record that limitation before attempting branch operations.

## Working rules

1. Read applicable `AGENTS.md` files and project instructions first.
2. Inspect source code, manifests, lockfiles, configuration, migrations, tests, and build scripts.
3. Review the entire first-party project tree, including nested applications and packages.
4. Exclude dependency directories, generated output, caches, and third-party code from documentation rewrites. Record exclusions.
5. Never copy credentials or secret values into documentation.
6. Preserve unrelated code and user changes.
7. Use repository-relative links between documents.
8. Record exact commands only after discovering how the project works.
9. Label commands and procedures that could not be verified.
10. During documentation stages, describe implementation work without silently implementing application features.

## Stage 1 - Audit the repository

**Goal:** Understand the application before making decisions.

### Tasks

1. Map the first-party directory structure.
2. Identify application entry points, modules, services, shared packages, and external integrations.
3. Identify the technology stack and versions from manifests and lockfiles.
4. Inventory all existing README files, including incorrectly named files such as `readme.ms`.
5. Inspect database schemas, migrations, storage code, and data flows.
6. Inspect authentication, authorization, configuration, and secret handling.
7. Identify existing tests, build commands, packaging, and deployment workflows.
8. Separate working functionality from incomplete work and proposals.
9. Record inconsistencies between code and documentation.
10. Record access limitations and questions that block decisions.

### Deliverable

Create `docs/audit/README.md` containing:

- Repository map.
- Current architecture and stack.
- Feature inventory with implementation status.
- README inventory and proposed updates.
- Existing verification commands and results.
- Gaps, risks, and unresolved questions.

**Done when:** Every first-party application or package is accounted for, and findings reference relevant repository paths.

## Stage 2 - Define architecture and technology decisions

**Goal:** Document the existing architecture and decide what must change.

### Tasks

1. Define responsibilities and boundaries for the UI, application logic, storage, and external services.
2. Explain a typical request or user action from start to finish.
3. Document state management, configuration, error handling, and logging.
4. For a desktop application, document process boundaries, native permissions, background tasks, filesystem access, and inter-process communication where applicable.
5. Document offline behavior, synchronization, and conflict handling if required.
6. Identify build, packaging, update, and distribution requirements.
7. Evaluate unresolved technology choices against the application's actual needs.
8. Record significant decisions, alternatives, consequences, and migration impact.

### Deliverables

- `docs/architecture/README.md`
- Decision records under `docs/architecture/decisions/`

**Done when:** Each major component has a defined responsibility, and existing choices are clearly separated from proposed changes.

## Stage 3 - Define UI and design rules

**Goal:** Establish complete, implementable UI rules on branch `design-`.

### Tasks

1. Inventory screens, navigation, and primary user journeys.
2. Define colors, typography, spacing, sizing, borders, shadows, and icons.
3. Define reusable components and their behavior.
4. Specify loading, empty, error, success, disabled, and validation states.
5. Define layouts for supported window sizes and minimum dimensions.
6. Specify keyboard navigation, focus behavior, accessible names, contrast, and reduced-motion behavior.
7. Define forms, dialogs, notifications, destructive actions, and confirmation behavior.
8. Specify themes and persistence of user preferences where applicable.
9. Document desktop conventions such as menus, shortcuts, resizing, and window behavior.
10. Map the design rules to existing components and identify missing components.

### Deliverable

Create `docs/design/README.md` with explicit design tokens, component rules, screen specifications, and acceptance criteria.

**Done when:** A developer can implement a screen without guessing its layout, interaction states, or accessibility behavior.

## Stage 4 - Define the database and tables

**Goal:** Document the data model and required schema changes.

### Tasks

1. Establish whether a database is needed and identify existing storage.
2. Document entities and relationships.
3. For every table, specify its purpose; columns and data types; primary and foreign keys; nullability and defaults; unique constraints and validation; indexes and intended queries; ownership and access rules; and creation, update, retention, and deletion behavior.
4. Include an entity relationship diagram.
5. Document transaction boundaries and consistency requirements.
6. Define migrations, development seed data, backup, and restore procedures.
7. Explain how failed migrations are recovered safely.
8. Address synchronization and schema compatibility where applicable.

### Deliverable

Create `docs/database/README.md`.

**Done when:** Existing tables are traceable to schema or migration files, and proposed tables are explicitly labeled.

If no database is needed, document that decision and the actual persistence mechanism.

## Stage 5 - Define authentication and security

**Goal:** Establish protections appropriate to the application.

### Tasks

1. Identify sensitive information, trust boundaries, and likely misuse cases.
2. Decide whether accounts, authentication, and roles are required.
3. If applicable, document sign-in, sign-out, recovery, session expiration, and session revocation.
4. Define authorization checks for protected operations.
5. Define secret storage and configuration practices.
6. Document input validation, safe database access, filesystem permissions, and safe logging.
7. Document network protection and use of established security libraries.
8. For desktop applications, address native bridges, local credentials, update integrity, and signing where applicable.
9. Define dependency maintenance and security regression checks.

### Deliverable

Create `docs/auth-and-security/README.md` with an access matrix and testable security requirements.

**Done when:** Each sensitive operation has a defined access rule and enforcement location. Any unnecessary authentication features are marked not applicable with reasons.

## Stage 6 - Create a guide for every feature

**Goal:** Turn each feature into concrete implementation steps.

Create `docs/features/README.md` as an index and a separate document for every identified feature. Save this template as `docs/features/feature-template.md`:

```markdown
# Feature: <name>

## Status
Existing / Partial / Proposed

## User outcome
Who needs this feature and what they should accomplish.

## Scope
Included behavior and explicit exclusions.

## Dependencies
Required components, decisions, services, and preceding features.

## User flow
Numbered steps, including alternate and failure paths.

## UI requirements
Screens, components, interaction states, and accessibility.

## Data and interfaces
Schema changes, API or IPC contracts, validation, and errors.

## Permissions
Who can perform each action and where access is enforced.

## Implementation steps
1. Identify the existing files and extension points.
2. Make required data or migration changes.
3. Implement application logic.
4. Implement service or IPC integration where required.
5. Implement UI and state handling.
6. Add relevant tests.
7. Update documentation.

Replace these generic steps with feature-specific tasks.

## Acceptance criteria
Observable conditions that prove the feature works.

## Verification
Exact test commands and manual checks.

## Release and recovery
Compatibility, rollout, and recovery considerations.
```

**Done when:** Every feature in the audit has a guide or an explicit reason for deferral.

## Stage 7 - Create the implementation plan

**Goal:** Order all work by dependency.

Create `docs/plan/README.md` with tasks using this structure:

| ID | Task | Dependencies | Files/modules | Acceptance criteria | Verification | Status |
|---|---|---|---|---|---|---|

### Tasks

1. Establish the baseline build and run state.
2. Resolve blocking architecture decisions.
3. Sequence foundational work.
4. Sequence database and security prerequisites.
5. Implement features as small, end-to-end user flows.
6. Add testing and documentation within each task.
7. Plan packaging and release verification.
8. Identify milestones and the next executable task.

**Done when:** Tasks are small enough to implement and verify independently, with no unexplained dependency gaps.

## Stage 8 - Write machine setup instructions

**Goal:** Make the application runnable on my machine.

Create `docs/setup/README.md` covering:

1. Supported operating systems.
2. Required tools and verified versions.
3. Obtaining and opening the repository.
4. Installing dependencies using the existing package manager and lockfile.
5. Creating local configuration from a safe example file.
6. Starting required services.
7. Creating or migrating the development database.
8. Loading optional development data.
9. Starting the application.
10. Confirming successful startup.
11. Running checks and tests.
12. Building and locating packaged output.
13. Stopping services and troubleshooting common setup failures.

For each command, specify its working directory, shell, purpose, and expected result.

**Done when:** Setup has been tested where possible, and all unverified or machine-specific steps are clearly identified.

## Stage 9 - Define testing

**Goal:** Provide a practical unit, integration, and end-to-end testing plan.

Create `docs/testing/README.md` covering:

- Unit tests for business rules, validation, and state transitions.
- Integration tests for persistence, migrations, services, and IPC where applicable.
- End-to-end tests for critical user journeys.
- Negative tests for invalid input and denied access.
- UI accessibility and keyboard checks.
- Desktop startup, packaging, and supported-platform smoke tests.
- Deterministic fixtures and isolated test data.
- Appropriate mock boundaries.
- Local and continuous integration commands.
- Failure artifacts, such as logs and screenshots.
- Feature-to-test coverage mapping.

**Done when:** Critical acceptance criteria have identified tests, and implemented tests are distinguished from planned tests.

## Stage 10 - Write debugging instructions

**Goal:** Make failures reproducible and diagnosable.

Create `docs/debugging/README.md` with this workflow:

1. Record the application version, operating system, and triggering action.
2. Capture the exact error and reproducible steps.
3. Inspect relevant logs without exposing secrets.
4. Identify the failing layer.
5. Reduce the problem to the smallest reproducible case.
6. Use the appropriate debugger and inspect state at the failure.
7. Fix the root cause.
8. Add a regression test when appropriate.
9. Re-run the failing scenario and relevant checks.
10. Document recurring problems and their fixes.

Include a troubleshooting table:

| Symptom | Possible cause | How to verify | Fix | Recovery implications |
|---|---|---|---|---|

Cover applicable startup, configuration, dependency, database, UI, network, authentication, and packaging failures.

**Done when:** Instructions name real log locations, relevant commands, and project-specific debugging entry points.

## Stage 11 - Update READMEs across the project

**Goal:** Make documentation consistent throughout the first-party tree.

### Tasks

1. Revisit the README inventory from Stage 1.
2. Update the root README with the app purpose, verified quick start, and documentation index.
3. Update nested READMEs with module purpose, entry points, dependencies, usage, configuration, and tests.
4. Link to shared documentation instead of duplicating it.
5. Correct stale commands, paths, and feature claims.
6. Correct accidental README filename extensions after checking references.
7. Preserve valid existing information.
8. Check relative links and remove contradictions.
9. Record which files changed and which remained unchanged.
10. Report excluded directories and any unresolved documentation gaps.

**Done when:** Documentation accurately reflects the repository, and planned behavior is never presented as already implemented.

## Stage 12 - Implement one task at a time

After documentation is ready:

1. Select the next unblocked task from `docs/plan/README.md`.
2. Review its feature guide and acceptance criteria.
3. Implement the smallest complete change.
4. Run appropriate checks.
5. Inspect the diff for unrelated changes.
6. Update affected documentation and task status.
7. Report what changed, what passed, and what remains.
8. Stop at the requested task boundary.

Do not mark a task complete merely because code was written. Its acceptance criteria must be verified, or any verification limitation must be explicit.

## Progress tracker

- [x] Stage 1 - Repository audit
- [x] Stage 2 - Architecture
- [x] Stage 3 - Design on `design-`
- [x] Stage 4 - Database
- [x] Stage 5 - Authentication and security
- [x] Stage 6 - Feature guides
- [x] Stage 7 - Implementation plan
- [x] Stage 8 - Machine setup
- [x] Stage 9 - Testing plan
- [x] Stage 10 - Debugging guide
- [x] Stage 11 - README updates
- [ ] Stage 12 - Incremental implementation

Stage 12 is in progress on the review branch. P02–P19 and P21 are Partial with local evidence and explicit remaining checks in [the task register](docs/plan/README.md). P20 is Deferred under D04. [Release readiness](docs/release-candidate/README.md) records why P22/P23 remain blocked. The next work is Windows CI, manual GUI/browser checks and upgrade verification; Stage 12 is not complete.

## First prompt to use

> Read README-IMPLEMENTATION-GUIDE.md and the applicable repository instructions. Complete Stage 1 only. Inspect the entire first-party project tree and prepare docs/audit/README.md. Do not modify application code. Cite repository paths for your findings, identify unknowns, and report any inspection limitations. Then summarize the audit and wait for my next stage request.

## Prompt for later stages

> Complete Stage [number] from README-IMPLEMENTATION-GUIDE.md using the repository audit and previous documentation. Verify assumptions against the current code, update the progress tracker, and report the files changed, checks performed, and unresolved decisions. Stop after this stage.












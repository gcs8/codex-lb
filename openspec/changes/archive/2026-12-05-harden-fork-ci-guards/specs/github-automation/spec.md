## MODIFIED Requirements

### Requirement: Simplicity budgets are enforced mechanically in CI

The repository SHALL define simplicity budgets in `.github/simplicity-budgets.toml`
covering at least: `README.md` maximum line count (counted after removing the
generated `ALL-CONTRIBUTORS-LIST` block, marker lines inclusive), `README.md`
maximum top-level heading count (h1 and h2 only, with lines inside fenced code
blocks excluded), `.env.example` maximum line count, and the dashboard
core-navigation maximum item count together with the source file and array
name it is read from. A dedicated `Simplicity budgets` workflow, separate from
the main CI workflow, SHALL run `.github/scripts/check_simplicity_budgets.py`
(stdlib-only) on pull requests (including `labeled`/`unlabeled` events),
pushes to `main` and `ryoko/integration`, and `merge_group` events, and the check SHALL fail when any
measured value exceeds its budget. Budget increases are made by editing
`.github/simplicity-budgets.toml`, which keeps every exceedance a reviewable
diff (see the `contribution-simplicity` capability for the governing
principles).

#### Scenario: README grows past its line budget

- **GIVEN** a pull request whose `README.md`, after removing the
  `ALL-CONTRIBUTORS-LIST` block, exceeds `readme.max_lines`
- **WHEN** the Simplicity budgets workflow runs
- **THEN** the check prints the measured and budgeted values, emits an error
  annotation for `README.md`, and exits non-zero

#### Scenario: Shell comments inside fenced code blocks are not headings

- **GIVEN** a `README.md` containing `# comment` lines inside fenced code
  blocks
- **WHEN** the checker counts top-level headings
- **THEN** lines inside fenced code blocks are not counted
- **AND** fences using ` ``` ` or `~~~`, indented up to 3 spaces, are
  recognized, and a fence is closed only by a fence line using the same
  character
- **AND** only h1 and h2 heading lines outside fences count against
  `readme.max_top_level_headings`

#### Scenario: All budgets within limits

- **WHEN** every measured value is at or below its configured budget
- **THEN** the check prints each metric as `actual/budget OK` and exits 0

### Requirement: CI strictly validates changed active OpenSpec folders

The required OpenSpec CI job MUST retain canonical capability validation and MUST strictly validate each surviving active change folder touched by the event diff. Pull requests MUST compare their head against its merge base with the event's target commit. Pushes MUST compare the event's before and after commits when the before commit is available. For a push with an unavailable previous tip, the gate MUST compare the after commit with its first parent and MUST fail explicitly if that parent is also unavailable. A new branch push with an all-zero before SHA MUST consider every tracked path at its head. Merge queue events MUST compare their base and head commits. Missing comparison history for a pull request or merge queue event MUST fail the job.

Changed paths MUST include both sides of renames and deleted files. Each surviving immediate folder under `openspec/changes/` MUST be validated once, except `archive`. Fully deleted folders and archived changes MUST be skipped. Unrelated active changes MUST NOT affect this validation. A strict validation failure MUST fail the required job.

#### Scenario: Malformed delta changes

- **WHEN** a pull request adds a malformed active change delta
- **THEN** strict validation fails the required OpenSpec job

#### Scenario: Target branch advances independently

- **GIVEN** an invalid active change exists only in newer target-branch history
- **WHEN** a pull request changes a valid active change from an older merge base
- **THEN** only the pull request's touched active folder is validated

#### Scenario: Delete or rename files

- **WHEN** a pull request deletes a file or moves it between active change folders
- **THEN** every surviving source and destination folder is validated once
- **AND** fully deleted folders and archive paths are skipped

#### Scenario: Missing comparison commit

- **WHEN** neither the previous push tip nor the event head's first parent can be resolved
- **THEN** validation fails instead of reporting no changed folders

#### Scenario: Push or merge queue event

- **WHEN** a push or merge queue event touches an active change
- **THEN** the folder is strictly validated using the event's commit range

#### Scenario: Push after history is rewritten

- **GIVEN** the push's previous tip is absent from the checkout
- **WHEN** the event head's first parent is available
- **THEN** surviving active changes in that parent-to-head diff are strictly validated

## ADDED Requirements

### Requirement: Upstream jobs run only in the upstream repository

Every job in the beta preparation, Release Please, and stale-item workflows, together with the documentation deploy job, MUST require the upstream repository identity in addition to its event and ref conditions. The documentation build job MUST remain unguarded so forks continue to validate documentation builds.

#### Scenario: A fork receives a matching event

- **WHEN** a matching workflow event occurs in a fork
- **THEN** GitHub Actions skips every job in the beta preparation, Release Please, and stale-item workflows as well as the documentation deploy job, while still running the documentation build check

### Requirement: Rust inputs select the jobs that consume them

Changes to the root Cargo manifest, lockfile, Rust toolchain file or any file under `crates/` MUST select Docker, backend and Rust CI. Changes to `tests/integration/test_native_websocket_events.py` MUST select Rust CI.

#### Scenario: A pull request changes only the toolchain

- **WHEN** the changed-area detector receives only `rust-toolchain.toml`
- **THEN** it selects Docker, backend and Rust CI

# Candidate import and version history

Synthetic data • Portfolio simulation

Open **Dataset releases** as a project lead, operations manager, QA analyst or administrator. The **Candidate datasets** panel prepares an internal comparison set. Contributors and linguists use their scoped collection workflows. The separate release workflow freezes accepted attempts and enforces contract quotas, rights and the independent audit.

## Import and inspect a source

1. Choose **Import records**, enter a dataset name and load `fixtures/imports/office-candidate.csv`. CSV and JSONL input support up to 500 records per preview. The raw input is kept with its hash in the submitting operator's private preview.
2. Choose **Preview candidate rows** to inspect the headers. Map `key` to External ID, `practice` to Domain, `source` to Source reference, `request` to Prompt, `result` to Answer and `proposed` to Proposed split. Preview again.
3. The sample has two eligible rows, one repeated normalized record and one unknown domain. Both eligible rows cite the same invoice. The candidate split assigns that source to a single partition. Quarantine contains the input row and its reason.
4. Enter a version note and choose **Save candidate version**. Inspect membership, project domain targets, original attempt lineage where supplied, quarantine details and the snapshot checksum. The commit creates a full version containing its eligible preview rows. It does not append the preview to an earlier version.
5. Choose **Preview accepted work** to capture up to 500 accepted project attempts. Use the same dataset name to create a later version, with exact task/attempt links and the applicable rubric and recorded decisions.
6. Select an earlier version and choose **Restore selected version**. The operation freezes a new revision with a pointer to both its previous head and restored source. Concurrent changes require a fresh preview. Repeating a successful commit or rollback request preserves its version identity.

A preview can be resumed by its owner in a later session. Canonical-ID conflicts quarantine every contradictory row. Exact repeats retain a single canonical record. User-provided source references remain text. The importer reads local file contents and performs no network retrieval.

## Source and consent boundaries

A task-linked row must match the accepted attempt in the authorized project, its domain, prompt, answer and original citation. For external participant language input, supply a verified language sample ID or use a `language-sample:ID` reference. The service verifies active consent, recorded transcript/translation and the project's scope before committing. The speaker's pinned partition applies to every linked sample. A consent or verification change masks the affected historical candidate rows and blocks a new version or rollback containing those records. Unrelated candidate versions remain available.

Optional source fields include ISO creation/submission times, USD currency and a handling-time unit of seconds, minutes or hours. Row checks cover malformed JSON, encoding damage, missing IDs, unknown domains, identifier-like text, unknown units/currencies, timestamp order and orphaned source links. Candidate coverage reports record counts and project-wide domain targets on separate columns.

## Full-population split experiment

```sh
.venv/bin/python scripts/split_sources.py data/world-v2-full/atlas.sqlite data/split-scenarios/reproduction.sqlite --report data/split-scenarios/reproduction.json
```

The full signed population yielded 255,519 accepted candidates with traceable source references. The raw task-level partition placed 463 source cases in multiple splits. Reassigning by source case moved 536 records and left zero cross-split source cases. The repaired snapshot held 204,413 train, 25,426 validation and 25,680 test records. Record identities, prior and repaired memberships, rubric/guideline versions, per-domain coverage and collision examples can be inspected in the local analytical database and `evidence/world/full-source-splits.json`. These are source-disjoint engineering candidates. A case-level split cannot establish that all semantic template families are unseen.

## Verification

```sh
.venv/bin/python -m pytest tests/test_dataset_workbench.py
npm run build
.venv/bin/python scripts/workbench_browser.py
```

The browser command uses a temporary loopback server, a separate demo database and local Chromium. Its receipt is `evidence/world/workbench-browser.json`. The running application stays on its own namespace.

## Hand off a candidate to release audit

Select the current candidate version and choose **Prepare release handoff** as a lead, QA analyst or administrator. Choose the evidence pilot or full-contract scope, name the release and record the rationale. Every task must still point to its latest accepted attempt with the captured answer and evidence. Included language samples need current independent verification, matching consent version and their recorded speaker split. A package requires at least one traceable project task. External-only comparison rows stay in candidate history.

The release freezes exact task, attempt and sample IDs and recomputes source-and-template component splits against the contract. The panel shows how many task splits changed. Its immutable handoff stores the candidate SHA-256 and version ID. Follow **Inspect frozen release** for the independent probability audit, other release gates and package publication. A successful publication embeds the original candidate fingerprint and contracted split changes under `release.json → manifest → candidate_version`. The publication regression opens an actual generated ZIP to check those fields.

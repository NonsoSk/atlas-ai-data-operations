# ML, benchmark and language validation

**Decision.** Independently refitted Isolation Forest models reached mean forward-test average precision .3995 on the original signed v3 world and .4139 on the revised signed v5 world. The two scores apply to different simulated populations and dates. Its performance depends heavily on the simulator's missing-citation mechanism. The original intent holdout repeated all 24 test transcripts. The original benchmark scored real files, but accepted incorrect source provenance. A fictional speaker's internal-only recording also reached a client package. The retained before-and-after experiments below distinguish these findings from the corrected behavior.

This is a separate implementation of the evaluation by the project team. It is not an external certification or a study of human participants. No participant recordings, authentic Ehugbo utterances, paid inference or public services were used. Linguistic and commercial generalization would require independent evidence.

## 7 and 8 · Isolation Forest and five-seed experiments

**Data and target.** We opened the operational SQLite file and instructor truth in separate read-only connections. We reconciled 500,000 attempts against 500,000 labels with unique IDs, covering 493,756 tasks. The manifest payload checksum and its content identifier matched the model card for generator v3, seed 42, content identifier `85281fcca4610aca017ab15d64b21e610a9850c306d6fd29e854b3564e8ce445`. Atlas records simulated lead sign-off. The ground truth contains 52,833 synthetic defects: 17,575 missing source ranges, 17,774 arithmetic discrepancies and 17,484 unsupported units. Rules, clean text lengths, timing, task difficulty and missingness came only from submission-time fields. No labels, reviewer decisions, adjudications or payments entered model inputs. Missing-tool and possible-identifier flags had zero variation in this world.

**Independent fits.** The published task-hash sample yields 38,625 labeled submissions. We replicated task grouping, contributor/template exclusions, training-only preprocessing, the validation threshold and the 15% capacity lottery. Train/validation/test contained 18,228/6,137/6,166 attempts. Test had 651 positives and 925 slots. Seed 42 reproduces all four published counts: Isolation Forest 302, logistic 292, rules 270, random 109. The grouped training window ended three days after the grouped test window. Group disjointness therefore establishes a same-world, mixed-date result.

We also trained and evaluated all eligible attempts in chronological order. Train was 2025-06-02 to 2026-04-27, validation was 2026-04-28 to 2026-08-14 and test was 2026-08-17 to 2026-11-23. Excluding 40 boundary-crossing attempts kept every task in one period. The resulting sizes were 299,179/99,300/101,481, with defect prevalence 10.23%/10.33%/11.77%. Each seed fits a new 100-tree Isolation Forest and standardized logistic classifier. No test labels enter threshold selection, training or feature scaling. Fixed partitions isolate algorithm and review-lottery variation. The logistic solver yields identical results across seeds.

| Estimator seed | Forward IF average precision | ROC-AUC | F1 | Precision | Recall | Defects in 15,223 reviews |
|---:|---:|---:|---:|---:|---:|---:|
| 11 | .4001 | .7232 | .4205 | .5006 | .3625 | 5,380 |
| 23 | .4068 | .7280 | .4283 | .5106 | .3689 | 5,435 |
| 42 | .3967 | .7219 | .4288 | .5197 | .3650 | 5,213 |
| 71 | .4001 | .7252 | .4236 | .4984 | .3683 | 5,293 |
| 101 | .3939 | .7253 | .4274 | .5128 | .3663 | 5,275 |

| Model | Grouped AP, mean ± sample SD | Forward AP, mean ± sample SD | Forward mean F1 | Forward mean detections at capacity |
|---|---:|---:|---:|---:|
| Isolation Forest | .3875 ± .0033 | .3995 ± .0048 | .4257 | 5,319.2 |
| Logistic regression | .3973 ± .0000 | .4179 ± .0000 | .4272 | 5,067.0 |
| Rules | .3314 ± .0000 | .3371 ± .0000 | .4664 | 4,775.0 |
| Random priority | .1068 ± .0038 | .1176 ± .0010 | .1316 | 1,786.2 |

Average precision (AP) integrates precision along the ranked list. F1, precision and recall above use validation-tuned thresholds for learned models. The random comparator uses the fixed 85th-percentile score cutoff approximation. Capacity uses an exact ceiling of 15% and reproducible randomized tie breaks. The seed-42 forward IF confusion matrix was 85,506 true negatives, 4,029 false positives, 7,586 false negatives and 4,360 true positives. A 100-draw whole-task bootstrap conditional on this model and test population gives a percentile 95% interval [.3863, .4059] for AP. It does not measure cross-generator, client or workforce uncertainty. The corrected grouped card includes IF results on unseen contributors (3,784 attempts, AP .414) and unseen templates (4,763 attempts, AP .421). These challenge populations may overlap each other. [Independent fit, all seeds and slices](evidence/independent/research/model.json) · [Corrected grouped model card](evidence/independent/research/post-fix/training/model-card.json)

### Revised signed population · generator v5

We refitted the application on a disposable copy of the revised 500,000-attempt, seed-42 world, then independently fit and scored all five estimator seeds on the revised operational/label stores. The v5 manifest identifier is `16456981245669de3c73dc601c6e4bcad513deafe3921581c2421d7a7204a7f4`. Its 493,733 distinct tasks supplied 53,118 synthetic defects. The grouped sample had 38,710 rows and 6,240 test attempts. The application and independent evaluator matched at the 936-slot grouped review budget: IF 354, logistic 335, rules 311 and random 100. The v3 grouped result belongs to a different sample with 925 slots.

The v5 forward train/validation/test sizes were 299,710/98,720/101,570. The splits contain zero common tasks and no boundary-crossing attempts required exclusion. The training window ends on 2026-05-04. Validation is 2026-05-05 through 2026-08-21. The final holdout is 2026-08-24 through 2026-11-30 and has 12,358 synthetic positives, a prevalence of 12.17%.

| Estimator seed | v5 forward IF AP | ROC-AUC | F1 | Defects in 15,236 reviews |
|---:|---:|---:|---:|---:|
| 11 | .4012 | .7211 | .4468 | 5,631 |
| 23 | .4255 | .7221 | .4537 | 5,635 |
| 42 | .4057 | .7205 | .4393 | 5,538 |
| 71 | .4290 | .7231 | .4676 | 5,750 |
| 101 | .4083 | .7172 | .4476 | 5,621 |

| Comparison | Original v3 | Revised v5 |
|---|---:|---:|
| Grouped IF AP, mean ± sample SD | .3875 ± .0033 | .4352 ± .0082 |
| Forward IF AP, mean ± sample SD | .3995 ± .0048 | .4139 ± .0125 |
| Forward IF F1, mean ± sample SD | .4257 ± .0036 | .4510 ± .0106 |
| Forward IF ROC-AUC, mean ± sample SD | .7247 ± .0023 | .7208 ± .0023 |
| Forward IF AP 95% task-bootstrap interval, seed 42 | [.3863, .4059] | [.3959, .4167] |
| IF AP with both citation features excluded, seed 42 | .1530 | .1536 |
| IF AP on complete-evidence records, seed 42 | .1097 | .1156 |
| Nuisance-only IF AP, seed 42 | .1221 | .1260 |
| IF AP after shuffling test labels, seed 42 | .1172 | .1210 |
| Forward logistic / rules / random mean AP | .4179 / .3371 / .1176 | .4298 / .3448 / .1220 |

V5 IF found a mean 5,635 synthetic defects in 15,236 review slots, versus 5,252 for logistic, 5,004 for rules and 1,863.4 for random review. In v5, 75.58% of attempts missing citations were defective, compared with 7.35% of complete-evidence attempts. Both worlds exhibit the same dominant association. IF’s higher v5 AP and lower v5 ROC-AUC occurred alongside different dates, case mix, test prevalence and five-seed variability. Each column describes a fresh fit within its own world. These experiments do not establish transferability of a frozen v3 estimator to v5 or independent human data.

Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m scripts.independent.revised_model`. The script never trains in the original namespace. [Revised model card](evidence/independent/research/post-fix/v5/training/model-card.json) · [Complete five-seed v5 measurements](evidence/independent/research/post-fix/v5/five-seed.json) · [Unchanged v3 comparison](evidence/independent/research/model.json)

### ML-01 · High · Synthetic label mechanism dominates risk ranking

- **Description.** The simulator chooses a label, then sometimes deletes the citation or changes the answer according to that label. This creates a visible signal that may not exist in independent work. Missing evidence remains a legitimate review reason.
- **Evidence.** Defect prevalence was 75.60% among 23,880 submissions without evidence and 7.30% among 476,120 with evidence. Seed-42 forward IF AP fell from .3967 to .1530 on refitting without both evidence length and absence. Permuting evidence length alone gave .2147, permuting absence alone .2379. These two features are correlated. Permuting evaluation labels gave .1172, near prevalence .1177. A timing, domain and guideline model reached IF AP .1221. On complete-evidence submissions AP was .1097 and the threshold caught 377 of 7,963 defects. Among 7,685 difficult, slow controls, 1,390 correct attempts were flagged. [Full census, ablations, permutations and control slices](evidence/independent/research/model.json)
- **Affected files.** [Synthetic label generation](atlas/world.py), [model training](atlas/research/quality.py) and the [historical card](reports/research/chronological-full/model-card.json).
- **Business impact.** A reviewer can use these scores to prioritize this simulation. Applying the same threshold to real workers, or using observed synthetic detections as evidence of human labor savings, would be unsupported.
- **Reproduction procedure.** Run `.venv/bin/python -m scripts.independent.model_validation --output /tmp/atlas-independent-model.json` on the preserved signed v3 full world. Compare the forward full model, feature-removal refit, permutation controls and complete-evidence slice.
- **Recommended correction.** Retain human and random audits. The revised card discloses target-related missingness, constant features and overlapping dates. It publishes ordinal priority bins for heuristic scores and reserves Brier scoring for the supervised probability estimate. Validate a frozen model prospectively on independently labeled, consented operations before making generalization claims. **Status:** reporting and internal validation corrected. External validity remains open.

### ML-02 · Medium · A single model seed and grouped holdout understated uncertainty

- **Description.** The historical card tested task disjointness and feature drift, but its single IF seed and intermixed dates could not establish stability over randomness or forward transfer.
- **Evidence.** Independent grouped IF AP varied .3820–.3902. Forward IF AP varied .3939–.4068, ROC-AUC .7219–.7280 and F1 .4205–.4288 across five fits. A signed-seed replication produced exactly the historical capacities. [Independent results](evidence/independent/research/model.json)
- **Affected files.** [Historical training card](reports/research/chronological-full/model-card.json), [training code](atlas/research/quality.py), [independent experiment](scripts/independent/model_validation.py).
- **Business impact.** The forward ranking advantage over random review persisted in this world. Differences of a few thousandths of AP can arise solely from estimator randomness.
- **Reproduction procedure.** Run the ML-01 command. Inspect `original_sample.five_runs`, `forward.five_runs`, the fixed split sizes, seed values and task-cluster bootstrap.
- **Recommended correction.** Publish the per-seed and time-window results with the card and retain additional generator populations as an independent validation question. **Status:** this report supplies five fits per partition and a strictly future holdout. It makes no claim about five independently generated full worlds.

### ML-03 · High · The English intent holdout duplicated training strings

- **Description.** Synthetic speaker IDs were disjoint, while the prefix and phrase cycle reproduced every test transcript verbatim.
- **Evidence.** Pre-fix overlap 24/24 test, 0/24 validation. Accuracy was 24/24 on the published test and 8/16 on balanced, separately authored paraphrases. The corrected test uses separately written phrase banks per partition, gives 0/24 test overlap and scores 22/24. The unchanged audit paraphrases still score 8/16. [Before](evidence/independent/research/language.json) · [After, including the errors](evidence/independent/research/post-fix/language.json)
- **Affected files.** [Intent corpus, tokenizer and trainer](atlas/research/language.py), [historical intent card](reports/research/chronological-full/intent-card.json).
- **Business impact.** The original perfect result measured recognition of stored strings. Even the corrected performance is uncertain on new wording. Neither measures speech recognition or the accuracy of any language besides synthetic English.
- **Reproduction procedure.** Run `.venv/bin/python -m scripts.independent.language_validation --output /tmp/atlas-independent-language.json`. Examine normalized overlap, speaker overlaps, confusion and alternate errors. The retained baseline receipt uses the original version.
- **Recommended correction.** Enforce disjoint normalized transcripts and independently authored evaluation phrases. Keep standardized blind paraphrases outside training. **Status:** corrected for current training. Real participant generalization remains unmeasured.

## 10 · Executable benchmark

Independent code read all 1,000 contracts, every source and 2,000 archived trajectories. It parsed 1,900 submitted artifacts across seven file names, including XLSX formulas and actual row citations, and compared 100 archived SQL cases to an in-memory read-only copy of the bundled reference relation. It confirmed 1,000/1,000 careful successes and 300/1,000 shortcut successes with zero recorded outcome disagreements. Fifty changed-input families were executed anew and all agreed with the alternate grader. These are deterministic local baseline results. No commercial model ran. [Archived evaluation](evidence/independent/research/benchmark.json) · [Independent oracle](scripts/independent/benchmark_validation.py)

### BE-01 · Medium · A correct number could cite the wrong input

- **Description.** The original grader required a successful tool of the right type, but did not bind the observation to the contracted source or the save event to the returned bytes.
- **Evidence.** All 1,000 careful trajectories still passed with a different fixture reference in the successful read. All 1,000 incorrect numeric claims and all 1,000 missing saves already failed. Corrected grading rejects all 1,000 mismatched sources. [Before](evidence/independent/research/benchmark.json) · [After](evidence/independent/research/post-fix/benchmark.json)
- **Affected files.** [Suite runner and grader](atlas/research/benchmark.py), [replay consumer](scripts/verify-replays.py).
- **Business impact.** A source-grounding score could have credited a plausibly correct result with unrelated evidence.
- **Reproduction procedure.** Run `.venv/bin/python -m scripts.independent.benchmark_validation --output /tmp/atlas-regrade.json`. It regrades the preserved archive and changes the source reference for every passing careful run.
- **Recommended correction.** Bind ordered steps, read references, artifact name, byte count and checksum before grading content. **Status:** current grader enforces all five checks.

### BE-02 · Low · The spreadsheet grader rejected equivalent absolute references

- **Description.** A valid absolute range and the equivalent relative range addressed the same cells, but the historical grader accepted only an exact formula string.
- **Evidence.** All 100 absolute-range variants failed pre-fix and pass under the corrected grader. The regression test separately rejects malformed function names. [Before](evidence/independent/research/benchmark.json) · [After](evidence/independent/research/post-fix/benchmark.json)
- **Affected files.** [Workbook formula validator](atlas/research/benchmark.py), [regression tests](tests/test_independent_research.py).
- **Business impact.** Legitimate workbook outputs could receive false failures.
- **Reproduction procedure.** Run the BE-01 command. The audit reopens each workbook, rewrites its range, saves its new bytes and updates the corresponding save receipt.
- **Recommended correction.** Accept bounded equivalent references, preserving function, column, start and end checks. **Status:** corrected. Support for arbitrary equivalent Excel expressions is outside the grader's declared grammar.

### BE-03 · Medium · Historical domain variety was mostly formatting

- **Description.** The suite had 100 cases in each of ten domains, 50 disjoint domain/operator template labels and 1,000 parameterizations. All ten domains used the same three-field row schema and five active-row calculations. The web, Excel, SQL and memo artifacts were real. A “software” case still reduced to one aggregate over active rows.
- **Evidence.** The archive census found exactly 200 cases for each of sum, minimum, maximum, count and mean. Version 2 adds 1,000 required domain workflow results. Independent checks cover receipt subset reconciliation, revision deduplication, signed invoice/tax recalculation, SQL anti-join, effective clause selection, constrained supplier comparison, shortest link path, state transition replay, paired change and critical path. All 1,000 incomplete domain judgments failed in both graders. [Original census](evidence/independent/research/benchmark.json) · [Fresh suite and independent grading](evidence/independent/research/post-fix/domain-benchmark.json)
- **Affected files.** [Benchmark contracts, baselines and traces](atlas/research/benchmark.py), [new domain tasks](atlas/research/domain_workflows.py), [independent domain oracle](scripts/independent/workflow_oracle.py).
- **Business impact.** Agents that only compute aggregates previously appeared competent across ten occupational categories. Scores still measure bounded local exercises rather than job readiness.
- **Reproduction procedure.** Run `.venv/bin/python -m scripts.independent.current_suite`. It builds an isolated suite and regrades its archived files and domain decisions without calling the production reference evaluator for independent judgments.
- **Recommended correction.** Require executable domain-specific decisions, preserve the reference input and vary the underlying case parameters. **Status:** implemented and checked on all 1,000 new contracts. The versioned baseline remains two hand-authored deterministic agents. Domain mechanisms recur across partitions. Aggregate-family labels are disjoint. New human ratings, independent task authors and live model competence remain separate evidence.

## 11 · Future multilingual collection

In isolated databases, a fictional contributor registered purpose and consent version, uploaded a non-speech calibration tone, supplied transcript and translation placeholders, and marked a timed segment. An unrelated contributor was denied audio access. A QA verifier and expert disagreed. Neither could adjudicate their own earlier vote. A third expert resolved it. Withdrawal blocked source and release, and created a linked remediation record. No real native linguistic verification occurred. [Baseline and corrected participant-fixture checks](evidence/independent/research/post-fix/language.json)

### LC-01 · High · Active consent did not enforce the speaker's purpose

- **Description.** Release eligibility checked active consent and verification while ignoring the recorded purpose. A fictional internal-only speaker explicitly excluded client redistribution.
- **Evidence.** The original sandbox froze and published that recording, and the client received identical tone bytes. Corrected internal-only freeze returns 409. A separately opted-in speaker permits delivery with the actual purpose and version in the package. Changing the purpose or version blocks download, as does withdrawal. A legacy record without an explicit grant defaults to withholding. [Before](evidence/independent/research/language.json) · [After](evidence/independent/research/post-fix/language.json)
- **Affected files.** [Consent schema](migrations/080_language_consent.sql), [collection](atlas/language_collection.py), [releases](atlas/releases.py), [read authorization](atlas/downloads.py), [snapshot transfer](atlas/postgres_snapshot.py) and [collection UI](web/src/Language.tsx).
- **Business impact.** A real deployment using the former behavior could redistribute participant material beyond permission. This demonstration used no real participant or outside recipient.
- **Reproduction procedure.** Run the ML-03 command. It performs both grant branches using separate pseudonyms, actual tokens and a disposable local release. The snapshot regression separately checks active internal-only samples and a pre-grant-schema database.
- **Recommended correction.** Require affirmative client delivery and transfer consent for the recorded purpose and version, recheck on every read and withhold pre-grant language packages. Preserve internal annotation access while consent remains active. **Status:** corrected. Atlas cannot recall a copy already delivered. Human operators must manage recipients and withdrawal remediation.

### LC-02 · Medium · There was no path to recognize future qualified linguistic reviewers

- **Description.** A hard-coded language check prevented Ehugbo verification altogether. Other languages accepted role membership alone. Neither behavior establishes language and dialect competence for authentic future participants.
- **Evidence.** The new qualification table is empty on installation. For an invented future-language fixture, an unqualified expert and the same expert qualified for a different dialect both received 409. An independently documented role-matched appointment for the fixture language and dialect permitted the workflow. The seeded Ehugbo speaker count remained zero. [Fixture evidence](evidence/independent/research/post-fix/language.json)
- **Affected files.** [Qualification and collection](atlas/language_collection.py), [schema](migrations/080_language_consent.sql), [operator forms](atlas/op_catalog.py).
- **Business impact.** Without this control the application could neither distinguish qualified future verification from role membership nor activate a legitimately qualified Ehugbo reviewer.
- **Reproduction procedure.** Run the ML-03 command and inspect `future_qualification_fixture`. The lead records a fictional appointment, the independent verifier operates under a different identity, and no claim of real linguistic skill is made.
- **Recommended correction.** Require scoped, documented qualifications for participant-language review and adjudication. Permit administrative revocation and continue withholding unverified material. **Status:** implemented. Recruiting speakers, obtaining informed consent, verifying competence evidence and independent approval in a real community require external human participation.

## Reproduction and retained evidence

Python entry points use the project virtual environment and no network. The independent scripts accept explicit output paths for published-baseline comparisons. The original v3 SQLite, revised v5 source and archived benchmark are read-only inputs to these audits. Fresh scorecards and post-fix experimental outputs are under a separate directory.

- [Five-seed experiment and controls](scripts/independent/model_validation.py) and [all measurements](evidence/independent/research/model.json)
- [Original replay archive](reports/research/benchmark-replays.zip), [corrected scorecard](evidence/independent/research/post-fix/suite/benchmark.json) and [new replay archive](evidence/independent/research/post-fix/suite/benchmark-replays.zip)
- [Actual operating and research tests](evidence/independent/research/post-fix/regressions.txt), [focused regressions](evidence/independent/research/post-fix/focused-tests.txt) and [disposable browser transactions](evidence/independent/research/post-fix/browser/primary-actions.json)


## Final compatibility and browser checks

Preparing a private copy of the actual pre-0003 demo advanced Alembic from `0002_scheduling` to `0003_language_consent`. Both original score rows and six original model/report/archive files retained their checksums. Startup added quality 1.2 and Office Suite 2.0 beside quality 1.1 and Office Suite 1.0, and a second prepare added nothing. Independent rating of a historical trace showed the exact archived v1 prompt. The live UI exposes version selectors. The CLI recomputed both historical and current workbook case 201 from the appropriate stored contracts. [Legacy upgrade and hashes](evidence/independent/research/post-fix/legacy-upgrade.json) · [CLI replay checks](evidence/independent/research/post-fix/cli-replays.json)

The following commands used isolated stores or read-only archives. Browser work used ephemeral loopback ports.

| Command | Observed outcome |
|---|---|
| `.venv/bin/python -m scripts.independent.legacy_research` | Original files and historical rows preserved, historic rating matched its pinned contract |
| `.venv/bin/python -m pytest -q tests/test_migrations.py tests/test_independent_research.py tests/test_research.py tests/test_postgres_snapshot.py tests/test_ops_workflows.py tests/test_dataset_workbench.py tests/test_pg_downloads.py` | 59 passed, one PostgreSQL integration case skipped because its live URL was absent during this sweep. A subsequently added authenticated rating regression has a separate receipt below |
| `.venv/bin/python scripts/research_browser.py` | Six Chromium workflows, including a second authenticated rater and saved domain workflow replay, passed with zero browser exceptions |
| `.venv/bin/python scripts/language_browser.py` | Chromium confirmed affirmative versus withheld transfer permission, empty Ehugbo coverage, real playback of a generated tone, time-interval persistence and blocking on withdrawal |
| `.venv/bin/python scripts/primary_action_browser.py` | 73 distinct browser actions. The combined coverage receipt accounts for all 58 catalog mutations and twelve independent database checks |
| `npm run build` | TypeScript type checking and the production bundle completed. Vite warned about the main chunk size |

[Aggregate Python tests](evidence/independent/research/post-fix/final-regressions.txt) · [Focused independent tests](evidence/independent/research/post-fix/independent-tests.txt) · [Research browser](evidence/independent/research/post-fix/browser/research.json) · [Consent browser](evidence/independent/research/post-fix/browser/language.json) · [Catalog browser coverage](evidence/independent/research/post-fix/browser/primary-actions.json)

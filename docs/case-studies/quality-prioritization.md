# Which submissions should reviewers inspect first?

On a simulated queue with more submissions than review slots, I would use risk ranking to find defects and keep a separate random sample to estimate overall quality. The first decision rewards finding unusual work. The second needs a sample in which ordinary submissions can be selected, too.

## Compare policies at the same capacity

Atlas regenerated two separate full histories of 500,000 attempts at seed 42, then fitted the current trainer against each. The generator writes a protected label for each attempt, including arithmetic discrepancies, missing source ranges and unsupported units. A detection below means the selected attempt had a generator-assigned defect. Retries count as distinct submissions but stay with the same task when partitioning.

| Generator and held-out population | Slots per policy | Rules | Logistic | Isolation Forest | Random |
|---|---:|---:|---:|---:|---:|
| v3 · 6,166 attempts, 651 defects | 925 | 270 | 292 | 302 | 109 |
| v5 · 6,240 attempts, 714 defects | 936 | 311 | 335 | 354 | 100 |

In v3, the forest found **193 additional defects**, or 2.77 times the yield of the review lottery. With v5's revised history and sampling frame, it found **254 additional defects** at 3.54 times the yield. Even so, **582 of the 936** v5 forest selections were correctly labeled submissions that still consumed a review slot. The two rows are separate experiments. [Reproduced results, manifests and population counts](../assets/evidence/quality-review.json)

![The quick demo compares four review policies on its smaller held-out population](../assets/quality-comparison.webp)

The screenshot shows the smaller v2 application demo. It allocates 112 slots per policy across 744 held-out attempts. The table above reports the full-profile experiments.

## Can the ranking travel?

The trainer sampled whole tasks by a stable hash. It withheld designated contributor and template groups, fitted preprocessing on training data and ranked the remaining test submissions using eight submission-time features. These include difficulty, elapsed time, latency, text lengths and missing evidence. The feature test changes hidden labels and reviewer outcomes and verifies that the input vector stays identical. The task-overlap check found zero shared tasks between partitions. Dates overlap in the grouped experiment. [Trainer](../../atlas/research/quality.py) · [Feature leakage test](../../tests/test_research.py)

All v5 rankings used 936 slots. Across seeds 11, 23, 42, 71 and 101, random review found 89–109 defects and the forest found 350–364. Equal-priority ties used seed 657. On a separate, strictly later v5 test window, removing evidence length and missingness reduced the seed-42 forest’s average precision from 0.406 to 0.154. The simulator frequently leaves evidence blank when it generates a defect. A reviewer could use that cue, but real submissions may exhibit a different relationship. [Independent evaluator](../../scripts/independent/model_validation.py) · [Five-seed results and forward test](../assets/evidence/quality-review.json)

For an overall estimate, the operating workflow draws a separate five-percent simple random sample of scored attempts using seed 431. Client release acceptance has its own frozen audit frame. Applying the defect rate in a risk-selected queue to all submissions would overstate prevalence here. [Audit design](../annotation-and-audit.md)

## Reproduce both full profiles

Run from the repository root with the project's Python environment active. These commands generate local databases, refit each model and independently evaluate five seeds. The review counts are in `verification/training/model-card.json` under `equal_review_capacity`. The five-seed and ablation results are in `verification/five-seed.json`.

```sh
run=$(mktemp -d)
for version in 3 5; do
  db="$run/v$version/atlas.sqlite"
  python scripts/generate_world.py --profile full --generator-version "$version" \
    --seed 42 --end-date 2026-11-30 --db "$db" --report-dir "$run"
  python -m scripts.independent.revised_model --db "$db" \
    --out "$run/v$version/verification"
done
```

The recorded generators took about four minutes each on this host when run concurrently. Each operational database is roughly 0.6–0.7 GB before the trainer's temporary copy and labels. [Population census SQL](../examples/profile-census.sql) · [All case studies](index.md)

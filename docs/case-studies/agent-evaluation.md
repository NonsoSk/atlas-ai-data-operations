# When a saved answer is wrong

A local agent reports that it summed the active orders and saved its work. What evidence would justify accepting that result? In Atlas case 302, both programs read the order book, completed a second SQL task and saved a valid JSON file. One answer was 305 units too high.

## Follow case 302

The contract asks for two things. Sum the active orders and cite their IDs in `result.json`. Then identify eligible orders with no matching delivery. The four active rows add up to **1,731 units** (245 + 703 + 221 + 562). Both agents returned the correct undelivered orders, 13, 16, 22 and 23.

| Recorded action | Careful policy | Shortcut policy |
|---|---|---|
| Read order source | Four active rows | Five rows, including inactive `order-01` worth 305 |
| Resolve missing deliveries | Four eligible IDs | Same four IDs |
| Save `result.json` | 1,731 units, four source IDs | 2,036 units, five source IDs |
| Executable decision | Pass | Wrong result or source evidence |

![Local benchmark player showing the careful policy’s recorded steps for SQL case 302](../assets/benchmark-trace.webp)

The grader binds the successful read to the contracted source and the final save to the file name, byte count and checksum. It opens the JSON, checks the saved state, unit, case ID, eligible source IDs and numeric result, and checks the separate domain operation. A rule that only looked for three successful actions would accept both traces. [Both actual files and traces](../assets/evidence/benchmark-comparison.json) · [Shortcut replay screen](../assets/benchmark-false-completion.webp) · [Grader](../../atlas/research/benchmark.py)

## What did the suite measure?

Office Suite 2.0 generated 1,000 contracts across ten domains from 50 domain/operator families, each with 20 parameterizations. Two hand-written Python policies executed all 1,000 contracts each. The careful policy passed 1,000. The shortcut policy passed 300, saved 600 incorrect results and failed to support completion in 100 cases. A separately implemented grader agreed on all 2,000 outcomes. Changed inputs in one case per family passed all 50 independent checks with the careful policy. [Measured outcomes](../assets/evidence/benchmark-comparison.json) · [Independent grader](../../scripts/independent/benchmark_validation.py)

I would use this suite to catch regressions in a grader or local workflow. Both policies and all source fixtures are programmed. Domain mechanisms recur across splits, and latency measures local execution. External model performance, human judgments and job readiness remain unmeasured. [Domain operations](../../atlas/research/domain_workflows.py)

## Reproduce the two decisions

From the repository root with the project's Python environment active, these commands create a disposable replay bundle and independently grade it. The replay command then opens the stored file and grades it again.

```sh
run=$(mktemp -d)
python -m scripts.independent.current_suite --output-dir "$run/office"
for agent in careful shortcut; do
  python -m atlas.research replay --case 302 --agent "$agent" \
    --archive "$run/office/suite/benchmark-replays.zip"
done
```

Open `$run/office/domain-benchmark.json` for independent counts. Inside the ZIP, both files are named `cases/0302/<agent>/result.json`. The browser player shows recorded actions from this local simulation. [All case studies](index.md)

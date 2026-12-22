# Atlas

**AI data operations, evaluation and delivery**

I built Atlas to answer a project lead’s question. When an AI demonstration looks finished, what evidence would justify sending it to a client, and what would a correction cost?

In the Northstar exercise, a contributor submitted an invoice total of $208.00. A reviewer traced the error to a missing $12.50 credit. The corrected $195.50 answer passed independent review and audit. Delivering that one task earned $30.00 against $22.01 in costs, improving the pilot by **$7.99**. The project still showed a **$622.33 cumulative loss**. All clients, workers, payments and evaluation labels in Atlas are **simulated**.

![Northstar project-lead dashboard after the correction, showing 143 accepted tasks and $3,030 in recognized simulated revenue](docs/assets/operations-dashboard.webp)

## Watch the 90-second demo

Follow the $12.50 credit from the invoice to the client’s decision. The silent recording shows **Emmanuel Ibe** signed in as **Project lead**.

https://github.com/user-attachments/assets/5d0a558f-7e8d-4739-99c7-51a1c180b1e4

[Download the MP4](https://raw.githubusercontent.com/NonsoSk/atlas-ai-data-operations/main/docs/assets/northstar-walkthrough.mp4) · [Read the timed walkthrough](docs/northstar-demo.md#a-90-second-walkthrough) · [Run locally](#run-locally) · [Inspect the evidence](docs/reproduction.md)

## Five case studies

| Case study | Decision and evidence |
|---|---|
| [Northstar delivery](docs/case-studies/northstar-delivery.md) | Should the client accept task 5098? Follow the invoice cells through two submissions, two reviews, a frozen release, one independent audit and one revenue posting. |
| [Staffing and profitability](docs/case-studies/staffing-profitability.md) | Can 148 contributors meet a target of 50,000 accepted tasks in 40 working days? With 27 reviewers the workbook forecasts 35,882. At 39 it reaches the target, but only 640 of 1,500 simulated trials finish on time. |
| [Quality prioritization](docs/case-studies/quality-prioritization.md) | How should reviewers spend 936 investigation slots? On the v5 held-out population, Isolation Forest surfaced 354 simulated defects. A random draw found 100. The study examines false positives and the effect of missing source evidence. |
| [Agent evaluation](docs/case-studies/agent-evaluation.md) | Did the agent complete the SQL task it claimed to finish? Two deterministic policies ran 1,000 cases each. On case 302 both saved a file. Reading the file revealed that one had counted an inactive order. |
| [Language data and consent](docs/case-studies/language-data.md) | May a verified recording leave the project? Follow a synthetic tone through consent, independent review, speaker-level split assignment and withdrawal. Withdrawal blocked subsequent audio and release downloads. |

![Atlas benchmark player displaying the careful policy’s recorded SQL actions for case 302](docs/assets/benchmark-trace.webp)

## Architecture

A task can have several attempts. Reviews refer to an attempt, a release freezes its approved version, and the client decides on a release item. This lets a lead recover the original mistake and reconcile the final fee without counting it twice.

```mermaid
flowchart TD
    A[Approved client requirement] --> B[Task and submitted artifact]
    B --> C{Independent review}
    C -->|Return| D[Corrected attempt]
    D --> C
    C -->|Accept| E[Frozen release and independent audit]
    E -->|Gates pass| F[Publish package]
    F --> G{Client decision}
    G -->|Return| D
    G -->|Accept| H[Recognize task revenue once]
```

The React and TypeScript client uses Vite, TanStack Query and Recharts. FastAPI serves the built client and handles scoped requests. The native workflow runs on SQLite with write-ahead logging. The optional PostgreSQL registry stores release bytes, and separate PostgreSQL snapshots support analysis. Python research code uses scikit-learn for the QA comparison. [Architecture and failure recovery](docs/architecture.md) · [Entity relationships](docs/entity-relationships.md)

```mermaid
flowchart LR
    UI[React client] --> API[FastAPI]
    API --> D[Python domain services]
    CLI[Atlas CLI] --> D
    D --> DB[(SQLite)]
    W[Background worker] --> DB
    W --> R[Reports and model artifacts]
```

## Run locally

From a clean checkout, use **Python 3.14** with venv and pip. On first use the launcher installs the pinned packages from your configured package index or local wheel source. It serves the included frontend build.

```sh
python3 atlasctl.py demo
```

Open `http://127.0.0.1:8765/`, select **Project lead**, then **Open workspace**. Choose the Northstar overview and open the accepted-volume detail. Stop the instance with `python3 atlasctl.py stop`. For a named disposable copy, alternate port, backup or reset, see the [operator guide](docs/operations.md).

## Generate the dataset

The quick demo uses generator v2 and seed 42. To reproduce the larger v5 experiment after installing the project environment, run the following from the repository root on macOS or Linux. It writes to a fresh temporary directory.

```sh
run=$(mktemp -d)
.venv/bin/python scripts/generate_world.py --profile full --generator-version 5 \
  --seed 42 --db "$run/full/atlas.sqlite" --report-dir "$run/receipts"
sqlite3 -header -column "$run/full/atlas.sqlite" < docs/examples/profile-census.sql
```

The full history has **500,000 submission attempts, 350,000 reviews and 100,000 simulated payments**. It includes repeat attempts on the same task. The million-attempt stress profile is a separate run. [Population census](docs/assets/evidence/profile-census.json) · [Generator parameters](docs/synthetic-world.md)

## Testing and limits

With the Python environment installed, run the regression suite. Frontend tests and rebuilds use Node 22 or newer and npm.

```sh
.venv/bin/python -m pytest -q tests
npm ci
npm test
npm run build
```

The documented macOS run passed **115 Python tests** and four subtests. Two optional PostgreSQL checks were skipped in that run and passed in a disposable PostgreSQL 18 cluster. All three frontend tests and all 17 stages of the full verifier passed. Native Windows execution remains outstanding. The independent assessment classified 50 requirements as verified, 66 as partial and one as blocked. External model quality, production deployment and authentic Ehugbo speech collection remain unverified. [Verification receipt](docs/assets/evidence/publication-checks.json) · [Independent requirement assessment](REQUIREMENT_GAP_ANALYSIS.md)

## Author

I’m **Emmanuel Hyacinth Ibe**, the Atlas project owner. I set the delivery and evidence requirements and used Codex extensively to implement the application, test the workflows and prepare the documentation. No open-source license has been selected. [Documentation index](docs/index.md) · [Dependency license inventory](docs/dependency-licenses.md)

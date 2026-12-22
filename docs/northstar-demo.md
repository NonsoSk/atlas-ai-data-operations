# Northstar Office Agent demonstration

Synthetic data • Portfolio simulation

Northstar buys 50,000 distinct accepted office-agent demonstrations in eight weeks across fifteen domains. Its signed requirement sets a 98% audited correctness floor. The quick simulation is a mid-project snapshot. The small evidence pilot has its own signed domain quota. Delivering that pilot leaves the larger contract open.

## Open a fresh, isolated copy

From the repository run `python3 atlasctl.py demo --name northstar-tour --port 8767` on macOS/Linux. On Windows use `py -3.14 atlasctl.py demo --name northstar-tour --port 8767`. Open **http://127.0.0.1:8767**. The default copy uses port 8765. Change accounts with the account menu in the lower sidebar. Separate browser profiles keep sessions independent. The generated password is private to the named local copy. The workforce records, decisions, payments and commercial terms in this exercise are fictional.

Choose Northstar Office Agent in the project switcher. On the default seed its project ID is 1, its pilot domain ID is 7, and its initial clock is December 1, 2026 UTC. Select **Project lead** to open the workspace as **Emmanuel Ibe**. The walkthrough shows this account in the bottom-left corner. The simulated workforce records retain the worker name Ari Lake 001. The quick-profile contributor is Ari Fenn 005, the reviewer Ari Moss 101, the auditor Ari Cove 132 and the client Ari Quill 134. Numeric record IDs created by interactive actions depend on preceding actions. Search by the titles supplied below.

## A 90-second walkthrough

This silent recording revisits task 5098 and release 3 after client acceptance in the demo profile, generator v2, seed 42.

https://github.com/user-attachments/assets/5d0a558f-7e8d-4739-99c7-51a1c180b1e4

[Download the MP4](https://raw.githubusercontent.com/NonsoSk/atlas-ai-data-operations/main/docs/assets/northstar-walkthrough.mp4). The table below gives the timing for each scene and uses simulated USD. Open any still for a full-size view.

| Time | On screen | What to say |
|---|---|---|
| 0–10 s | [Operations overview](assets/operations-dashboard.webp) | “Northstar has accepted 143 tasks toward a 50,000-task contract. One spreadsheet task explains why it matters what we count as accepted.” |
| 10–24 s | [Source evidence for task 5098](assets/invoice-evidence.webp) | “The ledger asks for a total in cents. B2 and B3 add to $208.00. B4 is a $12.50 credit. Leaving out that last row overstates the invoice.” |
| 24–52 s | [Two saved attempts](assets/corrected-review.webp) | “The reviewer returned the first attempt. The contributor submitted $195.50 and cited B2 through B4. The reviewer accepted the correction. We can still open both answers and see exactly what changed.” |
| 52–67 s | [Client decision on release 3](assets/signed-release.webp) | “QA audited the corrected record. The client accepted one item. Atlas recognized $30. Two submissions, two reviews and an audit cost $22.01, so this task contributed $7.99. The engagement still had a $622.33 cumulative loss.” |
| 67–90 s | [Staffing scenarios](assets/staffing-scenarios.webp) | “More reviewers improve throughput. In this simulation, adding twelve raises expected accepted work from 35,849 to 48,029. Only 42.7% of the trials finish on time. I would check specialist capacity before committing to the deadline.” |

## Two-minute read-only tour

1. Enter as **Project lead**. On **Overview**, read the accepted count and the first-pass numerator and denominator. Select **Show data** to inspect the six monthly observations behind the production trend. A fresh demo starts with 142 accepted tasks. The recording starts after the correction.
2. Open **Dataset releases → Office evidence pilot**. Expand **Release gates → Checks** and inspect the sample size. Open **Quarantined evidence pilot** to see a frozen release with a failed gate. Both are available immediately after seeding.
3. Open **Finance & planning → Staffing scenarios**. Compare baseline and extra reviewers in the **Expected accepted**, **On time** and **Binding constraint** columns. The scenario table is a simulation. Ledger totals appear separately under **Billing and expense approvals**. A narrow screen puts navigation behind the menu button. [Mobile dashboard](assets/dashboard-mobile.webp) · [Project lead in the mobile menu](assets/dashboard-mobile-account.webp)

## Ten-minute hands-on workflow

Use a fresh namespace and the named roles below. The account control at the bottom of the sidebar lets you switch roles. You can also use separate browser profiles. Atlas checks each decision against the signed-in account. [Full role matrix](access.md)

| Step | Action | Check the result |
|---|---|---|
| 1. Clarify the brief | As **Client**, request a change in **Client briefs** titled “Add a source range”. Give the downstream use “Replay the spreadsheet cells”. As **Project lead**, open it, add a clarification, and estimate an immediate rollout (220,000 cents, three days). Describe a phased Harbor pilot in the alternative text and record the reason for choosing it. As **Client**, sign the proposal. As **Project lead**, launch the pilot for Harbor using field `source_range`, a guideline to cite the range and a rubric to include the credit. | The signed proposal and revised guideline remain available. Scope matters. The browser exercise creates its invoice task in the separate `Pilot` cohort and retains guideline v1. |
| 2. Create a task | As **Project lead**, open **Task queue → Create task**. Name it “Northstar signed credit walkthrough”. Set domain `7`, kind `spreadsheet`, cohort `Pilot`, one required review and due date `2026-12-05`. Record its task ID. | Open the record to see `northstar-ledger.csv`, including the −1,250 cents in B4. |
| 3. Return the first answer | As **Contributor**, claim the task and submit `20800`, tool `spreadsheet`, evidence `Northstar sheet cells B2:B4 including credit`, active minutes `12`. As **Reviewer**, open it in the review workspace and select **Record blind review → return**. Cite B4 and explain the omitted credit. | The first attempt now requires rework. |
| 4. Correct and review | As **Contributor**, submit `19550` with the same tool, evidence and minutes. As **Reviewer**, accept the second attempt after recomputing the three signed values. | Under the task's **Attempts** section, expand both rows. Two attempt IDs point to the same task. |
| 5. Audit and deliver | As **Project lead**, freeze a named pilot in **Dataset releases**, entering the **task ID** and a reason. As **QA analyst**, open the release, check the source and **Record sample audit** with the task ID, outcome `correct` and a rationale. As **Project lead**, publish with a reason. | The one-item sample is a census of this pilot. The independent audit and release gates protect the transition to published. |
| 6. Accept and reconcile | As **Client**, open the release in **Client portal**, download its package and accept that task with a reason. Switch to **Project lead** and reopen **Overview**. For exact cents, run `python3 atlasctl.py report --name northstar-tour`. | The accepted count increases by one. The scoped report includes $3,030.00 earned and $3,652.33 in attributable cost in this scenario. It writes `report-data.json`, the executive PDF and companion summaries under `reports/northstar-tour/`. |

The browser regression uses separate lead, client, contributor, reviewer and QA sessions. Its titles and IDs in the screenshots come from the test fixture. [Executable walkthrough](../scripts/browser.mjs) · [Browser run receipt](assets/evidence/browser-tour.json)

For a client-return exercise, decline the first published item before accepting it. Request clearer currency evidence, have the contributor correct the task, and repeat independent review. Freeze the same release name with the preceding release ID as its parent, then audit and publish the successor. The package for each version retains its own contents. The client decides each item separately. The release item's task ID controls recognition. For an incident exercise, open the existing Juniper hold and inspect the affected cohort, owner and communication deadline before assigning remediation.

To exercise blind adjudication, create a second task with two required reviews. Record an accept and a return from the distinct local identities `reviewer` and `reviewer2`. The API supports these logins with the namespace password through `POST /api/login`. The standard role picker uses the primary reviewer. In **Expert adjudication** compare anonymous votes and cite the pinned rubric when recording a decision. A participant can appeal a closed decision. For a quick UI demonstration, open a preseeded dispute directly as expert.

## Additional reproducible checks

- In Workforce, assign a blinded practice assessment to a contributor. Open the worker's scoped assignments, read the public cells, return a signed total and source range. Operations staff can record a reasoned qualification, approve a shift or assign training. Restriction requires human evidence. The worker can appeal it and a different decision maker must resolve it.
- For multilingual lineage, register a **synthetic** English speaker in Dataset releases, record the consent scope and create an unverified transcript. Use independent qualified reviewers and record the client-delivery permission before including a verified sample ID in a release freeze. Withdrawing consent blocks future collection and exports, suspends prior downloads and opens a remediation action. Ehugbo starts empty.
- For negative cases, use the already-failing pilot, try to publish before its independent audit, or try to overwrite an audit result. Identical frozen record content cannot be resampled under a different name.
- Calculate the current dollar/unit allocation by reading posted ledger cents and distinct accepted task IDs. Legacy simulated revenue and interactive billing share the duplicate-recognition guard.
- Run `python3 atlasctl.py test-e2e` for browser session coverage. Run `.venv/bin/python -m pytest tests/test_ops_workflows.py -q` for transaction, simultaneous claim, role isolation, sampling and package tests on disposable databases. Use `.venv\Scripts\python.exe -m pytest tests/test_ops_workflows.py -q` on Windows.

## Restore the demonstration

Run `python3 atlasctl.py stop --name northstar-tour` to stop its service. Use `python3 atlasctl.py backup --name northstar-tour` and `python3 atlasctl.py restore-test --name northstar-tour` before resetting if you need a copy of changes. Run `python3 atlasctl.py reset-demo --name northstar-tour` and then the original demo command. Reset checks the disposable namespace marker and restores the signed fixture copy.

## Evidence and boundaries

The local generator, deterministic agent comparisons and labor forecasts use synthetic inputs. Model outputs are offline test measurements on those fixtures. User ratings, economic events and client sign-off are simulated. The Northstar pilot does not demonstrate satisfaction of the 50,000-task full-contract target. The browser path renders each workspace and submits the cross-role decisions through its forms. It uses authenticated reads to locate records and check the release download. The independent transaction suite also exercises rejected delivery, correction and duplicate billing. [Browser driver](../scripts/browser.mjs) · [Transaction tests](../tests/test_independent_finance.py)

### Exercise a recorded language sample

In **Dataset releases → Language collection**, register a synthetic speaker with a purpose and consent version. Age-band coverage is optional and counted only with explicit consent. Select **Collect audio**, use the bundled `fixtures/media/signal.wav`, transcribe and translate it as `[tone]`, and choose an audio-alignment intent. The fixture contains a generated tone. The same panel can capture up to ten seconds from a locally authorized microphone and save a 16 kHz mono PCM WAV. A browser microphone permission is required only for recording. Upload works independently.

Inspect the recording, listen and seek, then annotate the 150–430 ms interval. Use independent QA and expert sessions to verify the same sample without earlier votes. A disagreement moves it to adjudication by a distinct expert, available as `expert2` through local login. A returned sample can be corrected by creating a new sample linked to the earlier ID. A verified sample's frozen release contains its original WAV bytes, digest, segments, transcript, translation, intent, language, split and signed consent version. Withdrawing consent blocks server playback and package access. Previously downloaded copies require the recorded remediation process.

For this specific browser test, run `.venv/bin/python scripts/language_browser.py` after `npm run build`. It starts an isolated loopback namespace, supplies Chromium with a generated microphone signal and leaves a trace in `evidence/browser/language.json` only when its assertions pass. No microphone hardware or real participant is needed.

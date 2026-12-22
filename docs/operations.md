# Operator runbook

Atlas runs against synthetic client, workforce, payment and evaluation records. The native demo keeps its service and role chooser on loopback.

## Prerequisites and scope

Use Python 3.14 with pip and venv. The first install needs access to the dependency repositories. Subsequent ordinary demo launches use the installed environment and built assets. Node 22 or newer and npm are needed for source rebuilds and browser tests. Run from the repository root. On Windows replace the leading `python3` in each command with `py -3.14`; subcommands and flags are identical. For an alternative interpreter location use the executable explicitly. Prefer a private local directory on a disk with several GiB available for full and stress. Store generated content in a path you control with `ATLAS_DATA_DIR`.

### First launch

```sh
python3 atlasctl.py demo
```

Open `http://127.0.0.1:8765`, choose **Project lead** and click **Open workspace**. Select **Northstar Office Agent**, then **Show data** on the production trend. The checked-in web bundle serves the interface. The launcher creates `.venv` and installs `requirements.lock` on the first launch. A successfully installed local checkout can subsequently start offline. The app supplies a separate namespace for each `--name`. On a machine already running Atlas, pick an unused port and a new name, for example `python3 atlasctl.py demo --name northstar-tour --port 8767` and `http://127.0.0.1:8767`.

To stop the default instance, run `python3 atlasctl.py stop --name demo`. To restart, repeat the original launch. To discard **only your disposable tour edits**, first stop the tour, then run `python3 atlasctl.py reset-demo --name northstar-tour` and repeat its named launch command. [Two-minute tour and hands-on workflow](northstar-demo.md#two-minute-read-only-tour) · [Role permissions](access.md)

### Operator commands

| Operation | Command |
|---|---|
| Check hardware, available disk and ports | `python3 atlasctl.py doctor` |
| Start the default disposable workspace | `python3 atlasctl.py demo` |
| Start an independent demo on another port | `python3 atlasctl.py demo --name workshop --port 8780` |
| Upgrade an existing named operating database | `python3 atlasctl.py migrate --name workshop` |
| Stop its service | `python3 atlasctl.py stop --name workshop` |
| Reset that namespace to its signed seed | `python3 atlasctl.py reset-demo --name workshop` |
| Create or replace that namespace's local backup | `python3 atlasctl.py backup --name workshop` |
| Recover that backup into a separate temporary DB and check it | `python3 atlasctl.py restore-test --name workshop` |
| Seed a new full namespace | `python3 atlasctl.py seed --profile full --seed 42 --name full` |
| Seed the 1M namespace | `python3 atlasctl.py seed --profile stress --seed 42 --name stress` |
| Validate user-facing operating data | `python3 atlasctl.py validate --name demo` |
| Train the local QA and language models | `python3 atlasctl.py train --name demo` |
| Run 1,000 benchmark cases with both local agents | `python3 atlasctl.py benchmark --name demo` |
| Recalculate planning alternatives | `python3 atlasctl.py simulate --name demo` |
| Generate reports from current economic evidence | `python3 atlasctl.py report --name demo` |
| Frontend dependencies, compilation, unit and integration checks | `npm ci` then `python3 atlasctl.py test` |
| Install a managed test browser | `npx playwright install chromium` |
| Isolated browser suite, screenshots, restart and download | `python3 atlasctl.py test-e2e` or `python3 atlasctl.py screenshots` |
| Run the regression and handover checks | `python3 atlasctl.py verify` |
| Reproduce a named clean installation in a temporary directory | `python3 scripts/clean_install.py` |

The CLI's `--port` applies to the demo. The browser suite uses the next port. Set `ATLAS_CHROME` to a local Chromium executable if Playwright's browser is unavailable. Generated models remain outside source control. Reference evidence is under reports and evidence. Repeated expensive research commands produce new measured runs. Browser verification creates and disposes its own named workspace. It never uses the default demo.

## Accounts and recovery

Launch with `demo` to enable the loopback-only role chooser. The program creates a high-entropy password in the private data directory; its value is omitted from screenshots and source control. Password login is available in foreground `serve` mode. Use the [access matrix](access.md) to check which account can see a workspace or submit a decision. A publication rerun matched all 150 project-workspace GET permissions (78 allowed, 72 forbidden) and the navigation for all ten roles. [Browser and role receipt](assets/evidence/browser-tour.json) A second independent reviewer uses login `reviewer2`. The separate client login `client2` can verify tenant scoping. Sessions expire after eight hours. A frozen economic clock makes duplicate or later real-world test runs comparable. An administrator can advance the economic clock in Audit trail with a reason.

Each namespace holds its signed baseline, mutable database, private evaluation companion and service metadata. The reset command checks the Atlas marker, stops that namespace's managed service and restores the baseline. Run demo again to restart. A manual foreground service should be stopped first. The online backup captures a consistent operating DB including immutable release bytes. The restricted instructor companion is reproducible from the same seed and is intentionally outside the operational backup. Keep backups private because the database contains local account hashes and session metadata. Keep the namespace password, instructor companion, mutable database, logs, downloaded packages and participant recordings outside Git. Use the bundled generated tone when demonstrating audio. Confirm the speaker’s permitted purpose and separate client-delivery consent before sharing a real recording.

If startup fails, inspect the namespace's service.log and doctor output. Choose a free port with `--port`. An existing namespace with different parameters requires a different name. To resume a long seed, repeat the original profile, seed and namespace. The generator validates the configuration and resumes committed groups. Invalid imports return row-specific errors. Preview again after correcting them. A stale edit requires reloading the record before making a new decision. A frozen release that fails audit needs a material correction and a new version. The release detail lists the blocking criteria.

## Container and deployment preparation

Run `docker compose up --build -d` to build the native SQLite implementation in a Linux container. A named volume retains the DB, and the host mapping is loopback-only. Container access uses role and generated password. Read the local password privately with `docker compose exec atlas cat /data/demo/demo-password.txt`. Stop with `docker compose stop`. A prior audit built and exercised the Docker image in an Ubuntu ARM64 guest, including restart and the optional PostgreSQL registry. Windows has a configured workflow and lacks a native execution receipt. [Platform evidence](../PRODUCTION_READINESS.md)

A future shared deployment needs organization SSO and managed secrets, protected transport, object storage with scoped downloads, migration and disaster-recovery drills, worker supervision, stricter tenant provisioning and a reviewed retention policy. Use separate app, worker, storage and analytics privileges. Production needs its own load, security, accessibility and privacy review and independent human labeling. No external deployment or publication was requested or performed.

## Verification receipts

After launching the default demo, `python3 scripts/check_handover.py` checks the local entry point, authenticates a fresh lead session, loads the portfolio and both baseline research scorecards, and revokes that session. Use `python3 atlasctl.py verify` for the full native suite. Run the command in a disposable checkout with an initialized demo namespace and the frontend/browser dependencies installed. It writes the sequential results to [final verification](../evidence/final-verification.json), [Python test results](../evidence/test-results.txt) and [browser receipts](../evidence/browser). The [clean installation script](../scripts/clean_install.py) clones the locally committed revision into a temporary directory, installs from the lockfiles, starts the included frontend, verifies scoped access, rebuilds the frontend and tests restoration. Run it from a Git checkout with Python 3.14, Node, npm, Git and access to package repositories.

The signed-release registry can also serve published bytes from a live PostgreSQL database, retaining session and consent checks at the application boundary. The optional two-file Compose configuration includes a schema initializer, private database network and separate application role. [PostgreSQL registry setup](postgresql-handover.md#optional-live-signed-release-registry)

### Restoring completed job downloads

Current operating backups embed the downloadable files for every completed job visible in the database snapshot. A missing source file fails the backup before it replaces the previous snapshot. Keep the resulting SQLite file private. `restore-test` checks the complete job inventory and content digests, and reports older backups as database-only. Copy or restore the verified database while the destination service is stopped. Then run `python3 atlasctl.py restore-artifacts --name workshop --output /absolute/path/to/backup.sqlite` against that matching database, before restarting. Repeating the command verifies existing files. Retain the signed baseline, private namespace configuration and any external PostgreSQL or training work directory separately. Downloadable model cards and job receipts are included. Private model binaries and separate generated populations require their own copies.

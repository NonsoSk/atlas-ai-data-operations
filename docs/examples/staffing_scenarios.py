"""Print the workbook and seeded simulation results used in the staffing case study."""
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from atlas.research.planning import DEFAULTS, simulate
from scripts.independent.finance_workbook import BOOK, CASES, fixture, oracle

# C16 is baseline reviewer count. C33 and C38 are the shared complexity and yield inputs.
cases = {name: (name, {}) for name in CASES}
cases.update({
    "37 reviewers": ("Baseline", {"C16": 37}),
    "38 reviewers": ("Baseline", {"C16": 38}),
    "39 reviewers at 80% yield": ("Twelve more reviewers", {"C38": 0.80}),
    "39 reviewers at 25% complex": ("Twelve more reviewers", {"C33": 0.25}),
})


def recalculate():
    result = {}
    with TemporaryDirectory(prefix="atlas-staffing-") as tmp:
        folder = Path(tmp)
        outputs = folder / "calculated"
        outputs.mkdir()
        sources = []
        for index, (scenario, edits) in enumerate(cases.values()):
            path = folder / f"case-{index}.xlsx"
            fixture(path, scenario, edits)
            sources.append(path)
        subprocess.run(["soffice", "-env:UserInstallation=" + (folder / "profile").as_uri(),
                        "--headless", "--convert-to", "xlsx", "--outdir", str(outputs),
                        *map(str, sources)], capture_output=True, check=True, timeout=180)
        for (label, (scenario, edits)), path in zip(cases.items(), sources):
            with_inputs = openpyxl.load_workbook(path, data_only=False)
            reference = oracle(with_inputs["Assumptions"], scenario)["Forecast"]
            forecast = openpyxl.load_workbook(outputs / path.name, data_only=True)["Forecast"]
            for address in ("C9", "C10", "C11", "C12", "C13", "C14", "C41", "C42", "C43", "C47"):
                assert math.isclose(forecast[address].value, reference[address], rel_tol=1e-10), address
            limits = {key: forecast[address].value for key, address in
                      {"contributor": "C41", "specialist": "C42", "reviewer": "C43", "budget": "C47"}.items()}
            result[label] = dict(
                case=scenario, changed_assumptions=edits, reviewers=forecast["C20"].value,
                days=forecast["C18"].value, accepted_tasks=forecast["C9"].value,
                gap=forecast["C14"].value, cost_usd=round(forecast["C11"].value, 2),
                earned_usd=round(forecast["C10"].value, 2), profit_usd=round(forecast["C12"].value, 2),
                binding_attempt_capacity=min(limits, key=limits.get),
                max_attempts={k: math.floor(v) for k, v in limits.items()},
            )
    return result


if __name__ == "__main__":
    trials = 1500
    seed = 42
    simulation = {}
    for name in CASES:
        run = simulate(DEFAULTS[name], seed=seed, trials=trials)
        simulation[name] = dict(mean_accepted=run["expected_accepted"],
                                reached_target=round(trials * run["deadline_probability"]),
                                trials=trials, seed=seed)
    print(json.dumps(dict(profile="Synthetic Northstar contract", workbook_sha256=hashlib.sha256(BOOK.read_bytes()).hexdigest(),
                          workbook=recalculate(),
                          monte_carlo=simulation), indent=2))

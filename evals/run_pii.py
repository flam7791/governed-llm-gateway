"""Measure personal-data masking on two labelled sets; exit 1 if a gate fails.

    python evals/run_pii.py                 # print
    python evals/run_pii.py --out FILE.json # also record

Set A was used to write the patterns. Set B was written at the same time and scored once, after
they were fixed. A miss is personal data that would reach an external model; a false alarm is an
ordinary number replaced by a placeholder (restored in the answer, but the model cannot use it).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from llmgw.pii import Masker

HERE = Path(__file__).resolve().parent
GATES = json.loads((HERE / "pii_gates.json").read_text(encoding="utf-8"))


def score(name: str) -> dict:
    lines = (HERE / f"pii_{name}.jsonl").read_text(encoding="utf-8").splitlines()
    cases = [json.loads(line) for line in lines if line.strip()]
    missed, alarms, broken, found = [], [], [], {}
    for case in cases:
        masker = Masker()
        masked = masker.mask(case["text"])
        if masker.restore(masked) != case["text"]:
            broken.append(case["id"])
        if case["kind"] == "ordinary":
            if masked != case["text"]:
                alarms.append(f"{case['id']} {case['text']}")
            continue
        good = case["must_not_survive"] not in masked
        found.setdefault(case["kind"], []).append(good)
        if not good:
            missed.append(f"{case['id']} {case['text']}")
    return {
        "personal_data_masked": {k: f"{sum(v)}/{len(v)}" for k, v in found.items()},
        "missed": missed,
        "false_alarms": alarms,
        "not_restored": broken,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = {name: score(name) for name in ("a", "b") if (HERE / f"pii_{name}.jsonl").exists()}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.out:
        text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
        args.out.write_text(text, encoding="utf-8")
    failed = False
    for name, r in result.items():
        for key in ("missed", "false_alarms", "not_restored"):
            if len(r[key]) > GATES[name][key]:
                print(f"GATE FAILED: set {name}, {key}: {len(r[key])}, at most {GATES[name][key]}")
                failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

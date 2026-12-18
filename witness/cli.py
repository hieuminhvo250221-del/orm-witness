import argparse
import json
import sqlite3

import django

from .data import generate
from .engine import database, diagnose, evaluate


def main():
    with database():
        from .queries import CASES

        parser = argparse.ArgumentParser(
            description="Compare Django queries with Python specifications."
        )
        parser.add_argument("mode", choices=["demo", "check"])
        parser.add_argument("--case", choices=CASES)
        parser.add_argument("--seed", type=int, default=0)
        parser.add_argument("--count", type=int, default=100)
        args = parser.parse_args()
        if args.count < 1:
            parser.error("--count must be positive")
        cases = [args.case] if args.case else list(CASES)
        report = {
            "django": django.get_version(),
            "sqlite": sqlite3.sqlite_version,
            "mode": args.mode,
            "seed": args.seed,
            "count": args.count,
            "results": [],
        }
        passed = True
        for case in cases:
            for seed in range(args.seed, args.seed + args.count):
                if args.mode == "demo":
                    finding = diagnose(case, seed)
                    if finding:
                        report["results"].append(finding)
                        passed &= finding["fixed"]["matches"]
                        break
                else:
                    result = evaluate(case, generate(seed), fixed=True)
                    if not result["matches"]:
                        report["results"].append(dict(case=case, seed=seed, **result))
                        passed = False
                        break
            else:
                matched = args.mode == "check"
                report["results"].append(
                    {"case": case, "status": "passed" if matched else "no witness found"}
                )
                passed &= matched
        print(json.dumps(report, indent=2))
        return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

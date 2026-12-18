# ORM Witness

[![Query checks](https://github.com/hieuminhvo250221-del/orm-witness/actions/workflows/test.yml/badge.svg)](https://github.com/hieuminhvo250221-del/orm-witness/actions/workflows/test.yml)

**Can a one-line fix for double counting silently lose payments?** Yes. Two payments of 100 cents give `SUM(DISTINCT cents) = 100`. The correct total is 200.

ORM Witness runs intentionally flawed Django queries against an independent Python specification, shrinks failures to small SQLite fixtures, and tests corrected queries against the same data. Each report includes the executed SQL, input rows, expected output and observed output.

[Read the patch review](REVIEW.md) · [Inspect a captured run](examples.json) · [Compare the implementations](witness/queries.py)

## Reproduce in a clean environment

With Python 3.12+ in an activated virtual environment, run from the repository root.

```sh
python -m pip install .
orm-witness demo --case distinct --seed 0 --count 1
orm-witness demo > report.json
orm-witness check --count 250
python -m unittest discover -s tests -v
```

For development use `python -m pip install -e .`. Each command opens a private in-memory database. No server, credentials or migrations are needed.

## Four review decisions

These numbers come from [the sample run](examples.json). Sizes count child records. Three parent orders stay in every trial, including empty ones.

| Case | Seed | Before → after | Evidence | Correction |
| --- | ---: | ---: | --- | --- |
| `fanout` | 0 | 14 → 3 | One refund of 50 becomes 100 across two lines | Aggregate payments per order before joining |
| `distinct` | 0 | 14 → 2 | Equal payments collapse to one | Preserve each payment identity |
| `split` | 1 | 9 → 2 | A shipped priority line and an unshipped ordinary line block dispatch | Require both conditions on the same row |
| `global` | 0 | 14 → 3 | Order 1 loses its payment when order 3 has two newer payments | Rank within each order |

## Reading the result

- `demo` scans from the given seed until it finds a mismatch for each selected candidate. It exits 1 if the search budget runs out or the repair fails on a reduced example.
- `check` compares corrected queries to Python across the requested seed range. A mismatch returns exit code 1 and prints the first failing seed per case. The two totals cases share one repair.
- To replay one trial, pass the same mode, `--case`, `--seed` and `--count 1`. Use the same Python and Django versions for exact reproduction. SQL text may vary across versions.

## Design and boundaries

[The generator](witness/data.py) varies child counts, duplicates, refunds, zeros and boolean combinations. [The engine](witness/engine.py) rolls back each trial. SQL capture covers query evaluation only. The reducer tries chunk deletion and finishes with single-row deletion until every remaining child is necessary to preserve a mismatch. This guarantees local minimality under deletion. A different deletion order can produce a smaller fixture.

This is a standalone, AI-assisted lab with synthetic application-level mistakes. The checks cover SQLite, integer cents and insertion order as a proxy for time. Production use would require testing the actual database backend, ordering contract and workload. The included examples make no claim of a defect in Django itself.

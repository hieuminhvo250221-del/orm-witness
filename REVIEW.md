# Patch review · Payment totals across two relations

**Decision — request changes on the DISTINCT patch.** Keep the line count, move payment aggregation into a correlated subquery and require both regression fixtures below.

## Failure path

The order listing needs one row per order, a line count and net payment cents. The original query joins two independent one-to-many relations. For two lines and one refund, the intermediate rows look like this.

| Order | Line | Payment | Cents |
| ---: | ---: | ---: | ---: |
| 3 | 1 | 1 | -50 |
| 3 | 2 | 1 | -50 |

Counting distinct line IDs returns 2, so a correct line count can mask a broken total. Summing the last column returns -100. The error enters when the joins multiply rows, before aggregation.

## Why the tempting patch fails

```diff
- Sum("payments__cents", default=0)
+ Sum("payments__cents", distinct=True, default=0)
```

The proposed patch handles the refund fixture. Now remove all lines and insert two independent payments of 100. The left join retains both payments. DISTINCT compares amounts, so only one 100 survives. This case isolates the patch defect from join multiplication.

Run `orm-witness demo --case distinct --seed 0 --count 1`. Compare the first order in the candidate and fixed arrays. Each tuple contains order ID, line count and net cents.

## Repair and merge criteria

[The totals implementation](witness/queries.py) restricts payments by outer order ID, clears default ordering, groups by order ID and selects one sum. The outer query sees a scalar independent of line multiplicity. Coalescing the scalar handles missing groups, including orders without children.

[Regression tests](tests/test_witness.py) check the two counterexamples, refunds, zeros, empty orders, isolation and a one-statement budget for totals. The two other policies exercise same-row exclusion and sliced prefetch. Inspect the second prefetch statement in [the report](examples.json) for ROW_NUMBER partitioned by order ID.

A single SQL statement can still perform many index lookups. Before adopting this approach on a busy listing endpoint, compare execution plans on representative data, including orders with unusually many children. An alternative for a full export is to preaggregate both relations and join those results. The current suite measures correctness and query count only.

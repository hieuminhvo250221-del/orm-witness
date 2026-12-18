import random
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    order: int
    priority: bool
    shipped: bool


@dataclass(frozen=True)
class Payment:
    order: int
    cents: int


type Rows = tuple[Line | Payment, ...]
ORDERS = (1, 2, 3)


def generate(seed: int) -> Rows:
    rng = random.Random(seed)
    rows = []
    for order in ORDERS:
        for _ in range(rng.randrange(5)):
            rows.append(
                Line(order, rng.choice([True, False]), rng.choice([True, False]))
            )
        for _ in range(rng.randrange(5)):
            rows.append(Payment(order, rng.choice([0, 100, 100, 250, -50])))
    return tuple(rows)


def shrink(rows: Rows, fails: Callable[[Rows], bool]) -> Rows:
    """Delete chunks, then individual children until no single deletion works."""
    width = max(1, len(rows) // 2)
    while width:
        for start in range(0, len(rows), width):
            smaller = rows[:start] + rows[start + width :]
            if fails(smaller):
                rows = smaller
                break
        else:
            width //= 2
    return rows

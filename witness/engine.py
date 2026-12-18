from contextlib import contextmanager
from dataclasses import asdict

import django
from django.conf import settings
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

from . import data


@contextmanager
def database():
    if settings.configured:
        raise RuntimeError("Run in a fresh process with private Django settings")
    settings.configure(
        INSTALLED_APPS=["witness"],
        DATABASES={
            "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
        },
        DEFAULT_AUTO_FIELD="django.db.models.AutoField",
    )
    django.setup()
    from .models import Line, Order, Payment

    try:
        with connection.schema_editor() as editor:
            for model in [Order, Line, Payment]:
                editor.create_model(model)
        Order.objects.bulk_create([Order(pk=pk) for pk in data.ORDERS])
        yield
    finally:
        connection.close()


def evaluate(case, rows, fixed=False):
    from .models import Line, Order, Payment
    from .queries import CASES, expected

    policy, query = CASES[case]
    with transaction.atomic():
        Line.objects.bulk_create(
            [
                Line(order_id=row.order, priority=row.priority, shipped=row.shipped)
                for row in rows
                if isinstance(row, data.Line)
            ]
        )
        Payment.objects.bulk_create(
            [
                Payment(order_id=row.order, cents=row.cents)
                for row in rows
                if isinstance(row, data.Payment)
            ]
        )
        with CaptureQueriesContext(connection) as captured:
            actual = query(Order.objects.order_by("pk"), "fixed" if fixed else case)
        transaction.set_rollback(True)
    target = expected(policy, rows)
    return {
        "matches": target == actual,
        "expected": target,
        "actual": actual,
        "sql": [entry["sql"] for entry in captured],
    }


def diagnose(case, seed):
    rows = data.generate(seed)
    if evaluate(case, rows)["matches"]:
        return None
    reduced = data.shrink(
        rows, lambda candidate: not evaluate(case, candidate)["matches"]
    )
    return {
        "case": case,
        "seed": seed,
        "original_rows": len(rows),
        "rows": [{"model": type(row).__name__, **asdict(row)} for row in reduced],
        "candidate": evaluate(case, reduced),
        "fixed": evaluate(case, reduced, fixed=True),
    }

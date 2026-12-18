"""Each policy has a Python specification and a selectable ORM implementation."""

from django.db.models import Count, Exists, OuterRef, Prefetch, Subquery, Sum
from django.db.models.functions import Coalesce

from . import data
from .models import Line, Payment


def expected(policy, rows):
    result = []
    for order in data.ORDERS:
        lines = [
            row for row in rows if isinstance(row, data.Line) and row.order == order
        ]
        payments = [
            row.cents
            for row in rows
            if isinstance(row, data.Payment) and row.order == order
        ]
        match policy:
            case "totals":
                result.append((order, len(lines), sum(payments)))
            case "dispatch":
                if not any(line.priority and not line.shipped for line in lines):
                    result.append(order)
            case "latest":
                result.append((order, payments[::-1][:2]))
            case _:
                raise ValueError(policy)
    return result


def totals(orders, variant):
    if variant == "fixed":
        # Aggregate before joining to lines. Empty groups produce SQL NULL.
        grouped = (
            Payment.objects.filter(order_id=OuterRef("pk"))
            .order_by()
            .values("order_id")
            .annotate(total=Sum("cents"))
            .values("total")
        )
        amount = Coalesce(Subquery(grouped), 0)
    else:
        amount = Sum("payments__cents", distinct=variant == "distinct", default=0)
    return list(
        orders.annotate(
            line_count=Count("lines", distinct=True), amount=amount
        ).values_list("pk", "line_count", "amount")
    )


def dispatch(orders, variant):
    if variant == "split":
        selected = orders.exclude(lines__priority=True, lines__shipped=False)
    else:
        blocked = Line.objects.filter(
            order_id=OuterRef("pk"), priority=True, shipped=False
        )
        selected = orders.filter(~Exists(blocked))
    return list(selected.values_list("pk", flat=True))


def latest(orders, variant):
    # Payment primary keys represent insertion order in this fixture.
    recent = Payment.objects.order_by("-pk")[:2]
    if variant == "global":
        recent = Payment.objects.filter(pk__in=Subquery(recent.values("pk"))).order_by(
            "-pk"
        )
    loaded = orders.prefetch_related(
        Prefetch("payments", queryset=recent, to_attr="recent")
    )
    return [(order.pk, [p.cents for p in order.recent]) for order in loaded]


CASES = {
    "fanout": ("totals", totals),
    "distinct": ("totals", totals),
    "split": ("dispatch", dispatch),
    "global": ("latest", latest),
}

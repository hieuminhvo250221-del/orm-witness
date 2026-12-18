import unittest

from witness import data
from witness.engine import database, diagnose, evaluate


def setUpModule():
    unittest.enterModuleContext(database())


class QueryTests(unittest.TestCase):
    def test_small_regressions(self):
        line = data.Line(1, True, True)
        payment = data.Payment(1, 100)
        examples = {
            "fanout": (line, line, payment),
            "distinct": (payment, payment),
            "split": (line, data.Line(1, False, False)),
            "global": (payment, data.Payment(2, 10), data.Payment(2, 15)),
        }
        for case, rows in examples.items():
            with self.subTest(case=case):
                self.assertFalse(evaluate(case, rows)["matches"])
                fixed = evaluate(case, rows, fixed=True)
                self.assertTrue(fixed["matches"])
                self.assertEqual(len(fixed["sql"]), 2 if case == "global" else 1)

    def test_isolation(self):
        evaluate("fanout", data.generate(0))
        self.assertEqual(
            evaluate("fanout", ())["actual"], [(1, 0, 0), (2, 0, 0), (3, 0, 0)]
        )

    def test_reduction_is_reproducible_and_one_minimal(self):
        for case in ["fanout", "distinct", "global", "split"]:
            with self.subTest(case=case):
                finding = next(
                    item for seed in range(50) if (item := diagnose(case, seed))
                )
                self.assertEqual(finding, diagnose(case, finding["seed"]))
                self.assertTrue(finding["fixed"]["matches"])
                rows = tuple(
                    getattr(data, row["model"])(
                        **{k: v for k, v in row.items() if k != "model"}
                    )
                    for row in finding["rows"]
                )
                self.assertFalse(evaluate(case, rows)["matches"])
                for index in range(len(rows)):
                    self.assertTrue(
                        evaluate(case, rows[:index] + rows[index + 1 :])["matches"]
                    )

    def test_negative_and_zero_payments(self):
        rows = tuple(data.Payment(1, value) for value in [250, 0, -50, -50])
        self.assertEqual(evaluate("fanout", rows, True)["actual"][0], (1, 0, 150))
        self.assertEqual(evaluate("global", rows, True)["actual"][0], (1, [-50, -50]))

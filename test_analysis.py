"""Checks work on committed outputs without a network connection."""

import json
import sqlite3
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
import build_report

ROOT = Path(__file__).resolve().parent


class TestRTT(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = pd.read_csv(ROOT / "provider_month.csv")
        cls.c = pd.read_csv(ROOT / "southampton.csv")
        cls.m = pd.read_csv(ROOT / "monthly_summary.csv")

    def test_periods(self):
        expected = pd.period_range("2025-04", "2026-01", freq="M").astype(str).tolist()
        self.assertEqual(self.m.month.tolist(), expected)
        self.assertEqual(self.c.month.tolist(), expected)
        self.assertEqual(
            [
                m["period"]
                for m in json.loads((ROOT / "source_manifest.json").read_text())
            ],
            expected,
        )
        self.assertEqual(sorted(self.d.month.unique()), expected)

    def test_unique(self):
        self.assertFalse(self.d.duplicated(["month", "provider_code"]).any())
        self.assertEqual((len(self.d), self.d.provider_code.nunique()), (4829, 523))

    def test_counts(self):
        d = self.d
        self.assertTrue(d.waiting.eq(d.within18 + d.over18).all())
        self.assertTrue(
            (d.waiting > 0).all()
            and (d.over52 <= d.over18).all()
            and (d.over52 >= 0).all()
        )
        for col in ["within18", "over52"]:
            np.testing.assert_allclose(d[col + "_pct"], 100 * d[col] / d.waiting)

    def test_aggregates(self):
        cols = ["waiting", "within18", "over18", "over52"]
        summed = self.d.groupby("month")[cols].sum()
        np.testing.assert_array_equal(self.m[cols], summed)
        np.testing.assert_array_equal(self.m.providers, self.d.groupby("month").size())
        local = self.d[self.d.provider_code == "RHM"].sort_values("month")
        for suffix, frame in [("rhm", local), ("all", summed)]:
            for col in cols:
                np.testing.assert_array_equal(self.c[col + "_" + suffix], frame[col])
            for col in ["within18", "over52"]:
                rates = 100 * frame[col] / frame.waiting
                np.testing.assert_allclose(self.c[col + "_pct_" + suffix], rates)
                if suffix == "all":
                    np.testing.assert_allclose(self.m[col + "_pct"], rates)
        for col in ["within18", "over52"]:
            np.testing.assert_allclose(
                self.c[col + "_gap_pp"],
                self.c[col + "_pct_rhm"] - self.c[col + "_pct_all"],
            )

    def test_findings(self):
        self.assertEqual(self.c.waiting_rhm.iloc[[0, -1]].tolist(), [62310, 62675])
        self.assertEqual(self.c.over52_rhm.max(), 2065)
        self.assertEqual(self.c.loc[self.c.over52_rhm.idxmax(), "month"], "2025-10")
        self.assertEqual(self.c.over52_rhm.iloc[-1], 1529)
        self.assertEqual(self.c.over18_rhm.iloc[-1] - self.c.over18_rhm.iloc[0], 1942)
        self.assertEqual(
            (self.c.within18_gap_pp < 0).tolist(), [False] * 5 + [True] * 5
        )

    def test_sql(self):
        with sqlite3.connect(":memory:") as conn:
            self.d.to_sql("provider_month", conn, index=False)
            queries = [
                s for s in (ROOT / "queries.sql").read_text().split(";") if s.strip()
            ]
            totals, ranking, changes, comparison = [
                pd.read_sql_query(s, conn) for s in queries
            ]
        self.assertEqual(len(ranking), 100)
        np.testing.assert_array_equal(totals.waiting, self.m.waiting)
        self.assertEqual(
            changes.loc[changes.provider_code == "RHM", "change"].item(), 55
        )
        self.assertTrue(comparison.stable_providers.eq(459).all())
        self.assertEqual(
            (comparison.stable_gap_pp < 0).tolist(), [False] * 5 + [True] * 5
        )
        np.testing.assert_allclose(comparison.gap_pp, self.c.within18_gap_pp)

    def test_template(self):
        build_report.validate(ROOT / "HealthcarePathways.pbit")


if __name__ == "__main__":
    unittest.main()

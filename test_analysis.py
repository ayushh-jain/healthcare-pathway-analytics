import unittest
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parent
class TestRTT(unittest.TestCase):
    def setUp(self): self.d=pd.read_csv(ROOT/"provider_month.csv")
    def test_unique(self): self.assertFalse(self.d.duplicated(["month","provider_code"]).any())
    def test_reconciliation(self): self.assertTrue(self.d.waiting.eq(self.d.within18+self.d.over18).all())
    def test_ranges(self): self.assertTrue((self.d.over52<=self.d.over18).all() and self.d.within18_pct.between(0,100).all())
    def test_monthly(self):
        s=pd.read_csv(ROOT/"monthly_summary.csv").set_index("month")
        self.assertTrue(s.waiting.eq(self.d.groupby("month").waiting.sum()).all())
if __name__=="__main__":unittest.main()

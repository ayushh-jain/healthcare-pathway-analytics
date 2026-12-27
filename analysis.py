"""Build monthly provider and Southampton tables from pinned NHS England RTT releases."""

import argparse
import hashlib
import json
import sqlite3
import urllib.request
import zipfile
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
PERIODS = pd.period_range("2025-04", "2026-01", freq="M").astype(str).tolist()
COUNTS = ["waiting", "within18", "over18", "over52"]
BUCKETS = [f"Gt {i:02} To {i+1:02} Weeks SUM 1" for i in range(104)] + [
    "Gt 104 Weeks SUM 1"
]
KEYS = [
    "Provider Org Code",
    "Provider Org Name",
    "Commissioner Org Code",
    "RTT Part Type",
    "Treatment Function Code",
    "Total All",
]


def read_month(path, month):
    with zipfile.ZipFile(path) as archive:
        (csv,) = [n for n in archive.namelist() if n.endswith(".csv")]
        if not csv.startswith(month.replace("-", "")):
            raise ValueError(f"Unexpected period for {csv}")
        with archive.open(csv) as f:
            raw = pd.read_csv(
                f, usecols=KEYS + BUCKETS, encoding="latin1", low_memory=False
            )
    x = raw[
        (raw["RTT Part Type"] == "Part_2") & (raw["Treatment Function Code"] == "C_999")
    ]
    ids = x[["Provider Org Code", "Commissioner Org Code"]]
    if x.empty or ids.duplicated().any() or ids.isna().any().any():
        raise ValueError(f"Missing or duplicate keys in {month}")
    b = x[BUCKETS].apply(pd.to_numeric, errors="raise").fillna(0)
    if (
        (b < 0).any().any()
        or (b % 1 != 0).any().any()
        or not b.sum(axis=1).eq(x["Total All"]).all()
    ):
        raise ValueError(f"Invalid or unreconciled wait buckets in {month}")
    f = pd.DataFrame(
        {
            "month": month,
            "provider_code": x["Provider Org Code"],
            "provider": x["Provider Org Name"],
            "waiting": b.sum(axis=1),
            "within18": b.iloc[:, :18].sum(axis=1),
            "over18": b.iloc[:, 18:].sum(axis=1),
            "over52": b.iloc[:, 52:].sum(axis=1),
        }
    )
    out = f.groupby(
        ["month", "provider_code", "provider"], dropna=False, as_index=False
    )[COUNTS].sum()
    out[COUNTS] = out[COUNTS].astype("int64")
    if out.provider_code.duplicated().any() or out.provider.isna().any():
        raise ValueError(f"Check provider labels in {month}")
    print(month, len(raw), len(x), len(out), flush=True)
    return out


def add_rates(df):
    for field in ("within18", "over52"):
        df[field + "_pct"] = 100 * df[field] / df.waiting.where(df.waiting > 0)
    return df


def main(raw_dir):
    manifest = json.loads((ROOT / "source_manifest.json").read_text())
    if [m["period"] for m in manifest] != PERIODS:
        raise ValueError("Expected April 2025 through January 2026")
    raw_dir.mkdir(exist_ok=True, parents=True)
    tables = []
    for item in manifest:
        url = item["url"]
        path = raw_dir / (url.split("-file-")[1][:5] + ".zip")
        if not path.exists():
            urllib.request.urlretrieve(url, path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"Verify source revision or cached download for {path}")
        tables.append(read_month(path, item["period"]))
    df = add_rates(pd.concat(tables, ignore_index=True))
    monthly = add_rates(df.groupby("month", as_index=False)[COUNTS].sum())
    monthly["providers"] = df.groupby("month").size().values
    local = df[df.provider_code == "RHM"].copy()
    if (
        local.month.tolist() != PERIODS
        or not local.provider.str.contains("SOUTHAMPTON").all()
    ):
        raise ValueError("Incomplete Southampton history")
    comp = local.merge(monthly, on="month", suffixes=("_rhm", "_all"), validate="1:1")
    for field in ("within18", "over52"):
        comp[field + "_gap_pp"] = comp[field + "_pct_rhm"] - comp[field + "_pct_all"]
    with sqlite3.connect(ROOT / "analytics.sqlite") as conn:
        for name, table in [
            ("provider_month", df),
            ("monthly_summary", monthly),
            ("southampton", comp),
        ]:
            table.to_csv(ROOT / (name + ".csv"), index=False)
            table.to_sql(name, conn, if_exists="replace", index=False)
        conn.execute(
            "create unique index provider_period on provider_month(month,provider_code)"
        )
    print(
        comp.drop(columns=["provider", "provider_code"]).round(3).to_string(index=False)
    )
    print(
        "Rows, providers, zero counts:",
        len(df),
        df.provider_code.nunique(),
        (df.waiting == 0).sum(),
    )
    from dashboard_builder import build_dashboard

    build_dashboard(ROOT, df, comp)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "raw")
    main(parser.parse_args().raw_dir)

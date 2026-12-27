# Elective waiting times at University Hospital Southampton

**April 2025 – January 2026** · NHS England referral to treatment (RTT) · Python, SQL and Power BI

Southampton's waiting list grew by **365 pathways (0.6%)**, while the number waiting over 18 weeks rose by **1,942 (8.4%)**. The total alone understates the change in the age of the backlog.

[Power BI template](HealthcarePathways.pbit) · [SQL reporting views](report.sql) · [Southampton figures](southampton.csv) · [Model and measures](BI_model.md)

## What changed?

The analysis compares University Hospital Southampton NHS Foundation Trust (RHM) with all providers reporting each month, including RHM. Each pathway has equal weight in the benchmark.

| Measure | Apr 2025 | Jan 2026 | Change |
|---|---:|---:|---:|
| Southampton waiting | 62,310 | 62,675 | +365 |
| Southampton within 18 weeks | 39,295 | 37,718 | −1,577 |
| Southampton over 18 weeks | 23,015 | 24,957 | +1,942 |
| Southampton over 52 weeks | 1,218 | 1,529 | +311 |
| Southampton within 18 weeks (%) | 63.06% | 60.18% | −2.88 pp |
| All providers within 18 weeks (%) | 59.70% | 61.38% | +1.69 pp |
| Southampton minus benchmark | +3.37 pp | −1.20 pp | −4.57 pp |

Percentage-point (pp) changes use unrounded rates. The over-52-week group is part of the over-18-week count.

**When did the gap reverse?** September was the first month Southampton's within-18-week rate fell below the benchmark. It stayed below through January. Reporting coverage changed from 469 providers in April to 515 in January. Restricting the benchmark to the 459 provider codes present in every month produced the same crossover month. The January gap was −1.14 pp with this fixed group.

**Did the longest waits improve?** Southampton's over-52-week count rose to 2,065 in October, then fell by 536 through January. In January, 2.44% of Southampton's waiting pathways were over 52 weeks, compared with 1.91% across reporting providers.

**What should an operations lead investigate?** Start with a specialty breakdown of the increase in over-18-week pathways, then examine new referrals and completed pathways separately. Check whether the services with the largest increases also have high numbers approaching 52 weeks. These snapshots cannot establish what caused the changes or which individuals moved between bands.

## Power BI report

Download [HealthcarePathways.pbit](HealthcarePathways.pbit) using **Download raw file** and open it in Power BI Desktop on Windows. Load the report, then save a local copy as a PBIX. The template includes the query definitions and a snapshot of the SQL results. No database credentials are needed.

**Southampton** compares RHM with all reporting providers. **Provider review** supports provider and period selections. A multi-month selection uses the latest visible month for the cards. The time series still shows each month separately.

- [Provider data](provider_month.csv) · [All-provider summary](monthly_summary.csv) · [SQL queries](queries.sql) · [Source files and checksums](source_manifest.json)

## Data and definitions

Source — NHS England, [Consultant-led Referral to Treatment Waiting Times Data 2025–26](https://www.england.nhs.uk/statistics/statistical-work-areas/rtt-waiting-times/rtt-data-2025-26/). The study uses ten full CSV archives, including revised April–September and December data. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

1. Keep incomplete pathways (`Part_2`) and all treatment functions (`C_999`). Check uniqueness by provider and commissioner before aggregation to avoid adding overlapping subtotals.
2. Reconcile 105 non-negative whole-number wait buckets to `Total All`. Treat empty bucket cells as zero only when that reconciliation holds.
3. Sum the first 18 bins for within 18 weeks, the remainder for over 18 and the bins after week 52 for over 52. Aggregate to one row per provider code and month. The result contains 4,829 observations across 523 distinct codes.
4. Divide summed counts by total incomplete pathways for the same month. Keep snapshots separate because a pathway may still be open in later months.

This independent portfolio study uses public aggregates. It contains no patient records or internal NHS data. A person may have multiple pathways. Provider totals differ in scope from official commissioner-based England statistics. Case mix, reporting changes and provider size limit comparisons. The analysis does not measure the effect of a local intervention.

## Run the analysis

With Python 3.12 in a virtual environment, run the following from the project folder.

```bash
python -m pip install -r requirements.txt
python analysis.py
python -m unittest -v
sqlite3 analytics.sqlite < queries.sql
```

The script downloads and checks the ten archives before writing the CSVs and SQLite database. To use local copies, pass `--raw-dir` with a directory containing Apr25.zip through Jan26.zip. If a checksum fails, verify the release against the manifest before changing the analysis. The tests also run directly on the committed outputs without downloading the archives.

[build_report.py](build_report.py) loads the analytical CSVs into SQLite, runs [report.sql](report.sql) and packages the results in Power Query. Desktop refresh reloads this snapshot. To update the report after changing the analysis, install [pbi-tools Core 1.2.0](https://pbi.tools/) and run `python build_report.py` with `pbi-tools.core` on PATH or specify its path with `--compiler`.

`python build_report.py --check` compares the template data with the SQL views and checks the page order, layout bounds and visual field references. These checks run without Power BI Desktop. Rendering and DAX results still need verification in Desktop.

# Healthcare Pathway Analytics | NHS elective backlog

**Portfolio case study · operational BI · Python / SQL / DAX specification**

## Business question
Where is elective waiting-list pressure concentrated, and how did waiting-time distribution change during Q1 2025? An operations lead needs volume-weighted KPIs, a provider prioritisation list and a traceable monthly report.

This independently developed, AI-assisted case study uses **public aggregate NHS England data**. It is not an NHS employer deliverable, patient-level data, or a claim of delivered operational improvements.

![Waiting-list trends and provider priorities](overview.png)

## Findings from the revised data

| KPI | Jan 2025 | Feb 2025 | Mar 2025 |
|---|---:|---:|---:|
| Incomplete pathways | 7,458,412 | 7,431,912 | 7,449,470 |
| Within 18 weeks | 58.83% | 59.15% | 59.74% |
| Over 18 weeks | 3,070,970 | 3,036,280 | 2,998,947 |
| Over 52 weeks | 201,363 | 195,921 | 182,572 |

Across the reported provider extracts, the over-52-week count fell by 18,791 (9.3%) from January to March while the total waiting list was broadly stable. Manchester University NHS Foundation Trust (R0A) had 93,961 over-18-week pathways in March; Mid and South Essex (RAJ) had 87,669. These are absolute workload signals, **not quality rankings**; clinical mix, reporting scope and provider size vary. Prioritise provider-level investigation of long waiters, then review specialty, capacity and referral flows before proposing interventions.

## Explore and reproduce
- Download and open [dashboard.html](dashboard.html) locally: offline, interactive month and name filters, recalculated KPI cards, top-12 chart and CSV export. GitHub does not execute HTML previews.
- [BI model and acceptance criteria](BI_model.md) specifies measures suitable for Power BI; no native .pbix is claimed.
- [Provider-month table](provider_month.csv), [monthly summary](monthly_summary.csv), [SQL](queries.sql), [source manifest](source_manifest.json).

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python analysis.py
python -m unittest -v
sqlite3 analytics.sqlite < queries.sql
```

Python 3.12; the script downloads the 3 revised compressed extracts (or use --raw-dir with Jan25.zip, Feb25.zip, Mar25.zip). The SQL database is regenerated locally. Four automated tests passed locally and all three SQL statements executed.

## Data and KPI design
NHS England [Consultant-led RTT waiting times 2024–25](https://www.england.nhs.uk/statistics/statistical-work-areas/rtt-waiting-times/rtt-data-2024-25/), January–March 2025 revised files, released July 2025; accessed 22 December 2026. The manifest records exact download URLs and SHA-256. Source is NHS England; transformed aggregate data, not original files. No employee or patient-identifying data.

The extract combines commissioner × provider × treatment function × RTT part. Filter Part_2 (incomplete) and C_999 (all-treatment-function total); do not double-count specialty subtotals or Part_2A. Select one all-specialty row per provider/commissioner key, sum nonnegative week buckets, reconcile to Total All, aggregate to provider × month. Empty bucket cells are treated as zero only when the total reconciliation passes. Within 18 weeks = first 18 bins / all waiting; over 52 = bins beyond 52 weeks. Use sums of counts for weighted rates.

## Limitations
Three month-end snapshots (1,390 provider-month rows) do not identify referral arrivals, clearance, individual waiting time or causes. Provider aggregation is not substituted for the official commissioner-based national/region statistics. The same person can have multiple pathways. Missing reporting, coding changes and revisions may affect comparisons. A performance dashboard does not establish intervention impact. Source files can be revised; verify manifest digests on rerun. AI assistance used for implementation; review code and findings before interview use.

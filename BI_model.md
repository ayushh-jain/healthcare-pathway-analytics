# Power BI model and validation

[HealthcarePathways.pbit](HealthcarePathways.pbit) contains two report pages, three import tables and 16 measures. The [builder](build_report.py) creates the Power Query definitions, relationships, DAX and visuals using [SQLite reporting views](report.sql) over [provider_month.csv](provider_month.csv). The report covers April 2025 to January 2026.

## Tables and relationships

| Table | Grain | Role |
|---|---|---|
| Periods | 10 months | ISO period for display and integer MonthKey for snapshot selection |
| Providers | 523 provider codes | Latest observed name for each code |
| Pathways | 4,829 provider-month pairs | Waiting, within 18, over 18 and over 52 counts |

Periods[Period] and Providers[Code] each filter the matching Pathways field through a one-to-many, single-direction relationship. Six codes have more than one recorded name. The CSV preserves monthly labels and the model uses the latest for consistency. A missing provider-month remains absent.

Power Query reconstructs the tables from compressed JSON rows. Refresh reloads the same snapshot. To change the source release, review the source manifest, rerun the analysis, rebuild the template and revalidate the outputs. A Desktop refresh does not request new NHS data.

## Measure logic

Each card uses the latest month in its current selection. On a trend axis each point uses its own month. Waiting lists represent stock, so the underlying numeric columns are hidden to avoid summing across dates.

```dax
Waiting =
VAR k = MAX('Periods'[MonthKey])
RETURN CALCULATE(SUM('Pathways'[waitingCount]), 'Periods'[MonthKey] = k)

Within 18 % = DIVIDE([Within 18], [Waiting])

All Within 18 % =
CALCULATE([Within 18 %], REMOVEFILTERS('Providers'))

RHM Within 18 % =
CALCULATE([Within 18 %], FILTER(ALL('Providers'), 'Providers'[Code] = "RHM"))

RHM gap pp = 100 * ([RHM Within 18 %] - [All Within 18 %])
```

The same snapshot rule applies to all counts. Benchmark rates ignore provider selection and retain the period filter. Rates are proportions in DAX and percentages on the 0–100 scale in the CSV. The over-52-week share divides by all open pathways. A lower share indicates fewer long waits relative to the size of the list.

## Validation

The Python tests reconcile the monthly totals, both comparison rates, key findings and SQL results. The template checks decompress all three tables and compare the rows to the CSV, resolve the visual field references and verify page bounds. The tabular model was also converted to TMDL with pbi-tools Core. These checks do not exercise the Power BI Desktop renderer or DAX engine.

Use these checks when opening the template in Desktop.

| Selection | Expected result |
|---|---|
| Southampton, default | 62,675 waiting, 60.18% within 18, −1.20 pp gap, 1,529 over 52 |
| Provider review, April 2025, all providers | 7,421,453 waiting and 59.70% within 18 |
| Provider review, April 2025, University Hospital Southampton | 62,310 waiting, 63.06% within 18, +3.37 pp gap |
| Provider review, October 2025, Southampton | 2,065 over 52 |
| Provider review, all periods, all providers | January 2026, 7,187,677 waiting and 61.38% within 18 |

The SQL coverage check uses only codes observed in each of the ten months. This is a sensitivity check for changing participation. It does not adjust for clinical case mix or changing organisation boundaries.

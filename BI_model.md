# BI implementation specification
Import provider_month.csv as FactProviderMonth (one row per provider per reporting month). Construct DimProvider from unique provider code and name (use latest name); DimMonth from month. One-to-many, single-direction filters into fact. Use DimMonth for slicers and provider code for stable joins.

```dax
Waiting Pathways = SUM(FactProviderMonth[waiting])
Within 18 Weeks = SUM(FactProviderMonth[within18])
Within 18 % = DIVIDE([Within 18 Weeks], [Waiting Pathways])
Over 18 Weeks = SUM(FactProviderMonth[over18])
Over 52 Weeks = SUM(FactProviderMonth[over52])
```

Requirements: operations lead needs a prioritised backlog view; report must distinguish stock from completed flows; month filtering must recompute weighted rates; drill-down shows provider code and absolute overdue count. Acceptance criteria: sum of within/over 18 equals waiting, unique provider-month keys, weighted numerator/denominator (not average of percentages), no individual records. Design review with stakeholder remains hypothetical. This is a BI-ready data model and DAX specification, not a Power BI .pbix deliverable.

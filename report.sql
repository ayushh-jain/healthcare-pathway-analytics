-- Facts are separate month-end stocks. Keep the provider dimension stable across name changes.
CREATE VIEW Pathways AS
SELECT month AS Period, provider_code AS Code, waiting AS waitingCount,
       within18 AS within18Count, over18 AS over18Count, over52 AS over52Count
FROM provider_month ORDER BY month, provider_code;

CREATE VIEW Providers AS
WITH names AS (
  SELECT provider_code, provider, ROW_NUMBER() OVER
      (PARTITION BY provider_code ORDER BY month DESC) AS label_rank
  FROM provider_month
)
SELECT provider_code AS Code, provider AS Provider FROM names
WHERE label_rank = 1 ORDER BY provider_code;

CREATE VIEW Periods AS
SELECT DISTINCT month AS Period, CAST(REPLACE(month,'-','') AS INTEGER) AS MonthKey
FROM provider_month ORDER BY month;

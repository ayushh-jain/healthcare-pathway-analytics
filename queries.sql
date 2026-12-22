-- Run after analysis.py: sqlite3 analytics.sqlite < queries.sql
-- Weighted rates, never a simple average of organisational percentages.
SELECT month,SUM(waiting) AS waiting,ROUND(100.0*SUM(within18)/SUM(waiting),2) AS within18_pct,
       SUM(over52) AS over52 FROM provider_month GROUP BY month ORDER BY month;
WITH ranked AS (
 SELECT *,ROW_NUMBER() OVER(PARTITION BY month ORDER BY over18 DESC, provider_code) AS rank
 FROM provider_month WHERE waiting >= 1000
)
SELECT month,provider_code,provider,waiting,over18,rank FROM ranked WHERE rank<=10 ORDER BY month,rank;
WITH history AS (
 SELECT provider_code,provider,month,over18,LAG(over18) OVER(PARTITION BY provider_code ORDER BY month) AS prior
 FROM provider_month
)
SELECT *,over18-prior AS change FROM history WHERE month='2025-03' AND prior IS NOT NULL ORDER BY change DESC;

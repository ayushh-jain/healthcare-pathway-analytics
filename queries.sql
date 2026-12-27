-- Run after analysis.py with sqlite3 analytics.sqlite < queries.sql
-- 1. Each row represents the stock at one month-end.
SELECT month, COUNT(*) AS providers, SUM(waiting) AS waiting,
       ROUND(100.0*SUM(within18)/SUM(waiting),2) AS within18_pct,
       SUM(over18) AS over18, SUM(over52) AS over52
FROM provider_month
GROUP BY month ORDER BY month;

-- 2. Rank absolute workload within a month. Provider codes break ties.
WITH ranked AS (
 SELECT month, provider_code, provider, waiting, over18,
        ROW_NUMBER() OVER(PARTITION BY month ORDER BY over18 DESC, provider_code) AS workload_rank
 FROM provider_month
)
SELECT * FROM ranked WHERE workload_rank<=10 ORDER BY month, workload_rank;

-- 3. Require consecutive observations for month-on-month changes.
WITH history AS (
 SELECT provider_code,provider,month,over18,
        LAG(over18) OVER w AS prior, LAG(month) OVER w AS prior_month
 FROM provider_month
 WINDOW w AS (PARTITION BY provider_code ORDER BY month)
)
SELECT provider_code,provider,month,over18,prior,over18-prior AS change
FROM history WHERE month=(SELECT MAX(month) FROM provider_month)
AND DATE(prior_month||'-01','+1 month')=DATE(month||'-01')
ORDER BY change DESC,provider_code;

-- 4. Sensitivity to changing provider coverage.
WITH coverage AS (
 SELECT provider_code,COUNT(*) AS months_present
 FROM provider_month GROUP BY provider_code
), rates AS (
 SELECT month, COUNT(*) AS providers,
        MAX(CASE WHEN provider_code='RHM' THEN within18_pct END) AS rhm,
        100.0*SUM(within18)/SUM(waiting) AS all_rate,
        COUNT(CASE WHEN months_present=10 THEN 1 END) AS stable_providers,
        100.0*SUM(CASE WHEN months_present=10 THEN within18 END)/
          SUM(CASE WHEN months_present=10 THEN waiting END) AS stable_rate
 FROM provider_month JOIN coverage USING(provider_code) GROUP BY month
)
SELECT month,providers,stable_providers,rhm,all_rate,stable_rate,
       rhm-all_rate AS gap_pp,rhm-stable_rate AS stable_gap_pp
FROM rates ORDER BY month;

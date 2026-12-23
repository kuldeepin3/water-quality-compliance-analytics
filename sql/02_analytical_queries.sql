-- ============================================================================
-- Phase 3: Business-Oriented Analytical SQL Queries
-- ============================================================================

-- Q1: Executive KPI Summary
SELECT
    (SELECT COUNT(*) FROM dim_water_systems) AS active_cws_systems,
    (SELECT SUM(population_served_count) FROM dim_water_systems) AS total_population_served,
    COUNT(*) AS total_violations,
    SUM(CASE WHEN is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_based_violations,
    ROUND(100.0 * SUM(CASE WHEN is_health_based_ind = 'Y' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_health_based,
    SUM(CASE WHEN violation_status IN ('Unaddressed', 'Addressed') THEN 1 ELSE 0 END) AS unresolved_violations,
    ROUND(100.0 * SUM(CASE WHEN violation_status IN ('Unaddressed', 'Addressed') THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_unresolved,
    ROUND(AVG(days_to_rtc), 1) AS avg_days_to_rtc
FROM fact_violations;

-- Q2: Annual Violation Trend (2021-2026 YTD) with YoY Growth (LAG Window Function)
WITH yearly AS (
    SELECT
        viol_year,
        COUNT(*) AS total_violations,
        SUM(CASE WHEN is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_based_violations,
        COUNT(DISTINCT pwsid) AS systems_with_violations
    FROM fact_violations
    GROUP BY viol_year
)
SELECT
    viol_year,
    total_violations,
    health_based_violations,
    systems_with_violations,
    LAG(total_violations) OVER (ORDER BY viol_year) AS prev_year_violations,
    ROUND(100.0 * (total_violations - LAG(total_violations) OVER (ORDER BY viol_year))
          / NULLIF(LAG(total_violations) OVER (ORDER BY viol_year), 0), 2) AS yoy_total_pct,
    ROUND(100.0 * (health_based_violations - LAG(health_based_violations) OVER (ORDER BY viol_year))
          / NULLIF(LAG(health_based_violations) OVER (ORDER BY viol_year), 0), 2) AS yoy_health_pct
FROM yearly
ORDER BY viol_year;

-- Q3: State-Level Compliance & Health-Based Exposure Ranking (Top 15 by Health Violations per 100 Systems)
WITH state_sys AS (
    SELECT
        state_code,
        COUNT(*) AS total_systems,
        SUM(population_served_count) AS total_pop
    FROM dim_water_systems
    WHERE state_code IS NOT NULL
    GROUP BY state_code
    HAVING COUNT(*) >= 20
),
state_viol AS (
    SELECT
        w.state_code,
        COUNT(v.violation_id) AS total_violations,
        SUM(CASE WHEN v.is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_violations,
        COUNT(DISTINCT CASE WHEN v.is_health_based_ind = 'Y' THEN v.pwsid END) AS systems_with_health_viol,
        SUM(CASE WHEN v.violation_status IN ('Unaddressed', 'Addressed') THEN 1 ELSE 0 END) AS unresolved_violations
    FROM fact_violations v
    JOIN dim_water_systems w ON v.pwsid = w.pwsid
    GROUP BY w.state_code
)
SELECT
    s.state_code,
    s.total_systems,
    s.total_pop,
    COALESCE(v.total_violations, 0) AS total_violations,
    COALESCE(v.health_violations, 0) AS health_violations,
    COALESCE(v.systems_with_health_viol, 0) AS systems_with_health_viol,
    ROUND(100.0 * COALESCE(v.health_violations, 0) / s.total_systems, 2) AS health_viol_per_100_sys,
    ROUND(100.0 * COALESCE(v.systems_with_health_viol, 0) / s.total_systems, 2) AS pct_systems_with_health_viol,
    RANK() OVER (ORDER BY 100.0 * COALESCE(v.health_violations, 0) / s.total_systems DESC) AS risk_rank
FROM state_sys s
LEFT JOIN state_viol v ON s.state_code = v.state_code
ORDER BY health_viol_per_100_sys DESC
LIMIT 15;

-- Q4: EPA Population Size Tier Performance
SELECT
    w.pop_size_tier,
    COUNT(DISTINCT w.pwsid) AS total_systems,
    SUM(w.population_served_count) AS total_population,
    COUNT(v.violation_id) AS total_violations,
    SUM(CASE WHEN v.is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_violations,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN v.is_health_based_ind = 'Y' THEN v.pwsid END)
          / COUNT(DISTINCT w.pwsid), 2) AS pct_systems_with_health_viol,
    ROUND(AVG(v.days_to_rtc), 1) AS avg_days_to_rtc
FROM dim_water_systems w
LEFT JOIN fact_violations v ON w.pwsid = v.pwsid
GROUP BY w.pop_size_tier
ORDER BY w.pop_size_tier;

-- Q5: Source Water (Groundwater vs Surface Water) & Ownership Type Analysis
SELECT
    w.gw_sw_code,
    w.owner_type_code,
    COUNT(DISTINCT w.pwsid) AS total_systems,
    COUNT(v.violation_id) AS total_violations,
    SUM(CASE WHEN v.is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_violations,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN v.is_health_based_ind = 'Y' THEN v.pwsid END)
          / COUNT(DISTINCT w.pwsid), 2) AS pct_systems_with_health_viol,
    ROUND(AVG(v.days_to_rtc), 1) AS avg_days_to_rtc
FROM dim_water_systems w
LEFT JOIN fact_violations v ON w.pwsid = v.pwsid
WHERE w.gw_sw_code IN ('GW', 'SW')
  AND w.owner_type_code IN ('L', 'P', 'M', 'S', 'F', 'N')
GROUP BY w.gw_sw_code, w.owner_type_code
HAVING COUNT(DISTINCT w.pwsid) >= 50
ORDER BY pct_systems_with_health_viol DESC;

-- Q6: Top 15 Contaminants Driving Health-Based Violations
SELECT
    v.contaminant_code,
    COALESCE(r.value_description, 'Unknown Code') AS contaminant_name,
    COUNT(*) AS health_violations,
    COUNT(DISTINCT v.pwsid) AS affected_systems,
    SUM(CASE WHEN v.violation_status IN ('Unaddressed', 'Addressed') THEN 1 ELSE 0 END) AS unresolved_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_of_health_viol_pct
FROM fact_violations v
LEFT JOIN dim_ref_codes r
    ON v.contaminant_code = r.value_code
   AND r.value_type = 'CONTAMINANT_CODE'
WHERE v.is_health_based_ind = 'Y'
GROUP BY v.contaminant_code, r.value_description
ORDER BY health_violations DESC
LIMIT 15;

-- Q7: Environmental Equity — Compliance Across CDC SVI 2022 Vulnerability Tiers
SELECT
    s.svi_tier,
    COUNT(DISTINCT w.pwsid) AS total_systems,
    SUM(w.population_served_count) AS total_population,
    COUNT(v.violation_id) AS total_violations,
    SUM(CASE WHEN v.is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_violations,
    SUM(CASE WHEN v.violation_status IN ('Unaddressed', 'Addressed') THEN 1 ELSE 0 END) AS unresolved_violations,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN v.is_health_based_ind = 'Y' THEN v.pwsid END)
          / COUNT(DISTINCT w.pwsid), 2) AS pct_systems_with_health_viol,
    ROUND(1.0 * SUM(CASE WHEN v.is_health_based_ind = 'Y' THEN 1 ELSE 0 END)
          / COUNT(DISTINCT w.pwsid), 3) AS avg_health_viol_per_system,
    ROUND(AVG(v.days_to_rtc), 1) AS avg_days_to_rtc
FROM dim_pws_svi s
JOIN dim_water_systems w ON s.pwsid = w.pwsid
LEFT JOIN fact_violations v ON w.pwsid = v.pwsid
WHERE s.svi_tier != 'Unknown'
GROUP BY s.svi_tier
ORDER BY s.svi_tier;

-- Q8: Prescriptive Risk Scoring — Top 25 Priority Systems for Regulatory Intervention
WITH sys_viol AS (
    SELECT
        pwsid,
        COUNT(*) AS total_violations,
        SUM(CASE WHEN is_health_based_ind = 'Y' THEN 1 ELSE 0 END) AS health_violations,
        SUM(CASE WHEN violation_status IN ('Unaddressed', 'Addressed') THEN 1 ELSE 0 END) AS unresolved_violations
    FROM fact_violations
    GROUP BY pwsid
),
sys_visits AS (
    SELECT
        pwsid,
        COUNT(*) AS total_visits,
        SUM(has_significant_deficiency) AS sig_deficiency_visits
    FROM fact_site_visits
    GROUP BY pwsid
),
scored AS (
    SELECT
        w.pwsid,
        w.pws_name,
        w.state_code,
        w.pop_size_tier,
        w.population_served_count,
        ROUND(COALESCE(s.avg_svi_overall, 0), 3) AS avg_svi,
        COALESCE(v.health_violations, 0) AS health_violations,
        COALESCE(v.unresolved_violations, 0) AS unresolved_violations,
        COALESCE(sv.sig_deficiency_visits, 0) AS sig_deficiency_visits,
        -- Composite Risk Score (0-100): Health Viol (40) + Unresolved (25) + Deficiencies (15) + SVI (20)
        ROUND(
            MIN(COALESCE(v.health_violations, 0) * 4.0, 40.0)
            + MIN(COALESCE(v.unresolved_violations, 0) * 5.0, 25.0)
            + MIN(COALESCE(sv.sig_deficiency_visits, 0) * 7.5, 15.0)
            + (COALESCE(s.avg_svi_overall, 0) * 20.0),
            2
        ) AS composite_risk_score
    FROM dim_water_systems w
    LEFT JOIN dim_pws_svi s ON w.pwsid = s.pwsid
    LEFT JOIN sys_viol v ON w.pwsid = v.pwsid
    LEFT JOIN sys_visits sv ON w.pwsid = sv.pwsid
    WHERE w.population_served_count >= 500
)
SELECT
    *,
    RANK() OVER (ORDER BY composite_risk_score DESC, population_served_count DESC) AS priority_rank
FROM scored
ORDER BY priority_rank
LIMIT 25;

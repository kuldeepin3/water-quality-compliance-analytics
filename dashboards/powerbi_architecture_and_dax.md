# Power BI Architecture, Star Schema & DAX Specification

## 1. Data Model (Star Schema)
Connect Power BI Desktop to `data/processed/water_quality.db` via **SQLite ODBC Driver** (or import the scoped CSVs from `data/processed/`):
- **Fact Tables:**
  - `fact_violations` (Grain: 1 row per `VIOLATION_ID`, 245,613 rows)
  - `fact_enforcement` (Grain: 1 row per `VIOLATION_ID x ENFORCEMENT_ID`, 887,381 rows)
  - `fact_site_visits` (Grain: 1 row per `PWSID x VISIT_ID`, 140,204 rows)
- **Dimension Tables:**
  - `dim_water_systems` (`1:N` → all 3 fact tables on `pwsid`)
  - `dim_pws_svi` (`1:1` / `1:N` → `dim_water_systems` on `pwsid`, preventing `1:N` county double-counting)
  - `dim_date` (Power BI Calendar table linked to `fact_violations[non_compl_per_begin_date]`)
  - `dim_ref_codes_contaminant` (Filtered `dim_ref_codes` where `value_type = 'CONTAMINANT_CODE'`, `1:N` → `fact_violations[contaminant_code]`)

---

## 2. Core DAX Measures

```dax
// 1. Total Unique Violations
Total Violations = DISTINCTCOUNT(fact_violations[violation_id])

// 2. Health-Based Violations (MCL, TT, MRDL)
Health-Based Violations =
CALCULATE(
    [Total Violations],
    fact_violations[is_health_based_ind] = "Y"
)

// 3. % Health-Based Share
% Health-Based Violations =
DIVIDE([Health-Based Violations], [Total Violations], 0)

// 4. Unresolved (Active) Violations
Unresolved Violations =
CALCULATE(
    [Total Violations],
    fact_violations[violation_status] IN {"Unaddressed", "Addressed"}
)

// 5. Systems with >= 1 Health-Based Violation
Systems w/ Health Violation =
CALCULATE(
    DISTINCTCOUNT(fact_violations[pwsid]),
    fact_violations[is_health_based_ind] = "Y"
)

// 6. % of Active Systems with Health Violation
% Systems w/ Health Violation =
DIVIDE(
    [Systems w/ Health Violation],
    DISTINCTCOUNT(dim_water_systems[pwsid]),
    0
)

// 7. Health Violations per 100 Systems (Normalized State/Tier KPI)
Health Violations per 100 Systems =
DIVIDE(
    [Health-Based Violations] * 100,
    DISTINCTCOUNT(dim_water_systems[pwsid]),
    0
)

// 8. Average Days to Return to Compliance (RTC)
Avg Days to RTC = AVERAGE(fact_violations[days_to_rtc])

// 9. Significant Deficiency Rate (Site Visits)
% Visits w/ Significant Deficiency =
DIVIDE(
    CALCULATE(COUNTROWS(fact_site_visits), fact_site_visits[has_significant_deficiency] = 1),
    COUNTROWS(fact_site_visits),
    0
)

// 10. YoY Health-Based Violation Growth %
YoY Health Viol Growth % =
VAR PrevYear = CALCULATE([Health-Based Violations], DATEADD('dim_date'[Date], -1, YEAR))
RETURN DIVIDE([Health-Based Violations] - PrevYear, PrevYear, BLANK())
```

---

## 3. Multi-Page Dashboard Layout

| Page | Business Question | Key KPIs & Visuals | Slicers |
| :--- | :--- | :--- | :--- |
| **1. Executive Overview** | What is the national scale of drinking water non-compliance and health risk? | **KPI Cards:** Active CWS (49,342), Population Served (331.9M), Total Violations (245.6K), Health-Based Violations (27.5K / 11.2%), Unresolved (18.1K).<br>**Visuals:** Filled U.S. State Map (`Health Violations per 100 Systems`), Annual Trend Stacked Bar (`2021–2026 YTD`). | `viol_year`, `epa_region`, `state_code`, `pop_size_tier` |
| **2. Root Cause & Contaminants** | Which contaminants, rules, and source water types drive health-based risk? | **Visuals:** Top 10 Contaminants Horizontal Bar (`TTHM`, `Groundwater Rule`, `HAA5`, `LCRR`, `Arsenic`), Matrix (`gw_sw_code × owner_type_code` vs. `% Systems w/ Health Violation` & `Avg Days to RTC`), Scatter (`Population Served` vs. `Health Violations`). | `is_health_based_ind`, `rule_family_code`, `gw_sw_code` |
| **3. Equity & Social Vulnerability** | Are socially vulnerable counties disproportionately exposed to unsafe water? | **Visuals:** Clustered Column (`svi_tier` vs. `% Systems w/ Health Violation` & `Avg Health Viol/System`), Decomposition Tree (`svi_tier` → `pop_size_tier` → `state_code`), KPI Callout (`2.07x Odds Ratio`). | `svi_tier`, `pop_size_tier`, `state_code` |
| **4. Inspection & Risk Prioritization** | Which systems should regulators audit and fund first? | **Visuals:** Priority Risk Table (Top systems ranked by `composite_risk_score` with Drill-Through to System Detail), Bar Chart (`% Health Violation` by `has_significant_deficiency` — `24.5% vs 11.1%`). | `state_code`, `violation_status`, `svi_tier` |
| **5. System Drill-Through** | What is the exact compliance & inspection history of a flagged utility? | **Visuals:** System Header Card (`pws_name`, `population_served`, `avg_svi`), Violation Timeline Table, Site Visit Deficiency History. | *(Drill-through on `pwsid`)* |

# Resume Bullets, Presentation Outline & 22 Interview Q&As

## 1. Resume-Ready Project Description
**U.S. Drinking Water Compliance & Equity Risk Analytics (Python, SQLite, Excel, Power BI)**
- Engineered a chunked Python ETL pipeline to process **15.55M+ EPA SDWIS records (4.15 GB)** and **3,144 CDC SVI counties**, eliminating a 4x violation–enforcement duplication bug and a `1:N` county join trap across **49,342 active Community Water Systems**.
- Designed a normalized **SQLite Star Schema** (`sql/01_schema.sql`) and authored complex **CTEs and window-function queries** (`LAG`, `RANK`) to surface **27,508 health-based violations** and **18,064 unresolved cases** (`218.5` avg days to compliance).
- Conducted non-parametric hypothesis testing (**Chi-Square, Mann-Whitney U, Kruskal-Wallis**) in `scipy`, proving High-SVI counties face **2.07x higher odds** of health violations ($p < 10^{-90}$) and inspection deficiencies carry **2.59x higher odds** ($p < 10^{-280}$).
- Built a **0–100 Composite Risk Score**, Excel formula cross-check workbook, and 5-page Power BI DAX architecture to prioritize regulatory audits and infrastructure grants.

---

## 2. 5-Minute Interview Presentation Outline
1. **The Problem (45s):** 49,342 U.S. water utilities, 245.6K violations, constrained inspection/grant budgets—raw violation counts mislead because 88.8% are paperwork/monitoring, not health threats.
2. **Data Engineering & Traps Caught (90s):** Streaming 4.15 GB CSV in 250K chunks; splitting `fact_violations` (245,613) from `fact_enforcement` (887,381); fixing blank `STATE_SERVED` on county rows; rolling up CDC SVI to `1 row per PWSID`.
3. **Key Findings & Stats (90s):** TTHM/HAA5 = 33.8% of health risk; High-SVI systems = 2.07x odds; Site visit deficiencies = 2.59x odds; OK/LA/AK/NM/WV hotspots.
4. **Prescriptive Impact (45s):** 0–100 Composite Risk Score + Power BI drill-through for state regulators.

---

## 3. 22 Project-Specific Interview Questions & Model Answers

1. **Why did you choose this project over a standard sales/e-commerce dashboard?**
   *Answer:* Regulatory & public-infrastructure data mirrors real enterprise analytics: multi-table joins, 4.15 GB flat files, dirty missing codes (`-999`, blank states), and high-stakes resource allocation.
2. **How did you handle a 4.15 GB CSV (`SDWA_VIOLATIONS_ENFORCEMENT.csv`) in Python without crashing RAM?**
   *Answer:* Used `pd.read_csv(..., chunksize=250_000, usecols=..., dtype=str)` to filter early to Active `CWS` systems and `>= 2021-01-01`, reducing 15.55M rows to 245,613 unique violations.
3. **What was the biggest data-integrity bug you caught during ingestion?**
   *Answer:* Violations and enforcement actions share one flat file. A single violation with multiple enforcement actions repeated up to ~4x (976,770 rows vs. 245,613 unique `VIOLATION_ID`s). Splitting into `fact_violations` and `fact_enforcement` prevented 4x overcounting.
4. **How did you handle the `1:N` relationship between Water Systems and Counties?**
   *Answer:* Joining `Violations -> Geographic Areas -> CDC SVI` directly would duplicate violations and populations for multi-county utilities. I aggregated county SVI to `1 row per PWSID` in `dim_pws_svi` before joining.
5. **What bug did you find in `SDWA_GEOGRAPHIC_AREAS.csv`?**
   *Answer:* EPA leaves `STATE_SERVED` null on county (`AREA_TYPE_CODE = 'CN'`) rows, which initially yielded 0 county matches. Falling back to `dim_water_systems.state_code` recovered 48,562 PWS-county mappings (98.97% system coverage).
6. **Why did you filter to Active (`A`) Community Water Systems (`CWS`)?**
   *Answer:* `CWS` systems (49,342) serve year-round residential populations (331.9M), whereas `TNCWS` (76,629) are transient campgrounds/rest stops with different regulatory exposure.
7. **Why is `Total Violations` a misleading KPI on its own?**
   *Answer:* 88.8% of violations are monitoring/reporting (`MR`, `MON`, `RPT`), while only 11.2% (27,508) are health-based (`MCL`, `TT`, `MRDL`). A state with strict reporting audits can look "worse" than a state with actual toxic contamination.
8. **How did you handle partial-year 2026 data?**
   *Answer:* The `2026Q3` snapshot ends in September 2026 (16,071 violations vs. 47,687 in 2025). I explicitly labeled 2026 as YTD in charts and SQL trend outputs so the drop isn't misread as a compliance improvement.
9. **How did you treat `NULL` values in `CALCULATED_RTC_DATE` and CDC SVI?**
   *Answer:* In SDWIS, `NULL` `CALCULATED_RTC_DATE` (18,064 rows) means the violation is still unresolved (`Unaddressed`/`Addressed`), not missing data—so we kept them and tracked them as an active backlog KPI. In CDC SVI, `-999` is a sentinel for missing data and was converted to `NULL`.
10. **Why did you use non-parametric tests (Mann-Whitney U, Kruskal-Wallis) instead of t-tests/ANOVA?**
    *Answer:* Violation counts and population served are heavily right-skewed with many zeros (median pop = 420, max = 8.27M), violating normality assumptions.
11. **Your Spearman $\rho = 0.0964$ looks small, yet $p = 5.09 \times 10^{-98}$. How do you interpret that?**
    *Answer:* With $n = 47,332$, even a small rank correlation is statistically significant. That's why I pair $p$-values with practical effect sizes—showing High-SVI counties have **18.98%** health-violation prevalence vs. **10.18%** in Low-SVI (**Odds Ratio = 2.07x**).
12. **Can you claim high social vulnerability *causes* water violations?**
    *Answer:* No—correlation is not causation. Confounders like rurality, small system size, aging infrastructure, and groundwater geology also matter. SVI is an equity risk indicator, not a causal proof.
13. **What is the strongest operational predictor of health violations in your data?**
    *Answer:* Significant deficiencies found during sanitary surveys (`fact_site_visits`): systems with a significant deficiency had **24.5%** health-violation prevalence vs. **11.1%** without (**Odds Ratio = 2.59x**).
14. **Which contaminants drive the most health-based risk?**
    *Answer:* Disinfection Byproducts—**TTHM (23.74%)** and **HAA5 (10.08%)**—followed by the **Groundwater Rule (12.90%)**, **Lead & Copper Rule Revisions (8.98%)**, and **Arsenic (6.95%)**.
15. **Why did you normalize state rankings by "per 100 systems"?**
    *Answer:* California has 3,063 active CWS while Oklahoma has 885. Raw violation counts penalize large states; normalizing per 100 systems reveals Oklahoma (532.09) and Louisiana (293.66) have much higher per-utility intensity.
16. **Explain your SQLite Star Schema design.**
    *Answer:* Three fact tables (`fact_violations`, `fact_enforcement`, `fact_site_visits`) at distinct grains connected via `pwsid` to `dim_water_systems` and `dim_pws_svi`, plus `dim_ref_codes` for contaminant lookups and B-tree indexes on `pwsid`, `viol_year`, and `is_health_based_ind`.
17. **Which SQL window functions did you use and why?**
    *Answer:* `LAG()` for YoY violation growth, `RANK()` for state and composite-risk rankings, and `SUM() OVER()` for contaminant share-of-total percentages—avoiding messy self-joins.
18. **How did you design the 0–100 Composite Risk Score?**
    *Answer:* Weighted capped components: Health Violations (max 40 pts), Unresolved Backlog (max 25 pts), Significant Inspection Deficiencies (max 15 pts), and County SVI (max 20 pts), filtered to `population >= 500` to focus on community-scale impact.
19. **Why did you use `DISTINCTCOUNT(fact_violations[violation_id])` in DAX?**
    *Answer:* As a defensive safeguard against any accidental many-to-many filter propagation, ensuring unique violation counts match SQL outputs.
20. **How did you cross-check your SQL/Python numbers in Excel?**
    *Answer:* Exported aggregated SQL tables to `water_quality_executive_crosscheck.xlsx` with live `SUM` and ratio formulas (`=E8/D8`) to verify totals (49,342 systems; 245,613 violations; 27,508 health-based).
21. **What are the main limitations of this analysis?**
    *Answer:* (1) County-level SVI assumes uniform vulnerability across a county (ecological fallacy); (2) State primacy agencies vary in reporting strictness; (3) `2026Q3` is partial-year YTD.
22. **If you had 2 more weeks, what would you add next?**
    *Answer:* Add `SDWA_LCR_SAMPLES.csv` (90th percentile Lead/Copper levels) and build a logistic regression / XGBoost early-warning model predicting next-year health violations from prior-year site visits and monitoring lapses.

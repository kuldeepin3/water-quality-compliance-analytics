# Final Analytics Report: U.S. Drinking Water Quality & Compliance Risk (2021–2026 YTD)

## 1. Executive Summary
Across **49,342 active Community Water Systems (CWS)** serving **331.9 million** U.S. residents, utilities recorded **245,613 unique SDWA violations** between January 2021 and September 2026 (`2026Q3` snapshot). While **88.8%** of violations are monitoring/reporting failures, **27,508 (11.2%)** are **health-based violations** directly impacting water safety, and **18,064 (7.35%)** remain unresolved—taking an average of **218.5 days** to return to compliance.

Integrating EPA SDWIS with **CDC/ATSDR SVI 2022** (47,332 matched systems) and **140,204 site inspections** reveals two statistically significant structural disparities:
1. **Socioeconomic Disparity:** Systems in **High-SVI counties (0.75–1.00)** are **2.07x more likely** to incur a health-based violation than systems in Low-SVI counties (**18.98% vs. 10.18%**, $\chi^2 = 421.35, p = 5.26 \times 10^{-91}$).
2. **Inspection Early-Warning Signal:** Systems flagged with a **Significant Deficiency** during a site visit have **2.59x higher odds** of experiencing a health-based violation (**24.5% vs. 11.1%**, $\chi^2 = 1,295.34, p = 1.16 \times 10^{-283}$).

---

## 2. Descriptive Analytics: What Happened?
![Annual Violation Trend](figures/01_annual_violation_trend.png)

- **Temporal Trend (2021–2026 YTD):** Total violations rose from **37,459** (2021) to a peak of **53,396** (2024), before declining **-10.69%** to **47,687** in 2025. Health-based violations spiked **+57.62%** in 2024 (**7,156** violations) before returning to **4,662** in 2025. *(Note: 2026 shows 16,071 YTD through Sept 2026.)*
- **Geographic Hotspots:** Normalizing by system count (`Health Violations per 100 Systems`), the highest-risk jurisdictions are **Oklahoma (532.09; 59.55% of systems affected)**, **Louisiana (293.66)**, **Alaska (244.58)**, **New Mexico (183.02)**, and **West Virginia (162.74)**.

![Top 12 States Risk](figures/04_top12_states_risk.png)

---

## 3. Diagnostic Analytics: Why Did It Happen?
### A. Contaminant & Rule Drivers
![Top 10 Contaminants](figures/03_top10_health_contaminants.png)
- **Disinfection Byproducts Lead Health Risk:** **TTHM (6,530 violations; 23.74%)** and **HAA5 (2,773; 10.08%)** together account for **33.82%** of all health-based violations—occurring when chlorine reacts with organic matter in surface water or aging distribution pipes.
- **Microbial & Heavy Metal Risks:** **Groundwater Rule (3,549; 12.90%; 1,155 unresolved)**, **Lead & Copper Rule Revisions (2,469; 8.98%)**, and **Arsenic (1,913; 6.95%)** round out the top five.

### B. System Size, Source Water & Ownership
- **Small System Bottleneck:** Very Small (`<=500`: 14.13%) and Small (`501–3,300`: 15.56%) systems have significantly higher health-violation prevalence than Large (`10k–100k`: 10.99%) systems (Kruskal-Wallis $H = 70.89, p = 1.48 \times 10^{-14}$).
- **Surface Water & Tribal/Local Challenges:** Surface Water (`SW`) Local Govt systems show **18.12%** health-violation prevalence vs. **13.17%** for Groundwater (`GW`) Local Govt systems; Native American (`N`) Surface Water systems face **50.26%** prevalence (`191` systems).

### C. Environmental Equity (CDC SVI 2022)
![SVI Disparity](figures/02_svi_health_violation_disparity.png)

| SVI Tier | Systems | Health Violations | Avg Health Viol / System | % Systems w/ Health Viol |
| :--- | :---: | :---: | :---: | :---: |
| Low (0.00–0.25) | 9,872 | 2,794 | 0.283 | **10.18%** |
| Low-Moderate (0.25–0.50) | 12,424 | 4,919 | 0.396 | **12.36%** |
| Moderate-High (0.50–0.75) | 12,387 | 5,826 | 0.470 | **13.00%** |
| High (0.75–1.00) | 12,649 | 12,486 | **0.987** | **18.98%** |

- **Statistical Caution (Correlation vs. Causation):** While Mann-Whitney U ($p = 7.89 \times 10^{-80}$) and Chi-Square ($p = 5.26 \times 10^{-91}$) confirm a strong disparity, Spearman $\rho = 0.0964$ indicates SVI is one structural factor alongside water source (`GW/SW`), utility size, and state primacy enforcement.

---

## 4. Prescriptive Analytics & Actionable Recommendations
1. **Deploy Composite Risk Scoring (`q8_top25_priority_systems.csv`):** Replace flat violation counts with our 0–100 Composite Risk Score (`Health Violations [40] + Unresolved [25] + Site Deficiencies [15] + SVI [20]`). Top-ranked systems (`score >= 97`) are concentrated in **LA, AZ (tribal), NM, and OK** and should receive immediate SRF grant & technical assistance outreach.
2. **Automate Inspection-to-Remediation Escalation:** Because significant site-visit deficiencies carry a **2.59x Odds Ratio** for health violations, trigger mandatory 90-day follow-up audits whenever `has_significant_deficiency = 1`.
3. **Target TTHM/HAA5 Optimization in Small Surface-Water Utilities:** Fund distribution flushing, aeration, and GAC filtration upgrades in small `SW` systems, which addresses **~34%** of national health-based violations.
4. **Close the 18,064 Unresolved Violation Backlog:** Prioritize the **1,155 unresolved Groundwater Rule** and **824 unresolved LCRR** violations through state technical-assistance circuit riders.

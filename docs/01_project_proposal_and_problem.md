# Project Proposal & Business Problem Statement

## 1. Business Problem Statement
Under the U.S. Safe Drinking Water Act (SDWA), **49,342 active Community Water Systems (CWS)** serve **331.9 million** residents year-round. Between **2021 and September 2026**, these utilities incurred **245,613 unique regulatory violations**, including **27,508 health-based violations** (11.2%) where contaminant levels or treatment standards directly threatened public health, and **18,064 unresolved violations** (7.35%) still awaiting return to compliance.

State environmental agencies and EPA regional offices face **constrained inspection and infrastructure grant budgets**. Treating all violations equally—or prioritizing solely by raw violation counts—misallocates resources toward large reporting volumes while overlooking chronic health-based failures in small, under-resourced, and socially vulnerable communities.

## 2. Project Objectives
1. **Build an auditable data pipeline** capable of streaming a 4.15 GB national regulatory file (15.55M rows) and eliminating violation–enforcement and county `1:N` double-counting traps.
2. **Quantify compliance performance** across states, population size tiers, water sources (Groundwater vs. Surface Water), ownership models, and contaminant rules.
3. **Test environmental equity** by joining EPA SDWIS utility data with the **CDC/ATSDR Social Vulnerability Index (SVI 2022)** across 47,332 matched systems.
4. **Deliver a prescriptive 0–100 Composite Risk Score** combining health-based violations, unresolved backlogs, sanitary survey deficiencies, and county SVI to prioritize regulatory interventions.

## 3. Stakeholders & Decisions Improved
- **State Primacy Agencies & EPA Regional Directors:** Target sanitary surveys and technical assistance toward high-risk utilities (`OR = 2.59x` when prior significant deficiencies exist).
- **Infrastructure Grant Administrators (SRF / Bipartisan Infrastructure Law):** Direct funding to small, high-SVI systems struggling with Disinfection Byproducts (`TTHM`, `HAA5`), Arsenic, and Lead/Copper compliance.

## 4. Core KPIs & Definitions
| KPI | Formula | Why Stakeholders Need It |
| :--- | :--- | :--- |
| **Health-Based Violation Rate (%)** | `Health-Based Violations / Total Violations` | Separates immediate public health threats (11.2%) from administrative paperwork/monitoring failures (88.8%). |
| **% Systems with Health Violation** | `COUNT(DISTINCT pwsid w/ Health Viol) / Total Active CWS` | Normalizes risk across states of vastly different sizes (e.g., CA 3,063 systems vs. OK 885 systems). |
| **Health Violations per 100 Systems** | `(Health Violations / Total Active CWS) * 100` | Measures intensity of repeat health-based non-compliance by state/tier. |
| **Unresolved Violation Backlog** | `COUNT(violation_id WHERE status IN ('Unaddressed','Addressed'))` | Tracks active, ongoing risks that have not yet returned to compliance (`18,064` nationwide). |
| **Avg Days to Return to Compliance (RTC)** | `AVG(CALCULATED_RTC_DATE - NON_COMPL_PER_BEGIN_DATE)` | Measures remediation speed (`218.5` days national average). |
| **Composite Risk Score (0–100)** | `Health Viol (40) + Unresolved (25) + Deficiencies (15) + SVI (20)` | Ranks systems (`>= 500` pop.) for immediate regulatory audit & grant allocation. |
